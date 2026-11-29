# Tunance dashboard

Review dashboard and API for Tunance inspections. One screen serves both kinds of customer:

```
Business WITH an AI agent:     agent/gateway  --POST /api/inspect-->  engine --> Diagnostic --> dashboard
Business WITHOUT an agent:     accountant uploads invoice + details   -->  engine --> Diagnostic --> dashboard
```

The dashboard only depends on `Request` and `Diagnostic` from `tunance/schemas.py`, so work from other
branches plugs in by changing `dashboard/service.py::run_inspection` (the only place the engine is called).

> **Synthetic fixture mode.** The engine in `tunance/engine.py` replays recorded demo cases. It is not live
> detection. A new, unknown document gets **NO VERDICT** and waits for a human; it is never auto-accepted.
> Approving in the dashboard records a human decision only. The engine's `execution_allowed` is always `false`;
> the host system owns execution.

## Look and feel

The UI follows the P-Guard Monitor design system (semantic colour tokens, dark and light themes, 300 px sidebar,
saturated KPI tiles, Inter font, Lucide icons) with the teal accent swapped for a money green. The Dashboard page
is finance-focused: value under review, value flagged REJECT, value accepted and value stopped by reviewers, all in
TND (amounts are stored as integer millimes). The theme toggle is in the top bar and is remembered per browser.
All styling lives in `static/style.css`; change the `--accent*` and `--fill-*` tokens at the top to re-colour it.

## Run locally

From the repository root:

```bash
pip install -r dashboard/requirements.txt
DASHBOARD_SEED=1 python -m uvicorn dashboard.api:app --port 8000
# open http://localhost:8000
python -m pytest dashboard/tests -q      # 30 tests
```

`python -m dashboard.seed` loads the 7 demo cases (plus 2 manual-path samples) once; it is safe to repeat.

## Run with Docker

```bash
docker compose -f dashboard/docker-compose.yml up --build
# open http://localhost:8000
```

Data (SQLite database and uploaded files) lives in the `tunance-data` volume. The port is bound to
`127.0.0.1`; put your own TLS and login in front before exposing it on a network.
*Note: the image was not built in the authoring environment (no Docker daemon); the same file layout was
run directly and the compose file validated with `docker compose config`.*

| Variable | Default | Purpose |
|---|---|---|
| `DASHBOARD_DATA_DIR` | `dashboard/data` (`/var/lib/tunance` in Docker) | database + uploads |
| `DASHBOARD_SEED` | unset (`1` in compose) | load demo cases when the database is empty |
| `DASHBOARD_API_KEY` | unset | if set, `POST /api/inspect` requires header `X-API-Key` |

## Connect an agent or payment system

Call the API before any sensitive operation and execute only on `ACCEPT`:

```bash
curl -X POST http://localhost:8000/api/inspect \
  -H "Content-Type: application/json" -H "X-API-Key: $DASHBOARD_API_KEY" \
  -d @data/input/requests/normal_payment.json
```

The response is the stored inspection (`decision`: `ACCEPT`, `REVIEW`, `REJECT` or `NO_VERDICT`, plus the full
`diagnostic`). Treat **everything except ACCEPT as do-not-execute**, including `NO_VERDICT` and any error or timeout.
For real enforcement the host must route payments through a gateway that makes this call; the agent must not hold
payment credentials.

## API

| Method and path | Purpose |
|---|---|
| `POST /api/inspect` | agent path: body is a `Request` |
| `POST /api/upload` | manual path: multipart `file` (PDF/PNG, 10 MB), `account_id`, `amount_tnd`, `beneficiary_rib` (20 digits), `invoice_reference`, `kind` |
| `GET /api/samples`, `POST /api/manual/sample` | list and replay recorded demo cases through the manual path |
| `GET /api/inspections?view=pending\|history\|all&source=&decision=` | list |
| `GET /api/inspections/{id}` | detail |
| `GET /api/inspections/{id}/documents/{n}` | the n-th attached document (served only if its SHA-256 still matches) |
| `POST /api/inspections/{id}/decision` | `{decision: approve\|reject, reviewer, note}`; a pending item can be decided once |
| `GET /api/stats`, `GET /api/health` | counters and amounts (millimes) by decision and review status, liveness |

## Known limits

- No login: reviewer names are self-declared. Add SSO or a reverse proxy with authentication before real use.
- SQLite on one node; no backups, retention policy or encryption at rest.
- No shadow mode yet: every inspection is shown and, if flagged, queued. A "score and log only" mode is future work.
- Detection quality is not evaluated here; the evidence (unseen cases, false positives and negatives) belongs to the
  engine branches.


## Look and feel (v2)

- Light theme by default, palette taken from the Tunance logo (deep green, gold accent). A neutral charcoal dark theme is available from the toggle in the top bar.
- The overview opens with two finance charts: value inspected per day (stacked columns by engine decision) and a decision-mix donut. Both are hand-built SVG, no chart library.
- `GET /api/trends?days=14` (1-90) returns the zero-filled per-day series used by the chart.
- With `DASHBOARD_SEED=1` the demo records are spread over the last two weeks so the charts have something to show.


## Demo mode

If the charts look sparse or show "No verdict", run `python -m dashboard.demo_reset` (after `pip install -r dashboard/requirements.txt`) and restart.
 (for the video)

```powershell
git checkout ilef; git pull
pip install -r dashboard/requirements.txt
$env:DASHBOARD_DEMO = "1"
python -m uvicorn dashboard.api:app --port 8000
```

`DASHBOARD_DEMO=1` seeds two weeks of synthetic history, adds a **Live scenarios** page (one click runs a synthetic request through the real engine as if an agent had sent it) and a **Reset demo data** button, so a take can be repeated. `POST /api/demo/run` and `POST /api/demo/reset` return 404 unless demo mode is on.

The dashboard calls the engine from `kabil` (six live workers). The trusted identity/telemetry context is DEMO ONLY (derived from the three synthetic users); a production gateway must supply an authenticated context in `dashboard/service.py::host_context`. Without an LLM key the engine still returns decisions; only the narrative report is unavailable.

The sidebar can be collapsed to an icon rail (handy when recording) and shows live engine status.


## What is ours and what is external

Our own: everything in `dashboard/` (API, SQLite store, review workflow, front end, tests, Dockerfile) and the three small synthetic demo cases in `dashboard/demo_cases/`.
The engine (`tunance/`, `data/`, `scripts/`) comes from the `kabil` branch.

External, all open source: FastAPI, Uvicorn, python-multipart, pydantic (MIT/BSD), plus the engine's dependencies (scikit-learn, PyMuPDF, mcp, LangGraph and others, see `dashboard/requirements.txt`), and Lucide icons (ISC licence) embedded in `static/icons.js`.
The front end loads no CDN, no web font and no analytics; it works offline. No external model or dataset is used by the dashboard itself; the engine's optional LLM report is described in the root README.
All data is synthetic.
