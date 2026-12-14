# EventRadar AI

EventRadar AI is a student-focused hackathon and technical-event radar. The React app talks to a FastAPI backend. The backend uses the official TinyFish Python SDK for live Search and Fetch, and calls TinyAgent only when those tools do not yield event details from a source listing. It normalises and deduplicates results, checks eligibility and registration status, persists source evidence, ranks events against a saved profile, and offers CSV, JSON and iCalendar exports.

## Current implementation

- Discovery sources: Devfolio, Unstop, Luma, Major League Hacking, GDG Community and VIT Vellore.
- Search and extraction stay within TinyFish Search, Fetch and the documented TinyAgent SDK. There is no ordinary web-search or alternate scraping fallback.
- TinyAgent fallbacks use asynchronous `agent.queue()` and `runs.get()` calls. Terminal state is checked before the run is accepted; the backend does not blindly retry a timed-out run.
- Events retain every source URL when duplicates are merged.
- Registration status is `OPEN` only when a fetched page explicitly indicates that registration is accepting participants. Closed, cancelled and unverified records are kept distinct.
- The default search window is 60 days. Smaller live inventories are reported as returned; the app does not fill them with sample data.
- Source status, retrieval time, discovery progress, run IDs and usage counts appear in Source Monitor.
- No account is registered for an event, and no wallet top-up or auto-reload setting is changed.

## Architecture

- `frontend/` — React 19, Vite, React Router, Axios and the EventRadar pages.
- `backend/app/main.py` — FastAPI endpoints, asynchronous discovery status, profiles and exports.
- `backend/app/services/tinyfish_service.py` — TinyFish SDK client, source searches, batched fetches, dynamic-page fallback, run polling and usage observations.
- `backend/app/services/event_parser.py` — date, registration, team, prize, mode and topic extraction; URL normalisation and duplicate matching.
- `backend/app/services/eligibility.py` — deterministic student eligibility classification.
- `backend/app/services/verification.py` — TinyFish Fetch registration-page checks and conservative status classification.
- `backend/app/services/ranking.py` — transparent profile ranking; ineligible, closed and cancelled events are not recommended.
- `backend/app/models.py` — SQLite persistence for events, student profiles, source checks and discovery runs.
- `backend/app/services/exports.py` — CSV, JSON and iCalendar generation.

TinyFish MCP authentication in an editor is OAuth 2.1. A deployed Python service cannot inherit that editor session. Per TinyFish's [authentication guide](https://docs.tinyfish.ai/authentication), the Python SDK uses a REST API key in `TINYFISH_API_KEY`; the SDK handles the API calls from the backend. TinyFish MCP tool availability does not transfer to Render or another deployment.

## Setup

Requirements: Python 3.11+ and Node.js 20.19+ or 22.12+.

1. Create a TinyFish API key at [agent.tinyfish.ai/api-keys](https://agent.tinyfish.ai/api-keys). Store it in `backend/.env`; do not put it in a `VITE_` variable or React source.
2. Install and configure the backend:

   ```powershell
   cd backend
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   python -m pip install -r requirements-dev.txt
   Copy-Item .env.example .env
   # Set TINYFISH_API_KEY in .env
   uvicorn app.main:app --reload
   ```

3. Start the frontend in a separate terminal:

   ```powershell
   cd frontend
   npm install
   npm run dev
   ```

The local API is `http://127.0.0.1:8000`; API documentation is at `/docs`. Vite proxies `/api` to the backend. The application does not expose the key to the browser.

## TinyFish integration and usage

TinyFish documentation used during implementation:

- [For coding agents](https://docs.tinyfish.ai/for-coding-agents)
- [Authentication](https://docs.tinyfish.ai/authentication)
- [TinyAgent endpoints and async run flow](https://docs.tinyfish.ai/tinyagent/api/agent/endpoints)
- [TinyAgent run lifecycle](https://docs.tinyfish.ai/tinyagent/explanation/runs)
- [TinySearch reference](https://docs.tinyfish.ai/tinysearch/reference)
- [TinyFetch reference](https://docs.tinyfish.ai/tinyfetch/reference)
- [Wallet](https://docs.tinyfish.ai/wallet)

Each discovery queries all six configured source domains, fetches up to six candidate pages per source in batches of at most ten URLs, and uses a TinyAgent listing run when a source has no event details from Search and Fetch. Event or registration URLs are fetched again with a zero cache TTL for current verification. TinyFish Search and Fetch have free Hobby allowances; rates differ by plan. TinyAgent automation is metered and may consume wallet credit. Source Monitor reports call counts, fetched URL counts, automation run IDs, and before/after wallet balances when the authenticated account exposes them. A balance change is labelled as an observed run-window delta because concurrent account activity can affect it. The app never tops up the wallet.

## API

- `GET /api/health` — backend and REST-key readiness (does not expose credentials).
- `GET /api/sources` — configured official source domains.
- `GET /api/source-health` — latest status, timestamp and event count per source.
- `GET /api/tinyfish/usage` — read-only wallet balance when available.
- `GET /api/profile`, `PUT /api/profile` — default student profile.
- `GET /api/profiles`, `POST /api/profiles`, `GET/PUT /api/profiles/{id}` — additional profiles.
- `POST /api/discover` — start a live discovery session; returns a run ID.
- `GET /api/discover/{run_id}` — poll progress, source activity, results and usage.
- `GET /api/discovery-runs` — recent discovery sessions.
- `GET /api/events`, `GET /api/events/{id}`, `PUT /api/events/{id}/save` — filter and manage opportunities.
- `GET /api/export/csv`, `/api/export/json`, `/api/export/ics` — export upcoming persisted events.
- `GET /api/events/export?format=csv|json|ics` — compatibility route.

## Testing and build checks

```powershell
cd backend
python -m pytest
cd ..\frontend
npm run lint
npm run build
```

Automated backend tests mock TinyFish responses for deterministic cases. Live TinyFish Search and Fetch calls are separate integration checks and must not be described as backend credential tests unless the backend API key is configured.

## Deployment

- **Render:** use the root `render.yaml`; set `TINYFISH_API_KEY` and `CORS_ORIGINS` in the service environment. The blueprint persists SQLite under `/var/data`.
- **Vercel:** deploy `frontend/` and set `VITE_API_URL` to the deployed API origin ending in `/api`.
- Set the backend API key independently on each deployment. The editor's MCP OAuth connection does not authenticate the deployed app.

## Limits

Search coverage and date details depend on what each source page exposes at retrieval time. Missing dates, unclear eligibility, and inaccessible registration pages remain unknown or unverified. A source listing is not treated as proof that registration is open. The 15-event target is not padded when current source pages yield fewer verified events. Confirm final eligibility, event dates and registration terms with the organiser.
