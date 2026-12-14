import csv
import hashlib
import io
from datetime import datetime, timezone


def _ics_escape(value: str) -> str:
    return (
        value.replace("\\", "\\\\")
        .replace(";", "\\;")
        .replace(",", "\\,")
        .replace("\n", "\\n")
    )


def _csv_safe(value: object) -> str:
    text = "" if value is None else str(value)
    if text.lstrip().startswith(("=", "+", "-", "@")):
        return f"'{text}"
    return text


def export_events(events, export_format: str) -> tuple[bytes, str, str]:
    if export_format == "json":
        import json

        payload = [
            {
                "title": event.title,
                "description": event.description,
                "organizer": getattr(event, "organizer", None),
                "url": event.url,
                "registration_url": getattr(event, "registration_url", None),
                "sources": getattr(event, "sources", None) or [],
                "source": event.source_id,
                "start_at": event.start_at.isoformat() if event.start_at else None,
                "end_at": event.end_at.isoformat() if getattr(event, "end_at", None) else None,
                "registration_deadline": (
                    event.registration_deadline.isoformat()
                    if event.registration_deadline
                    else None
                ),
                "location": event.location,
                "format": event.event_format,
                "eligibility": event.eligibility,
                "eligibility_label": getattr(event, "eligibility_label", "UNCLEAR"),
                "eligibility_reason": getattr(event, "eligibility_reason", "Eligibility not stated."),
                "registration_status": getattr(event, "registration_status", "UNVERIFIED"),
                "verification_status": getattr(event, "verification_status", "UNVERIFIED"),
                "verification_reason": getattr(event, "verification_reason", "Not verified."),
                "team_size": getattr(event, "team_size", None),
                "registration_fee": getattr(event, "registration_fee", None),
                "prize_pool": getattr(event, "prize_pool", None),
                "tags": event.tags,
                "relevance_score": event.relevance_score,
                "saved": event.is_saved,
            }
            for event in events
        ]
        return (
            json.dumps(payload, indent=2, ensure_ascii=False).encode("utf-8"),
            "application/json",
            "events.json",
        )

    if export_format == "csv":
        output = io.StringIO(newline="")
        fields = [
            "title",
            "description",
            "organizer",
            "url",
            "registration_url",
            "sources",
            "source",
            "start_at",
            "end_at",
            "registration_deadline",
            "location",
            "format",
            "eligibility",
            "eligibility_label",
            "eligibility_reason",
            "registration_status",
            "verification_status",
            "team_size",
            "registration_fee",
            "prize_pool",
            "tags",
            "relevance_score",
            "saved",
        ]
        writer = csv.DictWriter(output, fieldnames=fields)
        writer.writeheader()
        for event in events:
            row = {
                "title": event.title,
                "description": event.description,
                "organizer": getattr(event, "organizer", None) or "",
                "url": event.url,
                "registration_url": getattr(event, "registration_url", None) or "",
                "sources": " | ".join(source.get("url", "") for source in (getattr(event, "sources", None) or []) if source.get("url")),
                "source": event.source_id,
                "start_at": event.start_at.isoformat() if event.start_at else "",
                "end_at": event.end_at.isoformat() if getattr(event, "end_at", None) else "",
                "registration_deadline": (
                    event.registration_deadline.isoformat()
                    if event.registration_deadline
                    else ""
                ),
                "location": event.location or "",
                "format": event.event_format,
                "eligibility": event.eligibility,
                "eligibility_label": getattr(event, "eligibility_label", "UNCLEAR"),
                "eligibility_reason": getattr(event, "eligibility_reason", "Eligibility not stated."),
                "registration_status": getattr(event, "registration_status", "UNVERIFIED"),
                "verification_status": getattr(event, "verification_status", "UNVERIFIED"),
                "team_size": getattr(event, "team_size", None) or "",
                "registration_fee": getattr(event, "registration_fee", None) or "",
                "prize_pool": getattr(event, "prize_pool", None) or "",
                "tags": ", ".join(event.tags or []),
                "relevance_score": event.relevance_score,
                "saved": event.is_saved,
            }
            writer.writerow({field: _csv_safe(value) for field, value in row.items()})
        return output.getvalue().encode("utf-8"), "text/csv; charset=utf-8", "events.csv"

    if export_format == "ics":
        lines = [
            "BEGIN:VCALENDAR",
            "VERSION:2.0",
            "PRODID:-//EventRadar AI//Hackathon Radar//EN",
            "CALSCALE:GREGORIAN",
            "METHOD:PUBLISH",
        ]
        for event in events:
            if not event.start_at:
                continue
            uid = hashlib.sha256(event.url.encode("utf-8")).hexdigest()
            lines.extend(
                [
                    "BEGIN:VEVENT",
                    f"UID:{uid}@eventradar.ai",
                    f"DTSTAMP:{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}",
                    f"DTSTART;VALUE=DATE:{event.start_at:%Y%m%d}",
                    f"SUMMARY:{_ics_escape(event.title)}",
                    f"DESCRIPTION:{_ics_escape(event.description or '')}\\nRegistration: {_ics_escape(getattr(event, 'registration_url', None) or 'Not stated')}\\nRegistration deadline: {_ics_escape(event.registration_deadline.isoformat() if event.registration_deadline else 'Not stated')}\\nEligibility: {_ics_escape(event.eligibility or 'Not stated')}\\nRegistration status: {_ics_escape(getattr(event, 'registration_status', None) or 'UNVERIFIED')}",
                    f"URL:{_ics_escape(event.url)}",
                ]
            )
            if event.location:
                lines.append(f"LOCATION:{_ics_escape(event.location)}")
            if event.end_at:
                from datetime import timedelta

                lines.append(f"DTEND;VALUE=DATE:{(event.end_at + timedelta(days=1)):%Y%m%d}")
            lines.append("END:VEVENT")
        lines.append("END:VCALENDAR")
        body = "\r\n".join(lines) + "\r\n"
        return body.encode("utf-8"), "text/calendar; charset=utf-8", "eventradar-events.ics"

    raise ValueError(f"Unsupported export format: {export_format}")
