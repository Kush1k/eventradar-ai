from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import Boolean, DateTime, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from .database import Base


def utc_now():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Event(Base):
    __tablename__ = "events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    title: Mapped[str] = mapped_column(String(300), nullable=False, index=True)
    description: Mapped[str] = mapped_column(Text, default="")
    organizer: Mapped[str | None] = mapped_column(String(200))
    url: Mapped[str] = mapped_column(String(1000), unique=True, nullable=False)
    source_id: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    sources: Mapped[list[dict]] = mapped_column(JSON, default=list)
    start_at: Mapped[datetime | None] = mapped_column(DateTime)
    end_at: Mapped[datetime | None] = mapped_column(DateTime)
    registration_deadline: Mapped[datetime | None] = mapped_column(DateTime)
    location: Mapped[str | None] = mapped_column(String(250))
    event_format: Mapped[str] = mapped_column(String(30), default="Unknown")
    eligibility: Mapped[str] = mapped_column(String(500), default="Eligibility not specified")
    eligibility_label: Mapped[str] = mapped_column(String(30), default="UNCLEAR")
    eligibility_reason: Mapped[str] = mapped_column(String(700), default="Eligibility not specified; confirm with the organiser.")
    event_type: Mapped[str] = mapped_column(String(50), default="Technical event")
    registration_url: Mapped[str | None] = mapped_column(String(1000))
    registration_status: Mapped[str] = mapped_column(String(30), default="UNVERIFIED")
    verification_status: Mapped[str] = mapped_column(String(30), default="UNVERIFIED")
    verification_reason: Mapped[str] = mapped_column(String(700), default="Registration status has not been verified yet.")
    team_size: Mapped[str | None] = mapped_column(String(30))
    registration_fee: Mapped[str | None] = mapped_column(String(100))
    prize_pool: Mapped[str | None] = mapped_column(String(150))
    tags: Mapped[list[str]] = mapped_column(JSON, default=list)
    relevance_score: Mapped[int] = mapped_column(Integer, default=50)
    match_reason: Mapped[str] = mapped_column(String(500), default="")
    is_saved: Mapped[bool] = mapped_column(Boolean, default=False)
    source_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    retrieved_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)
    discovered_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=utc_now, onupdate=utc_now
    )


class StudentProfile(Base):
    __tablename__ = "student_profiles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    student_name: Mapped[str] = mapped_column(String(100), default="Student")
    university: Mapped[str] = mapped_column(String(150), default="VIT Vellore")
    degree_year: Mapped[str] = mapped_column(String(80), default="")
    interests: Mapped[list[str]] = mapped_column(JSON, default=list)
    skills: Mapped[list[str]] = mapped_column(JSON, default=list)
    location: Mapped[str] = mapped_column(String(150), default="Vellore, India")
    open_to_remote: Mapped[bool] = mapped_column(Boolean, default=True)
    team_size: Mapped[str | None] = mapped_column(String(30))
    participation_mode: Mapped[str] = mapped_column(String(30), default="Any")
    search_window_days: Mapped[int] = mapped_column(Integer, default=60)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=utc_now, onupdate=utc_now
    )


class SourceCheck(Base):
    __tablename__ = "source_checks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    source_id: Mapped[str] = mapped_column(String(40), unique=True, index=True)
    status: Mapped[str] = mapped_column(String(30), default="not_checked")
    found: Mapped[int] = mapped_column(Integer, default=0)
    message: Mapped[str | None] = mapped_column(String(700))
    retrieved_at: Mapped[datetime | None] = mapped_column(DateTime)


class DiscoveryRun(Base):
    __tablename__ = "discovery_runs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    query: Mapped[str | None] = mapped_column(String(200))
    profile_id: Mapped[int] = mapped_column(Integer, default=1)
    search_window_days: Mapped[int] = mapped_column(Integer, default=60)
    status: Mapped[str] = mapped_column(String(30), default="queued")
    stage: Mapped[str] = mapped_column(String(50), default="queued")
    progress: Mapped[int] = mapped_column(Integer, default=0)
    message: Mapped[str] = mapped_column(String(500), default="Waiting to start")
    sources: Mapped[list[dict]] = mapped_column(JSON, default=list)
    event_ids: Mapped[list[int]] = mapped_column(JSON, default=list)
    usage: Mapped[dict] = mapped_column(JSON, default=dict)
    error: Mapped[str | None] = mapped_column(String(700))
    started_at: Mapped[datetime | None] = mapped_column(DateTime)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)
