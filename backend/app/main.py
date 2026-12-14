import logging
import os
from contextlib import asynccontextmanager
from datetime import datetime, time

from fastapi import BackgroundTasks, Depends, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import models
from .database import Base, SessionLocal, engine, get_db, upgrade_sqlite_schema
from .models import utc_now
from .schemas import (
    DiscoveryAccepted,
    DiscoveryInput,
    DiscoveryOut,
    EventOut,
    ProfileInput,
    ProfileOut,
    SaveEventInput,
    SourceStatus,
)
from .services.eligibility import classify_eligibility
from .services.exports import export_events
from .services.ranking import rank_event
from .services.sources import SOURCES, source_by_id
from .services.tinyfish_service import (
    TinyFishConfigurationError,
    TinyFishDiscovery,
    TinyFishDiscoveryError,
)
from .timezone import today_in_india

logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(bind=engine)
    upgrade_sqlite_schema()
    yield


app = FastAPI(
    title="EventRadar AI API",
    description="Live hackathon and technical-event discovery powered by TinyFish.",
    version="2.0.0",
    lifespan=lifespan,
)
allowed_origins = [
    origin.strip()
    for origin in os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(",")
    if origin.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "OPTIONS"],
    allow_headers=["*"],
)


def _get_or_create_profile(db: Session, profile_id: int = 1) -> models.StudentProfile:
    profile = db.get(models.StudentProfile, profile_id)
    if profile is None and profile_id == 1:
        profile = models.StudentProfile(id=1)
        db.add(profile)
        db.commit()
        db.refresh(profile)
    if profile is None:
        raise HTTPException(status_code=404, detail="Student profile not found.")
    return profile


def _event_output(event: models.Event, profile: models.StudentProfile | None = None) -> EventOut:
    source = source_by_id(event.source_id)
    data = {
        "title": event.title,
        "description": event.description,
        "organizer": event.organizer,
        "url": event.url,
        "source_id": event.source_id,
        "sources": event.sources or [],
        "start_at": event.start_at,
        "end_at": event.end_at,
        "registration_deadline": event.registration_deadline,
        "registration_url": event.registration_url,
        "registration_status": event.registration_status,
        "verification_status": event.verification_status,
        "verification_reason": event.verification_reason,
        "location": event.location,
        "event_format": event.event_format,
        "eligibility": event.eligibility,
        "eligibility_label": event.eligibility_label,
        "eligibility_reason": event.eligibility_reason,
        "event_type": event.event_type,
        "team_size": event.team_size,
        "registration_fee": event.registration_fee,
        "prize_pool": event.prize_pool,
        "tags": event.tags or [],
    }
    score, reason = event.relevance_score, event.match_reason
    if profile is not None:
        data["eligibility_label"], data["eligibility_reason"] = classify_eligibility(data, profile)
        score, reason = rank_event(data, profile)
    return EventOut(
        id=event.id,
        **data,
        source_name=source.name if source else event.source_id,
        relevance_score=score,
        match_reason=reason,
        is_saved=event.is_saved,
        source_verified=event.source_verified,
        discovered_at=event.discovered_at,
        retrieved_at=event.retrieved_at or event.discovered_at,
    )


def _source_status_payload(status) -> dict:
    return {
        "source_id": status.source_id,
        "source_name": status.source_name,
        "status": status.status,
        "found": status.found,
        "message": status.message,
        "retrieved_at": status.retrieved_at.isoformat() if status.retrieved_at else None,
    }


def _save_source_checks(db: Session, statuses: list[dict]):
    for status in statuses:
        row = db.scalar(select(models.SourceCheck).where(models.SourceCheck.source_id == status["source_id"]))
        if row is None:
            row = models.SourceCheck(source_id=status["source_id"])
            db.add(row)
        row.status = status["status"]
        row.found = status.get("found", 0)
        row.message = status.get("message")
        retrieved_at = status.get("retrieved_at")
        if isinstance(retrieved_at, str):
            try:
                retrieved_at = datetime.fromisoformat(retrieved_at.replace("Z", "+00:00")).replace(tzinfo=None)
            except ValueError:
                retrieved_at = None
        row.retrieved_at = retrieved_at or utc_now()


def _run_payload(db: Session, run: models.DiscoveryRun) -> DiscoveryOut:
    events = db.scalars(select(models.Event).where(models.Event.id.in_(run.event_ids or []))).all() if run.event_ids else []
    event_items = [_event_output(event) for event in events]
    event_items.sort(key=lambda event: (-event.relevance_score, event.start_at or datetime.max))
    return DiscoveryOut(
        events=event_items,
        sources=[SourceStatus(**item) for item in (run.sources or [])],
        discovered_count=len(event_items),
        message=run.error or run.message,
        run_id=run.id,
        status=run.status,
        stage=run.stage,
        progress=run.progress,
        tinyfish_runs=run.usage.get("run_ids", []) if run.usage else [],
        usage=run.usage or {},
    )


