import re
from datetime import date, datetime, time
from difflib import SequenceMatcher
from urllib.parse import urlparse, urlunparse

from dateutil import parser as date_parser

from ..timezone import now_in_india


MONTH = r"jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|aug(?:ust)?|sep(?:tember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?"
DATE_PATTERN = re.compile(
    rf"\b(?:\d{{4}}-\d{{1,2}}-\d{{1,2}}|\d{{1,2}}[/-]\d{{1,2}}[/-]\d{{4}}|(?:{MONTH})\.?\s+\d{{1,2}}(?:st|nd|rd|th)?(?:\s*(?:-|–|—|to)\s*\d{{1,2}}(?:st|nd|rd|th)?)?,?\s+\d{{4}}|\d{{1,2}}(?:st|nd|rd|th)?(?:\s*(?:-|–|—|to)\s*\d{{1,2}}(?:st|nd|rd|th)?)?\s+(?:{MONTH})\.?,?\s+\d{{4}})\b",
    re.IGNORECASE,
)
DEADLINE_CUE = re.compile(
    r"(?:registration|register|application|apply|submission|submit|deadline|last date|closes|closing)",
    re.IGNORECASE,
)
TECH_TERMS = (
    "hackathon", "hack", "coding", "developer", "technology", "tech", "ai",
    "machine learning", "robotics", "software", "programming", "innovation challenge",
    "web3", "cybersecurity", "competitive programming",
)


def canonical_url(url: str) -> str:
    parsed = urlparse(url.strip())
    hostname = (parsed.hostname or "").lower()
    if not hostname:
        return url.strip()
    netloc = hostname
    path = re.sub(r"/+$", "", parsed.path) or "/"
    return urlunparse((parsed.scheme.lower() or "https", netloc, path, "", "", ""))


def _date_parts(value: str) -> tuple[date, date | None]:
    cleaned = re.sub(r"(?<=\d)(st|nd|rd|th)\b", "", value, flags=re.I)
    month_first_span = re.search(
        rf"\b({MONTH})\.?\s+(\d{{1,2}})\s*(?:-|–|—|to)\s*(\d{{1,2}}),?\s+(\d{{4}})\b",
        cleaned,
        re.I,
    )
    day_first_span = re.search(
        rf"\b(\d{{1,2}})\s*(?:-|–|—|to)\s*(\d{{1,2}})\s+({MONTH})\.?\s*,?\s+(\d{{4}})\b",
        cleaned,
        re.I,
    )
    try:
        if month_first_span:
            start_text = f"{month_first_span.group(1)} {month_first_span.group(2)}, {month_first_span.group(4)}"
            end_text = f"{month_first_span.group(1)} {month_first_span.group(3)}, {month_first_span.group(4)}"
            return date_parser.parse(start_text, fuzzy=True).date(), date_parser.parse(end_text, fuzzy=True).date()
        if day_first_span:
            start_text = f"{day_first_span.group(1)} {day_first_span.group(3)} {day_first_span.group(4)}"
            end_text = f"{day_first_span.group(2)} {day_first_span.group(3)} {day_first_span.group(4)}"
            return date_parser.parse(start_text, dayfirst=True, fuzzy=True).date(), date_parser.parse(end_text, dayfirst=True, fuzzy=True).date()
        start = date_parser.parse(cleaned, dayfirst=True, fuzzy=True).date()
        return start, None
    except (OverflowError, TypeError, ValueError):
        return date.min, None


def _date_matches(text: str) -> list[tuple[date, date | None, int, int]]:
    matches = []
    for match in DATE_PATTERN.finditer(text):
        start, end = _date_parts(match.group())
        if start != date.min:
            matches.append((start, end, match.start(), match.end()))
    return matches


def _is_deadline(text: str, start: int, end: int) -> bool:
    before = re.split(r"[\n.;|]", text[:start])[-1]
    after = re.split(r"[\n.;|]", text[end:])[0]
    context = f"{before[-100:]} {after[:30]}"
    return bool(DEADLINE_CUE.search(context))


def _as_datetime(value: date | None) -> datetime | None:
    return datetime.combine(value, time.min) if value else None


