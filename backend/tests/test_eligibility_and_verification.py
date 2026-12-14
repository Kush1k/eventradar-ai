from datetime import datetime
from types import SimpleNamespace

from app.services.eligibility import classify_eligibility
from app.services.event_parser import extract_event_dates, is_duplicate
from app.services.ranking import rank_event
from app.services.verification import classify_registration_status


def test_extracts_range_dates_and_registration_deadline_separately():
    start, end, deadline = extract_event_dates(
        "Hackathon: 12–13 March 2099. Registration closes 5 March 2099.",
        today=datetime(2099, 1, 1),
    )
    assert start == datetime(2099, 3, 12)
    assert end == datetime(2099, 3, 13)
    assert deadline == datetime(2099, 3, 5)


def test_duplicate_merge_preserves_independent_source_provenance():
    first = {
        "title": "Student AI Hackathon 2027",
        "url": "https://devfolio.co/hackathons/ai-2027",
        "source_id": "devfolio",
        "sources": [{"source_id": "devfolio", "url": "https://devfolio.co/hackathons/ai-2027"}],
        "start_at": datetime(2099, 3, 12),
    }
    second = {
        "title": "Student AI Hackathon 2027",
        "url": "https://unstop.com/hackathons/ai-2027",
        "source_id": "unstop",
        "sources": [{"source_id": "unstop", "url": "https://unstop.com/hackathons/ai-2027"}],
        "start_at": datetime(2099, 3, 12),
    }
    assert is_duplicate(second, [first])
    assert {source["source_id"] for source in first["sources"]} == {"devfolio", "unstop"}


def test_eligibility_and_ranking_do_not_recommend_explicitly_ineligible_students():
    profile = SimpleNamespace(university="VIT Vellore", degree_year="B.Tech first year", interests=["AI"], skills=[])
    event = {"eligibility": "Only final-year students may participate.", "title": "AI Hackathon", "eligibility_label": "NOT ELIGIBLE"}
    label, reason = classify_eligibility(event, profile)
    assert label == "NOT ELIGIBLE"
    assert "year 1" in reason
    score, explanation = rank_event({**event, "eligibility_reason": reason}, profile)
    assert score == 0
    assert "Not recommended" in explanation


def test_open_requires_explicit_live_registration_signal():
    event = {"start_at": datetime(2099, 3, 12), "end_at": None, "registration_deadline": None}
    status, _ = classify_registration_status(event, "Registration is open. Register now.", today=datetime(2099, 1, 1))
    assert status == "OPEN"
    status, _ = classify_registration_status(event, "Event information and eligibility details.", today=datetime(2099, 1, 1))
    assert status == "UNVERIFIED"


def test_past_event_is_closed_even_if_page_still_says_registration_open():
    event = {"start_at": datetime(2098, 1, 1), "end_at": datetime(2098, 1, 2), "registration_deadline": None}
    status, _ = classify_registration_status(event, "Registration open", today=datetime(2099, 1, 1))
    assert status == "CLOSED"