def _execute_discovery(run_id: str):
    db = SessionLocal()
    try:
        run = db.get(models.DiscoveryRun, run_id)
        if run is None:
            return
        run.status = "running"
        run.stage = "starting"
        run.progress = 1
        run.started_at = utc_now()
        run.message = "Connecting to TinyFish for live source discovery."
        db.commit()
        profile = _get_or_create_profile(db, run.profile_id)
        discovery = TinyFishDiscovery()

        def progress(stage, progress, message, statuses):
            run.stage = stage
            run.progress = min(99, max(run.progress, progress))
            run.message = message
            run.sources = [_source_status_payload(item) for item in statuses]
            _save_source_checks(db, run.sources)
            db.commit()

        events, statuses = discovery.discover(
            query=run.query,
            profile=profile,
            search_window_days=run.search_window_days,
            progress_callback=progress,
        )

        saved_events = []
        for item in events:
            score, reason = rank_event(item, profile)
            item["relevance_score"] = score
            item["match_reason"] = reason
            item["verification_reason"] = item.get("verification_reason", "Registration status was checked through TinyFish Fetch.")
            existing = db.scalar(select(models.Event).where(models.Event.url == item["url"]))
            if existing:
                for key, value in item.items():
                    if key not in {"url", "source_id"} and hasattr(existing, key):
                        setattr(existing, key, value)
                existing.updated_at = utc_now()
                saved_events.append(existing)
            else:
                event = models.Event(**item)
                db.add(event)
                saved_events.append(event)
        db.flush()
        run.event_ids = [event.id for event in saved_events]
        run.sources = [_source_status_payload(item) for item in statuses]
        run.usage = {**discovery.usage, "run_ids": discovery.run_ids}
        run.status = "completed"
        run.stage = "completed"
        run.progress = 100
        run.finished_at = utc_now()
        incomplete = sum(1 for item in statuses if item.status in {"error", "partial"})
        run.message = f"Found {len(saved_events)} live event(s) from TinyFish."
        if len(saved_events) < 15:
            run.message += f" {len(saved_events)} events were found, fewer than the target of 15; this reflects the live source results and is not padded."
        if incomplete:
            run.message += f" {incomplete} source(s) had partial results or failed."
        _save_source_checks(db, run.sources)
        db.commit()
    except TinyFishConfigurationError as error:
        logger.info("Discovery %s needs backend configuration: %s", run_id, error)
        run = db.get(models.DiscoveryRun, run_id)
        if run:
            run.status, run.stage, run.error = "failed", "configuration", str(error)
            run.finished_at = utc_now()
            db.commit()
    except TinyFishDiscoveryError as error:
        logger.exception("TinyFish discovery failed for run %s", run_id)
        run = db.get(models.DiscoveryRun, run_id)
        if run:
            run.status, run.stage, run.error = "failed", "discovery", str(error)
            run.finished_at = utc_now()
            db.commit()
    except Exception:
        logger.exception("Unexpected discovery error for run %s", run_id)
        run = db.get(models.DiscoveryRun, run_id)
        if run:
            run.status, run.stage = "failed", "error"
            run.error = "Live discovery failed unexpectedly. Check backend logs and source health."
            run.finished_at = utc_now()
            db.commit()
    finally:
        db.close()


@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "tinyfish_configured": bool(os.getenv("TINYFISH_API_KEY", "").strip()),
        "tinyfish_auth_method": "REST API key" if os.getenv("TINYFISH_API_KEY", "").strip() else "not configured",
        "sources": len(SOURCES),
    }


@app.get("/api/sources")
def list_sources():
    return [
        {"id": source.id, "name": source.name, "homepage": source.homepage, "domains": list(source.domains)}
        for source in SOURCES
    ]


@app.get("/api/source-health")
def source_health(db: Session = Depends(get_db)):
    checks = {row.source_id: row for row in db.scalars(select(models.SourceCheck)).all()}
    return [
        {
            "id": source.id,
            "name": source.name,
            "homepage": source.homepage,
            "status": checks[source.id].status if source.id in checks else "not_checked",
            "found": checks[source.id].found if source.id in checks else 0,
            "message": checks[source.id].message if source.id in checks else "No retrieval attempted in this deployment yet.",
            "retrieved_at": checks[source.id].retrieved_at if source.id in checks else None,
        }
        for source in SOURCES
    ]


