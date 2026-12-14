import json
import logging
import os
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation
from urllib.parse import urlparse

from .eligibility import classify_eligibility
from .event_parser import build_event, canonical_url, event_is_relevant, is_duplicate
from .sources import SOURCES, EventSource
from .verification import verify_events
from ..timezone import now_in_india

logger = logging.getLogger(__name__)
MAX_RESULTS_PER_SOURCE = 6
MAX_FETCH_BATCH = 10
TERMINAL_RUN_STATUSES = {"COMPLETED", "FAILED", "CANCELLED"}
EVENT_OUTPUT_SCHEMA = {
    "type": "object",
    "properties": {
        "status": {"type": "string"},
        "reason": {"type": "string"},
        "events": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "event_name": {"type": "string"},
                    "organiser": {"type": "string"},
                    "event_dates": {"type": "string"},
                    "registration_deadline": {"type": "string"},
                    "mode": {"type": "string"},
                    "location": {"type": "string"},
                    "eligibility": {"type": "string"},
                    "team_size": {"type": "string"},
                    "prize_pool": {"type": "string"},
                    "registration_url": {"type": "string"},
                    "event_url": {"type": "string"},
                    "themes": {"type": "string"},
                },
                "required": ["event_name", "event_url"],
            },
        },
    },
    "required": ["status", "reason", "events"],
}


class TinyFishConfigurationError(RuntimeError):
    pass


class TinyFishDiscoveryError(RuntimeError):
    pass


@dataclass
class SourceResult:
    source_id: str
    source_name: str
    status: str
    found: int = 0
    message: str | None = None
    retrieved_at: datetime = field(default_factory=lambda: now_in_india().replace(tzinfo=None))


