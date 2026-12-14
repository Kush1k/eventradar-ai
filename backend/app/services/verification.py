import re
from datetime import datetime

from ..timezone import now_in_india


def classify_registration_status(event: dict, page_text: str = "", today=None) -> tuple[str, str]:
    now_date = (today or now_in_india()).date()
    text = (page_text or "").lower()
    if re.search(r"event (?:has been )?cancelled|hackathon (?:has been )?cancelled|cancelled by organiser|event postponed indefinitely", text):
        return "CANCELLED", "The fetched page says this event was cancelled or postponed indefinitely."
    event_end = event.get("end_at") or event.get("start_at")
    if event_end and event_end.date() < now_date:
        return "CLOSED", "The event date has passed."
    deadline = event.get("registration_deadline")
    if deadline and deadline.date() < now_date:
        return "CLOSED", "The extracted registration deadline has passed."
    if re.search(r"registration (?:is )?(?:closed|over)|applications? (?:are )?closed|registration deadline has passed|no longer accepting (?:applications|registrations)|registration ended", text):
        return "CLOSED", "The fetched registration page says applications or registration are closed."
    if re.search(r"registration (?:is )?(?:open|live)|register (?:now|below|here)|apply (?:now|below|here)|applications? (?:are )?open|registration open|registration ends|submit your application", text):
        return "OPEN", "The fetched page explicitly indicates that registration is accepting participants."
    return "UNVERIFIED", "The fetched page did not establish an open or closed registration status."


def verify_events(client, events: list[dict]) -> dict[str, str]:
    """Verify event and registration pages via TinyFish Fetch, never via direct scraping."""
    urls = []
    for event in events:
        target = event.get("registration_url") or event.get("url")
        if target and target not in urls:
            urls.append(target)
    pages = {}
    errors = {}
    for offset in range(0, len(urls), 10):
        batch = urls[offset:offset + 10]
        try:
            response = client.fetch.get_contents(urls=batch, links=False, ttl=0)
            for page in getattr(response, "results", []) or []:
                page_url = getattr(page, "final_url", None) or getattr(page, "url", None)
                if isinstance(page, dict):
                    page_url = page.get("final_url") or page.get("url")
                if page_url:
                    page_text = getattr(page, "text", "")
                    if isinstance(page, dict):
                        page_text = page.get("text", "")
                    pages[str(page_url)] = str(page_text or "")
            for error in getattr(response, "errors", []) or []:
                error_url = getattr(error, "url", None) if not isinstance(error, dict) else error.get("url")
                error_message = getattr(error, "error", None) if not isinstance(error, dict) else error.get("error")
                if error_url:
                    errors[str(error_url)] = str(error_message or "TinyFish could not fetch the page.")
        except Exception as error:
            for url in batch:
                errors[url] = "TinyFish could not verify this URL."

    outcomes = {}
    for event in events:
        target = event.get("registration_url") or event.get("url")
        match_url = next((url for url in pages if url == target or url.rstrip("/") == str(target).rstrip("/")), None)
        error = errors.get(target)
        if match_url:
            event["verification_status"] = "VERIFIED"
            status, reason = classify_registration_status(event, pages[match_url])
        else:
            event["verification_status"] = "UNVERIFIED"
            status, reason = classify_registration_status(event, "")
            if error:
                reason = f"TinyFish could not verify the registration page ({error})."
        event["registration_status"] = status
        event["verification_reason"] = reason
        event["retrieved_at"] = datetime.utcnow()
        outcomes[target or event.get("url", "")] = event["verification_status"]
    return outcomes, len(pages)