def extract_event_dates(text: str, today: datetime | None = None) -> tuple[datetime | None, datetime | None, datetime | None]:
    now = (today or now_in_india()).date()
    matches = _date_matches(text)
    event_dates = [item for item in matches if not _is_deadline(text, item[2], item[3])]
    deadlines = [item for item in matches if _is_deadline(text, item[2], item[3])]
    event = next((item for item in event_dates if (item[0] >= now or (item[1] and item[1] >= now))), None)
    deadline = next((item for item in deadlines if item[0] >= now), None)
    if not event:
        return None, None, _as_datetime(deadline[0] if deadline else None)
    return _as_datetime(event[0]), _as_datetime(event[1]), _as_datetime(deadline[0] if deadline else None)


def extract_dates(text: str, today: datetime | None = None) -> tuple[datetime | None, datetime | None]:
    start, _, deadline = extract_event_dates(text, today=today)
    return start, deadline


def _has_only_past_event_dates(text: str, today: datetime | None = None) -> bool:
    now = (today or now_in_india()).date()
    event_dates = [item for item in _date_matches(text) if not _is_deadline(text, item[2], item[3])]
    return bool(event_dates) and all((end or start) < now for start, end, _, _ in event_dates)


def _extract_eligibility(text: str) -> str:
    lines = [re.sub(r"\s+", " ", line).strip(" -*#") for line in text.splitlines()]
    for index, line in enumerate(lines):
        if re.search(r"eligib|who can|open to|participat|team requirements", line, re.I):
            result = " ".join(lines[index:index + 3])
            if result and len(result) > 18:
                return result[:700]
    return "Eligibility not specified; confirm on the organizer's page."


def _extract_registration_url(urls: list[str] | None) -> str | None:
    for url in urls or []:
        if not isinstance(url, str) or urlparse(url).scheme not in {"http", "https"}:
            continue
        if re.search(r"register|registration|apply|application|signup|sign-up|join", url, re.I):
            return canonical_url(url)
    return None


def _extract_team_size(text: str) -> str | None:
    match = re.search(r"(?:team size|teams? of|team of|members per team)\s*[:\-]?\s*(\d{1,2}\s*(?:-|–|to)\s*\d{1,2}|\d{1,2})", text, re.I)
    return re.sub(r"\s+", "", match.group(1)).replace("–", "-").replace("to", "-") if match else None


def _extract_prize(text: str) -> str | None:
    match = re.search(r"(?:prize(?:s| pool| money)?|rewards?)\s*[:\-]?\s*((?:₹|INR|Rs\.?|\$|USD)?\s?[\d,]+(?:\.\d+)?\s?(?:lakh|crore|million|k|usd|inr)?(?:\s*(?:total|in prizes))?)", text, re.I)
    return re.sub(r"\s+", " ", match.group(1)).strip() if match else None


def _extract_fee(text: str) -> str | None:
    if re.search(r"free (?:to (?:enter|attend|participate)|registration)|no (?:entry|registration) fee", text, re.I):
        return "Free"
    match = re.search(r"(?:registration fee|entry fee|participation fee)\s*[:\-]?\s*((?:₹|INR|Rs\.?|\$)\s?[\d,]+(?:\.\d+)?)", text, re.I)
    return re.sub(r"\s+", " ", match.group(1)).strip() if match else None


def _extract_location(text: str) -> str | None:
    if re.search(r"\bonline\b|\bvirtual\b|\bdigital\b|\bremote\b", text, re.I):
        return "Online"
    match = re.search(r"(?:location|venue|held at|in-person at)\s*[:\-]?\s*([^\n.;]{3,100})", text, re.I)
    if match:
        return re.sub(r"\s+", " ", match.group(1)).strip()
    if re.search(r"\bvellore\b", text, re.I):
        return "Vellore, India"
    return None


def _event_format(text: str) -> str:
    online = bool(re.search(r"\bonline\b|\bvirtual\b|\bdigital\b|\bremote\b", text, re.I))
    in_person = bool(re.search(r"\bin[- ]person\b|\boffline\b|\bon[- ]site\b", text, re.I))
    if online and in_person:
        return "Hybrid"
    if online:
        return "Online"
    if in_person:
        return "In person"
    return "Unknown"


def _event_type(title: str, text: str) -> str:
    haystack = f"{title} {text[:3000]}".lower()
    if "hackathon" in haystack or re.search(r"\bhacks?\b", haystack):
        return "Hackathon"
    if "competition" in haystack or "challenge" in haystack:
        return "Competition"
    return "Technical event"