@app.get("/api/tinyfish/usage")
def tinyfish_usage():
    try:
        client = TinyFishDiscovery().client
        wallet = client.wallet.get()
        balance = wallet.get("available_balance", wallet.get("balance")) if isinstance(wallet, dict) else getattr(wallet, "available_balance", None) or getattr(wallet, "balance", None)
        currency = wallet.get("currency") if isinstance(wallet, dict) else getattr(wallet, "currency", None)
        return {"available": balance is not None, "balance": balance, "currency": currency, "source": "TinyFish wallet API"}
    except TinyFishConfigurationError as error:
        return {"available": False, "reason": str(error)}
    except Exception as error:
        logger.info("TinyFish wallet query unavailable: %s", error)
        return {"available": False, "reason": "TinyFish wallet balance is unavailable for this account."}


@app.get("/api/profiles", response_model=list[ProfileOut])
def list_profiles(db: Session = Depends(get_db)):
    _get_or_create_profile(db)
    return db.scalars(select(models.StudentProfile).order_by(models.StudentProfile.id)).all()


@app.post("/api/profiles", response_model=ProfileOut, status_code=201)
def create_profile(payload: ProfileInput, db: Session = Depends(get_db)):
    profile = models.StudentProfile(**payload.model_dump())
    db.add(profile)
    db.commit()
    db.refresh(profile)
    return profile


@app.get("/api/profile", response_model=ProfileOut)
def get_profile(profile_id: int = Query(default=1, ge=1), db: Session = Depends(get_db)):
    return _get_or_create_profile(db, profile_id)


def _update_profile(profile: models.StudentProfile, payload: ProfileInput):
    for field, value in payload.model_dump().items():
        if field in {"interests", "skills"}:
            value = list(dict.fromkeys(item.strip() for item in value if item.strip()))
        setattr(profile, field, value)


def _rerank_events(db: Session, profile: models.StudentProfile):
    for event in db.scalars(select(models.Event)).all():
        event_data = {
            "title": event.title,
            "description": event.description,
            "event_format": event.event_format,
            "location": event.location,
            "eligibility": event.eligibility,
            "eligibility_label": event.eligibility_label,
            "eligibility_reason": event.eligibility_reason,
            "registration_status": event.registration_status,
            "registration_deadline": event.registration_deadline,
            "start_at": event.start_at,
            "tags": event.tags or [],
            "prize_pool": event.prize_pool,
            "team_size": event.team_size,
        }
        event.eligibility_label, event.eligibility_reason = classify_eligibility(event_data, profile)
        event_data["eligibility_label"] = event.eligibility_label
        event_data["eligibility_reason"] = event.eligibility_reason
        event.relevance_score, event.match_reason = rank_event(event_data, profile)


@app.put("/api/profile", response_model=ProfileOut)
def update_default_profile(payload: ProfileInput, db: Session = Depends(get_db)):
    profile = _get_or_create_profile(db)
    _update_profile(profile, payload)
    _rerank_events(db, profile)
    db.commit()
    db.refresh(profile)
    return profile


@app.get("/api/profiles/{profile_id}", response_model=ProfileOut)
def get_profile_by_id(profile_id: int, db: Session = Depends(get_db)):
    return _get_or_create_profile(db, profile_id)


@app.put("/api/profiles/{profile_id}", response_model=ProfileOut)
def update_profile_by_id(profile_id: int, payload: ProfileInput, db: Session = Depends(get_db)):
    profile = _get_or_create_profile(db, profile_id)
    _update_profile(profile, payload)
    _rerank_events(db, profile)
    db.commit()
    db.refresh(profile)
    return profile


@app.get("/api/events", response_model=list[EventOut])
def list_events(
    search: str | None = Query(default=None, max_length=100),
    saved_only: bool = False,
    upcoming_only: bool = True,
    profile_id: int | None = Query(default=None, ge=1),
    source_id: str | None = None,
    event_format: str | None = None,
    registration_status: str | None = None,
    eligibility_label: str | None = None,
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
):
    statement = select(models.Event)
    if saved_only:
        statement = statement.where(models.Event.is_saved.is_(True))
    if upcoming_only:
        today = datetime.combine(today_in_india(), time.min)
        statement = statement.where((models.Event.start_at.is_(None)) | (models.Event.end_at >= today) | (models.Event.start_at >= today))
    if search:
        pattern = f"%{search.strip()}%"
        statement = statement.where((models.Event.title.ilike(pattern)) | (models.Event.description.ilike(pattern)) | (models.Event.location.ilike(pattern)))
    if source_id:
        statement = statement.where(models.Event.source_id == source_id)
    if event_format:
        statement = statement.where(models.Event.event_format == event_format)
    if registration_status:
        statement = statement.where(models.Event.registration_status == registration_status.upper())
    if eligibility_label:
        statement = statement.where(models.Event.eligibility_label == eligibility_label.upper())
    statement = statement.order_by(models.Event.start_at.is_(None), models.Event.start_at.asc(), models.Event.relevance_score.desc()).limit(limit)
    profile = _get_or_create_profile(db, profile_id) if profile_id else None
    results = [_event_output(event, profile) for event in db.scalars(statement).all()]
    return sorted(results, key=lambda event: (event.eligibility_label == "NOT ELIGIBLE", -event.relevance_score, event.start_at or datetime.max))


