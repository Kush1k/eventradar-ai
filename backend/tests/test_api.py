import pytest
from datetime import datetime
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base, get_db
from app.main import app
from app.models import Event


@pytest.fixture
def client(tmp_path):
    test_engine = create_engine(
        f"sqlite:///{tmp_path / 'eventradar-test.db'}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(bind=test_engine)
    test_session = sessionmaker(bind=test_engine, autoflush=False, expire_on_commit=False)

    def override_get_db():
        db = test_session()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client, test_session
    app.dependency_overrides.clear()
    test_engine.dispose()


def test_profile_preferences_are_persisted_and_deduplicated(client):
    client, _ = client
    response = client.put(
        "/api/profile",
        json={
            "student_name": "A Student",
            "university": "VIT Vellore",
            "degree_year": "B.Tech · 2nd year",
            "interests": ["AI", "AI", "Web3"],
            "skills": ["Python"],
            "location": "Vellore, India",
            "open_to_remote": True,
        },
    )

    assert response.status_code == 200
    assert response.json()["interests"] == ["AI", "Web3"]
    assert client.get("/api/profile").json()["student_name"] == "A Student"


def test_health_and_source_registry_are_available_without_tinyfish_key(client, monkeypatch):
    client, _ = client
    monkeypatch.delenv("TINYFISH_API_KEY", raising=False)

    health = client.get("/api/health")
    sources = client.get("/api/sources")

    assert health.status_code == 200
    assert health.json()["tinyfish_configured"] is False
    assert len(sources.json()) == 6
    assert {source["id"] for source in sources.json()} >= {
        "devfolio", "unstop", "luma", "mlh", "gdg", "vit"
    }


def test_discovery_fails_clearly_when_tinyfish_key_is_missing(client, monkeypatch):
    client, _ = client
    monkeypatch.delenv("TINYFISH_API_KEY", raising=False)

    response = client.post("/api/discover", json={"query": None})

    assert response.status_code == 503
    assert "TINYFISH_API_KEY" in response.json()["detail"]


def test_events_can_be_saved_and_exported(client):
    client, test_session = client
    db = test_session()
    event = Event(
        title="Student AI Hackathon",
        description="Build practical AI projects.",
        url="https://devfolio.co/hackathons/student-ai",
        source_id="devfolio",
        start_at=datetime(2099, 1, 10),
        event_format="Online",
        eligibility="Open to all students.",
        event_type="Hackathon",
        tags=["AI / ML"],
        relevance_score=82,
        match_reason="Matches your interests: AI",
        source_verified=True,
    )
    db.add(event)
    db.commit()
    db.refresh(event)
    event_id = event.id
    db.close()

    saved = client.put(f"/api/events/{event_id}/save", json={"saved": True})
    listed = client.get("/api/events")
    csv_export = client.get("/api/events/export?format=csv&saved_only=true")
    ics_export = client.get("/api/events/export?format=ics&saved_only=true")

    assert saved.status_code == 200
    assert saved.json()["is_saved"] is True
    assert len(listed.json()) == 1
    assert "Student AI Hackathon" in csv_export.text
    assert "BEGIN:VCALENDAR" in ics_export.text
    assert "Student AI Hackathon" in ics_export.text


def test_multiple_profiles_receive_distinct_dynamic_rankings(client):
    client, test_session = client
    db = test_session()
    event = Event(
        title="AI Hackathon for Web Developers",
        description="Build a machine learning web application.",
        url="https://devfolio.co/hackathons/profile-ranking",
        source_id="devfolio",
        start_at=datetime(2099, 1, 10),
        event_format="Online",
        eligibility="Open to all students.",
        eligibility_label="ELIGIBLE",
        eligibility_reason="Open to students.",
        event_type="Hackathon",
        tags=["AI / ML", "Web development"],
        relevance_score=50,
        match_reason="Stored default score",
        source_verified=True,
    )
    db.add(event)
    db.commit()
    event_id = event.id
    db.close()

    ai_profile = client.post("/api/profiles", json={"student_name": "AI Student", "interests": ["AI", "machine learning"], "skills": []}).json()
    web_profile = client.post("/api/profiles", json={"student_name": "Web Student", "interests": ["web development"], "skills": []}).json()
    ai_event = client.get(f"/api/events/{event_id}?profile_id={ai_profile['id']}").json()
    web_event = client.get(f"/api/events/{event_id}?profile_id={web_profile['id']}").json()

    assert ai_event["relevance_score"] > web_event["relevance_score"]
