from types import SimpleNamespace

from app.services.exports import export_events


def test_csv_export_escapes_spreadsheet_formulas():
    event = SimpleNamespace(
        title="=HYPERLINK(\"https://example.com\")",
        description="A student hackathon",
        url="https://devfolio.co/hackathons/example",
        source_id="devfolio",
        start_at=None,
        registration_deadline=None,
        location=None,
        event_format="Unknown",
        eligibility="Eligibility not specified",
        tags=[],
        relevance_score=50,
        is_saved=False,
    )

    body, _, _ = export_events([event], "csv")

    assert b"'=HYPERLINK" in body
