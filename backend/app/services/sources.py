from dataclasses import dataclass


@dataclass(frozen=True)
class EventSource:
    id: str
    name: str
    domains: tuple[str, ...]
    query: str
    homepage: str


SOURCES = (
    EventSource(
        id="devfolio",
        name="Devfolio",
        domains=("devfolio.co",),
        query="upcoming open hackathons student registration dates",
        homepage="https://devfolio.co/hackathons",
    ),
    EventSource(
        id="unstop",
        name="Unstop",
        domains=("unstop.com",),
        query="upcoming hackathons competitions student registration",
        homepage="https://unstop.com/hackathons",
    ),
    EventSource(
        id="luma",
        name="Luma",
        domains=("lu.ma", "luma.com"),
        query="upcoming hackathon technology developer events India",
        homepage="https://luma.com/discover",
    ),
    EventSource(
        id="mlh",
        name="Major League Hacking",
        domains=("mlh.io", "events.mlh.io", "mlh.com"),
        query="upcoming student hackathons event schedule",
        homepage="https://mlh.com/seasons/2027/events",
    ),
    EventSource(
        id="gdg",
        name="GDG Community",
        domains=("gdg.community.dev",),
        query="upcoming Google Developer Group hackathon developer technology events India",
        homepage="https://gdg.community.dev/events/",
    ),
    EventSource(
        id="vit",
        name="VIT Vellore",
        domains=("vit.ac.in",),
        query="upcoming hackathons coding AI technology student events Vellore",
        homepage="https://vit.ac.in/all-events",
    ),
)


def source_by_id(source_id: str) -> EventSource | None:
    return next((source for source in SOURCES if source.id == source_id), None)