@app.get("/api/events/export")
def legacy_export_events_route(format: str = Query(default="csv", pattern="^(csv|json|ics)$"), saved_only: bool = False, db: Session = Depends(get_db)):
    return _export_response(format, saved_only, db)


@app.get("/api/events/{event_id}", response_model=EventOut)
def get_event(event_id: int, profile_id: int | None = Query(default=None, ge=1), db: Session = Depends(get_db)):
    event = db.get(models.Event, event_id)
    if event is None:
        raise HTTPException(status_code=404, detail="Event not found.")
    profile = _get_or_create_profile(db, profile_id) if profile_id else None
    return _event_output(event, profile)


@app.post("/api/discover", response_model=DiscoveryAccepted, status_code=202)
def discover_events(payload: DiscoveryInput, background_tasks: BackgroundTasks, db: Session = Depends(get_db)):
    try:
        TinyFishDiscovery()  # Fail fast when the backend REST credential is missing.
    except TinyFishConfigurationError as error:
        raise HTTPException(status_code=503, detail=str(error)) from error
    profile_id = payload.profile_id or 1
    profile = _get_or_create_profile(db, profile_id)
    run = models.DiscoveryRun(
        query=payload.query.strip() if payload.query else None,
        profile_id=profile.id,
        search_window_days=payload.search_window_days or profile.search_window_days,
        status="queued",
        stage="queued",
        progress=0,
        message="Discovery queued for live TinyFish Search, Fetch, and browser automation where needed.",
    )
    db.add(run)
    db.commit()
    db.refresh(run)
    background_tasks.add_task(_execute_discovery, run.id)
    return DiscoveryAccepted(run_id=run.id, status=run.status, stage=run.stage, progress=run.progress, message=run.message)


@app.get("/api/discover/{run_id}", response_model=DiscoveryOut)
def get_discovery(run_id: str, db: Session = Depends(get_db)):
    run = db.get(models.DiscoveryRun, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Discovery run not found.")
    return _run_payload(db, run)


@app.get("/api/discovery-runs")
def list_discovery_runs(limit: int = Query(default=20, ge=1, le=100), db: Session = Depends(get_db)):
    return [
        {"run_id": run.id, "status": run.status, "stage": run.stage, "progress": run.progress, "message": run.error or run.message, "created_at": run.created_at, "finished_at": run.finished_at, "event_count": len(run.event_ids or []), "usage": run.usage or {}}
        for run in db.scalars(select(models.DiscoveryRun).order_by(models.DiscoveryRun.created_at.desc()).limit(limit)).all()
    ]


@app.put("/api/events/{event_id}/save", response_model=EventOut)
def save_event(event_id: int, payload: SaveEventInput, db: Session = Depends(get_db)):
    event = db.get(models.Event, event_id)
    if event is None:
        raise HTTPException(status_code=404, detail="Event not found.")
    event.is_saved = payload.saved
    db.commit()
    db.refresh(event)
    return _event_output(event)


def _export_response(format: str, saved_only: bool, db: Session):
    statement = select(models.Event)
    if saved_only:
        statement = statement.where(models.Event.is_saved.is_(True))
    today = datetime.combine(today_in_india(), time.min)
    statement = statement.where((models.Event.end_at >= today) | (models.Event.start_at >= today) | (models.Event.start_at.is_(None)))
    events = db.scalars(statement.order_by(models.Event.start_at.asc())).all()
    try:
        body, media_type, filename = export_events(events, format)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    return Response(content=body, media_type=media_type, headers={"Content-Disposition": f'attachment; filename="{filename}"'})


@app.get("/api/export/{format}")
def export_events_route(format: str, saved_only: bool = False, db: Session = Depends(get_db)):
    if format not in {"csv", "json", "ics"}:
        raise HTTPException(status_code=422, detail="format must be csv, json, or ics.")
    return _export_response(format, saved_only, db)
