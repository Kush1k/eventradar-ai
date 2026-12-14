from datetime import datetime

from app.services.event_parser import build_event, canonical_url, extract_dates, is_duplicate


def test_extract_dates_separates_registration_deadline_and_event_date():
    start, deadline = extract_dates(
        "Registration deadline: Dec 20, 2099. The hackathon takes place Jan 10-11, 2100.",
        today=datetime(2099, 1, 1),
    )

    assert start == datetime(2100, 1, 10)
    assert deadline == datetime(2099, 12, 20)


def test_build_event_extracts_relevant_fields_from_live_page_text():
    event = build_event(
        title="Open AI Hackathon",
        text=(
            "Open to all students. Join online on Jan 10, 2100. "
            "Registration deadline Dec 20, 2099. Focus: machine learning."
        ),
        url="https://devfolio.co/hackathons/open-ai?utm_source=search",
        source_id="devfolio",
        today=datetime(2099, 1, 1),
    )

    assert event["title"] == "Open AI Hackathon"
    assert event["start_at"] == datetime(2100, 1, 10)
    assert event["registration_deadline"] == datetime(2099, 12, 20)
    assert event["event_format"] == "Online"
    assert "AI / ML" in event["tags"]
    assert event["source_verified"] is True
    assert event["url"] == "https://devfolio.co/hackathons/open-ai"


def test_duplicate_matching_uses_canonical_urls_and_similar_titles():
    existing = [
        {
            "title": "Open AI Hackathon",
            "url": "https://devfolio.co/hackathons/open-ai/",
            "source_id": "devfolio",
        }
    ]

    assert canonical_url("https://devfolio.co/hackathons/open-ai?ref=radar") == (
        "https://devfolio.co/hackathons/open-ai"
    )
    assert is_duplicate(
        {
            "title": "Open AI Hackathon",
            "url": "https://devfolio.co/hackathons/open-ai?ref=radar",
            "source_id": "devfolio",
        },
        existing,
    )