class TinyFishDiscovery:
    def __init__(self, client=None, sources: tuple[EventSource, ...] = SOURCES):
        self.sources = sources
        self.run_ids: list[str] = []
        self.usage = {
            "search_calls": 0,
            "search_results": 0,
            "fetch_urls": 0,
            "automation_runs": 0,
            "wallet_balance_before": None,
            "wallet_balance_after": None,
            "wallet_debit": None,
            "actual_consumption_available": False,
            "wallet_delta_scope": "",
        }
        if client is not None:
            self.client = client
            return
        if not os.getenv("TINYFISH_API_KEY", "").strip():
            raise TinyFishConfigurationError(
                "Live backend discovery requires a TinyFish REST API key. MCP OAuth is not a backend API credential; set TINYFISH_API_KEY in the backend environment."
            )
        try:
            from tinyfish import TinyFish
        except ImportError as error:
            raise TinyFishConfigurationError(
                "The TinyFish Python SDK is not installed. Install backend/requirements.txt."
            ) from error
        self.client = TinyFish(timeout=150.0)

    @staticmethod
    def _value(item, name: str, default=None):
        if isinstance(item, dict):
            return item.get(name, default)
        return getattr(item, name, default)

    @classmethod
    def _run_status(cls, run) -> str:
        status = cls._value(run, "status", "")
        return str(getattr(status, "value", status)).upper().split(".")[-1]

    def _wallet_balance(self) -> str | None:
        try:
            wallet = self.client.wallet.get()
            balance = self._value(wallet, "available_balance")
            if balance is None:
                balance = self._value(wallet, "balance")
            return str(balance) if balance is not None else None
        except Exception as error:
            logger.info("TinyFish wallet usage is unavailable: %s", error)
            return None

    @staticmethod
    def _safe_source_error(source: EventSource, error: Exception) -> SourceResult:
        logger.warning("TinyFish source step failed for %s: %s", source.id, error)
        return SourceResult(
            source_id=source.id,
            source_name=source.name,
            status="error",
            message="TinyFish could not complete this source step; see backend logs for the error.",
        )

    def _automation_events(self, source: EventSource, query: str | None) -> tuple[list[dict], str | None]:
        """Use the documented async TinyAgent SDK flow; inspect every run before retrying."""
        goal = (
            "Find upcoming student hackathons and technical events for participants in India "
            f"on this source. User topic: {query or 'all relevant hackathons and technical events'}. "
            "Use the website's visible listing filters and pagination where needed. Extract only "
            "events actually displayed on the page. Return event name, organiser, event dates, "
            "registration deadline, mode, location, eligibility, team size, prize pool, registration "
            "URL, event detail URL, and themes. Return empty events if none are shown. Use status "
            "success only when real event rows were read; use blocked for CAPTCHA/access denial, "
            "incomplete for partial results, otherwise no_results. Unknown fields must be empty strings."
        )
        try:
            queued = self.client.agent.queue(
                url=source.homepage,
                goal=goal,
                output_schema=EVENT_OUTPUT_SCHEMA,
            )
            error = self._value(queued, "error")
            run_id = self._value(queued, "run_id") or self._value(queued, "id")
            if error:
                return [], f"TinyAgent queue failed: {self._value(error, 'message', str(error))}"
            if not run_id:
                return [], "TinyAgent did not return a run ID; no retry was attempted."
            self.run_ids.append(str(run_id))
            self.usage["automation_runs"] += 1

            # Poll the original run to a terminal state. A timeout is not retried blindly.
            run = None
            for _ in range(90):
                run = self.client.runs.get(str(run_id))
                status = self._run_status(run)
                if status in TERMINAL_RUN_STATUSES:
                    break
                time.sleep(2)
            if run is None or self._run_status(run) not in TERMINAL_RUN_STATUSES:
                # Make one final status read before leaving a timed-out run alone.
                run = self.client.runs.get(str(run_id))
                if self._run_status(run) not in TERMINAL_RUN_STATUSES:
                    return [], f"TinyAgent run {run_id} is still active; status was checked and no retry was attempted."

            status = self._run_status(run)
            if status != "COMPLETED":
                run_error = self._value(run, "error")
                return [], f"TinyAgent run {run_id} ended {status}: {self._value(run_error, 'message', 'no error details returned')}"
            result = self._value(run, "result", {}) or {}
            if isinstance(result, str):
                try:
                    result = json.loads(result)
                except (TypeError, ValueError):
                    return [], "TinyAgent completed without structured event data."
            if not isinstance(result, dict):
                return [], "TinyAgent completed with an unexpected result shape."
            task_status = str(result.get("status", "")).lower()
            if task_status not in {"success", "completed", ""}:
                return [], f"TinyAgent reported {task_status}: {result.get('reason', 'no details')}"

            output = []
            for item in result.get("events", []):
                if not isinstance(item, dict):
                    continue
                event_url = str(item.get("event_url", "")).strip()
                title = str(item.get("event_name", "")).strip()
                if not title or not event_url or urlparse(event_url).scheme not in {"https", "http"}:
                    continue
                extracted_text = "\n".join(
                    f"{label}: {item.get(key, '')}"
                    for label, key in (
                        ("Organiser", "organiser"), ("Event dates", "event_dates"),
                        ("Registration deadline", "registration_deadline"),
                        ("Mode", "mode"), ("Location", "location"),
                        ("Eligibility", "eligibility"), ("Team size", "team_size"),
                        ("Prize pool", "prize_pool"), ("Themes", "themes"),
                    ) if item.get(key)
                )
                if not event_is_relevant(title, extracted_text):
                    continue
                event = build_event(
                    title=title,
                    text=extracted_text,
                    url=event_url,
                    source_id=source.id,
                    links=[str(item.get("registration_url", ""))],
                )
                if item.get("organiser"):
                    event["organizer"] = str(item["organiser"])[:200]
                if item.get("registration_url"):
                    event["registration_url"] = str(item["registration_url"])
                if item.get("team_size"):
                    event["team_size"] = str(item["team_size"])
                if item.get("prize_pool"):
                    event["prize_pool"] = str(item["prize_pool"])
                output.append(event)
            return output, None
        except Exception as error:
            logger.warning("TinyAgent automation failed for %s: %s", source.id, error)
            return [], "TinyFish browser automation failed for this source; see backend logs."

    def discover(
        self,
        query: str | None = None,
        profile=None,
        search_window_days: int = 60,
        progress_callback=None,
    ) -> tuple[list[dict], list[SourceResult]]:
        candidates: list[dict] = []
        statuses: list[SourceResult] = []
        self.usage["wallet_balance_before"] = self._wallet_balance()

        def report(stage: str, progress: int, message: str):
            if progress_callback:
                progress_callback(stage, progress, message, statuses)

        for source_index, source in enumerate(self.sources, start=1):
            profile_terms = " ".join((getattr(profile, "interests", []) or [])[:5]) if profile else ""
            user_query = f" {query.strip()}" if query and query.strip() else ""
            matches = []
            search_errors = []
            seen_urls = set()
            for domain in source.domains:
                query_text = (
                    f"upcoming hackathon technical events India {search_window_days} days "
                    f"{source.query}{user_query} {profile_terms} site:{domain}"
                ).strip()
                try:
                    response = self.client.search.query(query=query_text, location="IN", language="en")
                    self.usage["search_calls"] += 1
                    results = self._value(response, "results", []) or []
                    self.usage["search_results"] += len(results)
                except Exception as error:
                    search_errors.append(str(error))
                    logger.warning("TinyFish search failed for %s (%s): %s", source.id, domain, error)
                    continue
                for result in results:
                    url = str(self._value(result, "url", "")).strip()
                    host = (urlparse(url).hostname or "").lower()
                    if not url or not any(host == domain or host.endswith(f".{domain}") for domain in source.domains):
                        continue
                    if urlparse(url).scheme not in {"http", "https"}:
                        continue
                    normalized_url = canonical_url(url)
                    if normalized_url in seen_urls:
                        continue
                    seen_urls.add(normalized_url)
                    matches.append({
                        "title": str(self._value(result, "title", "")).strip(),
                        "snippet": str(self._value(result, "snippet", "")).strip(),
                        "url": url,
                        "source_id": source.id,
                    })
                    if len(matches) >= MAX_RESULTS_PER_SOURCE:
                        break
                if len(matches) >= MAX_RESULTS_PER_SOURCE:
                    break
            if matches:
                candidates.extend(matches)
                statuses.append(SourceResult(
                    source_id=source.id,
                    source_name=source.name,
                    status="search_complete",
                    found=len(matches),
                    message=(f"Some official domain searches failed: {len(search_errors)} of {len(source.domains)}." if search_errors else None),
                ))
            elif search_errors:
                statuses.append(self._safe_source_error(source, RuntimeError(f"{len(search_errors)} source-domain searches failed.")))
            else:
                statuses.append(SourceResult(
                    source_id=source.id,
                    source_name=source.name,
                    status="no_results",
                    message="TinyFish Search returned no event pages for this source.",
                ))
            report("search", int(20 * source_index / max(1, len(self.sources))), f"TinyFish Search checked {source.name} ({source_index}/{len(self.sources)}).")

        fetched_by_url: dict[str, object] = {}
        candidate_urls = list(dict.fromkeys(candidate["url"] for candidate in candidates))
        for offset in range(0, len(candidate_urls), MAX_FETCH_BATCH):
            batch = candidate_urls[offset:offset + MAX_FETCH_BATCH]
            try:
                response = self.client.fetch.get_contents(urls=batch, links=True, ttl=0)
                results = self._value(response, "results", []) or []
                for page in results:
                    page_url = str(self._value(page, "final_url", "") or self._value(page, "url", ""))
                    if page_url:
                        fetched_by_url[canonical_url(page_url)] = page
                self.usage["fetch_urls"] += len(results)
            except Exception as error:
                logger.warning("TinyFish fetch batch failed: %s", error)
            done = min(offset + len(batch), len(candidate_urls))
            report("fetch", 20 + int(30 * done / max(1, len(candidate_urls))), f"TinyFish Fetch read {done} of {len(candidate_urls)} event pages.")

        extracted: list[dict] = []
        for candidate in candidates:
            page = fetched_by_url.get(canonical_url(candidate["url"]))
            if page is None:
                parsed_candidate = urlparse(candidate["url"])
                page = next((result for url, result in fetched_by_url.items() if urlparse(url).hostname == parsed_candidate.hostname and urlparse(url).path == parsed_candidate.path), None)
            if page is None:
                continue
            title = str(self._value(page, "title", "") or candidate["title"] or "").strip()
            text = str(self._value(page, "text", "")).strip()
            if not title or not event_is_relevant(title, text or candidate["snippet"]):
                continue
            raw_links = self._value(page, "links", []) or []
            links = [str(self._value(link, "url", "") or self._value(link, "href", "") or link) for link in raw_links]
            event = build_event(
                title=title,
                text=text,
                url=str(self._value(page, "final_url", "") or self._value(page, "url", "") or candidate["url"]),
                source_id=candidate["source_id"],
                snippet=candidate["snippet"],
                links=links,
            )
            if event.pop("_past_event_only"):
                continue
            if event["start_at"] and event["start_at"].date() > (now_in_india() + timedelta(days=search_window_days)).date():
                continue
            event["description"] = event["description"] or candidate["snippet"]
            if not is_duplicate(event, extracted):
                extracted.append(event)

        # Search and Fetch remain the normal path. Use TinyAgent only for actual source listings
        # that those APIs failed to yield events from (for example JavaScript-rendered boards).
        for source_index, source in enumerate(self.sources, start=1):
            if any(event["source_id"] == source.id or any(item.get("source_id") == source.id for item in event.get("sources", [])) for event in extracted):
                continue
            source_status = next((item for item in statuses if item.source_id == source.id), None)
            automated, automation_error = self._automation_events(source, query)
            for event in automated:
                if event.pop("_past_event_only", False):
                    continue
                if event["start_at"] and event["start_at"].date() > (now_in_india() + timedelta(days=search_window_days)).date():
                    continue
                if not is_duplicate(event, extracted):
                    extracted.append(event)
            if source_status:
                if automated:
                    source_status.status = "complete"
                    source_status.found = len(automated)
                    source_status.message = "TinyFish Search/Fetch found no extractable event; TinyAgent used the source listing."
                elif automation_error:
                    source_status.status = "partial"
                    source_status.message = automation_error
            report("automation", 50 + int(35 * source_index / max(1, len(self.sources))), f"Checked dynamic listings on {source.name}.")

        for event in extracted:
            if profile is not None:
                event["eligibility_label"], event["eligibility_reason"] = classify_eligibility(event, profile)

        try:
            _, verified_pages = verify_events(self.client, extracted)
            self.usage["fetch_urls"] += verified_pages
        except Exception as error:
            logger.warning("TinyFish registration verification had an error: %s", error)
            for event in extracted:
                event["registration_status"] = "UNVERIFIED"
                event["verification_status"] = "UNVERIFIED"
                event["verification_reason"] = "TinyFish verification could not be completed."

        for status in statuses:
            source_events = [event for event in extracted if event["source_id"] == status.source_id or any(item.get("source_id") == status.source_id for item in event.get("sources", []))]
            status.found = len(source_events)
            if status.status == "error":
                continue
            if status.status not in {"partial"}:
                status.status = "complete" if source_events else ("no_results" if status.status == "no_results" else "complete")
            if not source_events and not status.message:
                status.message = "TinyFish checked the source but no in-window events were verified."

        if statuses and all(status.status in {"error", "partial"} for status in statuses) and not extracted:
            raise TinyFishDiscoveryError("TinyFish Search, Fetch, and browser automation could not retrieve data from any configured source.")

        self.usage["wallet_balance_after"] = self._wallet_balance()
        before = self.usage["wallet_balance_before"]
        after = self.usage["wallet_balance_after"]
        if before is not None and after is not None:
            try:
                self.usage["wallet_debit"] = str(max(Decimal("0"), Decimal(before) - Decimal(after)))
                self.usage["actual_consumption_available"] = True
                self.usage["wallet_delta_scope"] = "Observed balance change across this run; concurrent TinyFish account usage may be included."
            except (ValueError, InvalidOperation):
                pass
        report("verification", 90, "Eligibility and live registration checks are complete.")
        return extracted, statuses
