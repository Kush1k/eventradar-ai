from types import SimpleNamespace
from datetime import timedelta

from app.services.sources import EventSource
from app.services.tinyfish_service import TinyFishDiscovery
from app.timezone import now_in_india


class FakeSearch:
    def __init__(self):
        self.queries = []

    def query(self, **kwargs):
        self.queries.append(kwargs)
        return SimpleNamespace(
            results=[
                SimpleNamespace(
                    title="VIT AI Hackathon",
                    snippet="Student hackathon registration open.",
                    url="https://events.example.edu/hackathon",
                ),
                SimpleNamespace(
                    title="Unrelated result",
                    snippet="Not a configured source.",
                    url="https://unknown.example.com/",
                ),
            ]
        )


class FakeFetch:
    def __init__(self):
        self.batches = []

    def get_contents(self, *, urls, **kwargs):
        self.batches.append(urls)
        event_date = (now_in_india() + timedelta(days=10)).strftime("%b %d, %Y")
        return SimpleNamespace(
            results=[
                SimpleNamespace(
                    url=urls[0],
                    final_url=urls[0],
                    title="VIT AI Hackathon",
                    text=f"Open to all students. Hackathon online {event_date}.",
                )
            ],
            errors=[],
        )


class FakeTinyFish:
    def __init__(self):
        self.search = FakeSearch()
        self.fetch = FakeFetch()


def test_discovery_uses_tinyfish_search_and_fetch_and_ignores_off_domain_results():
    source = EventSource(
        id="test",
        name="Test source",
        domains=("example.edu",),
        query="student hackathon",
        homepage="https://example.edu/events",
    )
    client = FakeTinyFish()
    service = TinyFishDiscovery(client=client, sources=(source,))

    events, statuses = service.discover()

    assert client.search.queries[0]["location"] == "IN"
    assert client.search.queries[0]["query"].endswith("site:example.edu")
    assert client.fetch.batches == [["https://events.example.edu/hackathon"], ["https://events.example.edu/hackathon"]]
    assert len(events) == 1
    assert events[0]["source_verified"] is True
    assert statuses[0].status == "complete"