def _tags(title: str, text: str) -> list[str]:
    haystack = f" {title} {text[:5000]}".lower()
    terms = (
        ("AI / ML", ("artificial intelligence", "machine learning", "genai", " ai ")),
        ("Web3", ("web3", "blockchain", "ethereum", "solidity")),
        ("Web development", ("web development", "frontend", "full stack", "web app")),
        ("FinTech", ("fintech", "financial technology", "finance")),
        ("Cloud", ("cloud", "google cloud", "aws", "azure")),
        ("Robotics", ("robotics", "robot", "iot", "embedded")),
        ("Open source", ("open source", "foss")),
        ("Design", ("design", "ux", "ui")),
        ("Cybersecurity", ("security", "cybersecurity", "ctf")),
    )
    return [label for label, words in terms if any(word in haystack for word in words)]


def event_is_relevant(title: str, text: str) -> bool:
    haystack = f"{title} {text[:3000]}".lower()
    return any(re.search(r"\bai\b", haystack) if term == "ai" else term in haystack for term in TECH_TERMS)


def build_event(*, title: str, text: str, url: str, source_id: str, snippet: str = "", links: list[str] | None = None, today: datetime | None = None) -> dict:
    normalized_text = re.sub(r"\n{3,}", "\n\n", text).strip()
    content = normalized_text or snippet
    start_at, end_at, deadline = extract_event_dates(content, today=today)
    organizer_match = re.search(r"(?:organized by|organiser|organizer|hosted by|presented by)\s*[:\-]?\s*([^\n.;]{2,100})", content, re.I)
    source = {"source_id": source_id, "url": canonical_url(url), "retrieved_at": now_in_india().isoformat()}
    return {
        "title": re.sub(r"\s+", " ", title).strip()[:300],
        "description": re.sub(r"\s+", " ", content)[:1200],
        "organizer": organizer_match.group(1).strip()[:200] if organizer_match else None,
        "url": canonical_url(url),
        "source_id": source_id,
        "sources": [source],
        "start_at": start_at,
        "end_at": end_at,
        "registration_deadline": deadline,
        "registration_url": _extract_registration_url(links),
        "registration_status": "UNVERIFIED",
        "verification_status": "UNVERIFIED",
        "location": _extract_location(content),
        "event_format": _event_format(content),
        "eligibility": _extract_eligibility(content),
        "eligibility_label": "UNCLEAR",
        "eligibility_reason": "Eligibility details are not clear on the extracted source page.",
        "event_type": _event_type(title, content),
        "team_size": _extract_team_size(content),
        "prize_pool": _extract_prize(content),
        "registration_fee": _extract_fee(content),
        "tags": _tags(title, content),
        "source_verified": bool(content),
        "retrieved_at": now_in_india().replace(tzinfo=None),
        "_past_event_only": _has_only_past_event_dates(content, today=today),
    }


def is_duplicate(candidate: dict, existing: list[dict]) -> bool:
    candidate_url = canonical_url(candidate["url"])
    candidate_title = re.sub(r"\W+", " ", candidate["title"].lower()).strip()
    candidate_date = candidate.get("start_at")
    candidate_organizer = re.sub(r"\W+", " ", (candidate.get("organizer") or "").lower()).strip()
    for event in existing:
        if candidate_url == canonical_url(event["url"]):
            return True
        urls = {canonical_url(item.get("url", "")) for item in event.get("sources", [])}
        if candidate_url in urls:
            return True
        existing_title = re.sub(r"\W+", " ", event["title"].lower()).strip()
        similarity = SequenceMatcher(None, candidate_title, existing_title).ratio()
        existing_date = event.get("start_at")
        near_date = bool(candidate_date and existing_date and abs((candidate_date.date() - existing_date.date()).days) <= 2)
        organizer_match = bool(candidate_organizer and candidate_organizer == re.sub(r"\W+", " ", (event.get("organizer") or "").lower()).strip())
        if similarity >= 0.94 or (similarity >= 0.82 and near_date and (organizer_match or not candidate_organizer)):
            event["sources"] = list(event.get("sources", [])) + list(candidate.get("sources", []))
            return True
    return False
