# WinterWay — Project Handoff

The onboarding document for a developer continuing WinterWay. Written
18 December 2026 from the repository itself; where something is planned
rather than built, it says so. Status in detail:
[project status and PRD gap audit](evidence/project-status-and-prd-gap-audit.md).
Remaining work: [MVP readiness and execution plan](evidence/mvp-readiness-and-execution-plan.md).

## A. Product

**Purpose.** WinterWay plans a round trip on the Shimla–Narkanda road (NH-5,
Himachal Pradesh). The PRD's vision: model winter exposure on each stretch at
the time you pass it going out and coming back, show where the return is
worse, find the smallest tested cut to your stay that removes a HIGH warning,
check whether leaving 15 minutes late brings it back, and show official road
access separately from all of that.

**Users.** Tourists and residents driving from Shimla towards Narkanda and
back in winter.

**Journey (intended).** Pick a date and departure time and a stay → see
outbound and return timing per stretch, the official access state, and the
exposure comparison → adjust the stay.

**Boundaries.** Not navigation, not a live road-condition detector, not a
safety certification, not a guarantee of access. It never claims ice, snow on
the road, wetness or traction.

**Explicit limitation today (decision D1).** No scientifically defensible
exposure thresholds exist, so **every exposure classification is `UNKNOWN`**.
The product can show journey timing and official access; it cannot say
whether a stretch is exposed. See section G.

## B. Technology stack

| Technology | Purpose | Where | Status |
|---|---|---|---|
| Python 3.13+ | Domain engine, data scripts, tests | `backend/`, `scripts/`, `tests/` | Built (tested on 3.13 and 3.14, Windows) |
| JSON Schema `ww.v1` | The single API contract | `contracts/ww.v1.schema.json` | Built |
| jsonschema | Python validation of the contract | runtime dependency | Built |
| TypeScript | Generated client types | `frontend/src/contract/ww.v1.ts` | Built (types only) |
| Node 24+ | Type generation and frontend tests | `frontend/package.json` | Built (tested with Node 26.1) |
| React, Vite | Web UI | `frontend/` | Built, local only |
| MapLibre GL JS | Map | `frontend/src/RoadMap.tsx` | Draws the served road over OpenFreeMap; works without it |
| FastAPI | Local HTTP API | `scripts/local_api.py` over `backend/api/handler.py` | Built (`dev` extra; not shipped) |
| AWS Lambda, API Gateway HTTP API, S3, DynamoDB, EventBridge Scheduler, CloudWatch, SAM | Deployment and scheduled ingestion | `infra/README.md` (one line) | **Not started**; not authorised. Region decided: `ap-southeast-2` |
| AWS Amplify | Hosting the UI | — | **Not started** |
| OpenStreetMap | Route geometry | `data/route/`, `scripts/build_route.py` | Built |
| Copernicus DEM GLO-30 | Terrain horizons | `data/terrain/`, `scripts/build_terrain.py` | Built (raw tiles local only) |
| Open-Meteo | Weather (`gfs_global` live, `era5` replay) | `backend/io/open_meteo.py`, `config/weather.json` | Built |
| numpy, pandas, pvlib, pyproj, rasterio | Offline GIS and research only (`gis` extra) | `scripts/` | Built; never shipped in the backend |

## C. Repository

```
WinterWay/
├── README.md                  overview and quick start
├── CLAUDE.md                  AI-agent working rules (status section out of date; owner-controlled)
├── pyproject.toml             backend package, extras dev and gis, pytest settings
├── .gitignore, .gitattributes data/** is byte-exact (no line-ending conversion)
├── backend/                   the Python engine (ships as the package)
│   ├── domain/                pure logic: timing, trip, comparisons, access, c1, assess, solar, shade, weather, freshness, outlook, models
│   ├── io/                    loading and checking stored route, terrain, weather, replay and official records
│   ├── api/                   boundary (request validation), context (building contexts), contract, handler (HTTP operations), gates (release gate)
│   └── jobs/                  empty placeholder for scheduled ingestion
├── config/                    corridor, weather source, rules file, approved list, release gates (packaged)
├── contracts/                 ww.v1.schema.json and the TypeScript generator
├── data/
│   ├── route/                 versioned road (pinned by current.json)
│   ├── terrain/               stored horizons around the road
│   ├── replay/                January 2026 ERA5 candidate (excluded from M3)
│   ├── evidence/              published official notices (currently an empty set)
│   ├── live/                  the stored live forecast used by the genuine trip
│   ├── research/              ten-winter research dataset (processed, manifests)
│   └── raw/                   local downloads, git-ignored
├── frontend/                  the website, generated contract types, tests
├── scripts/                   offline data preparation, checks, live check and trip, research
├── tests/                     pytest suite and fixtures (never shipped)
├── .github/workflows/         CI: all tests on every push to main and every pull request
├── infra/                     placeholder for the SAM template
└── docs/                      decisions, handoff, API reference, contributing, research, evidence
```

Important files:

| File | Why it matters |
|---|---|
| `backend/domain/assess.py` | Builds the whole `AssessResponse`; holds the not-assessed behaviour |
| `backend/domain/trip.py` | One evaluator for legs and trips; verdict precedence |
| `backend/domain/c1.py` | Rules file loader and evaluator; release states |
| `backend/domain/access.py` | Official access per traversal |
| `backend/api/context.py` | The only way to build a context from stored data; `load_public` enforces approval and the gate |
| `backend/api/boundary.py` | Validates requests, refuses past or out-of-coverage departures |
| `backend/api/gates.py` | The public release gate (closed) |
| `config/c1_ruleset.json` | The approved rule-free release, SHA-256 `1fc94066…155869` |
| `config/approved_rulesets.json` | Approved hashes and the release record |
| `config/release_gates.json` | Gate flags; opening it is an owner decision |
| `contracts/ww.v1.schema.json` | The API contract; regenerate types after editing |
| `docs/decisions.md` | Every decision and exception (D1, E1, E2, E3) |

## D. Architecture

```mermaid
flowchart LR
  subgraph Offline["Offline preparation (scripts/, gis extra)"]
    OSM[OpenStreetMap] --> BR[build_route] --> R[(data/route)]
    DEM[GLO-30 tiles<br/>data/raw] --> BT[build_terrain] --> T[(data/terrain)]
    OMa[Open-Meteo archive] --> IR[import_replay] --> RP[(data/replay)]
    OMf[Open-Meteo forecast] --> LC[live_check / probe_weather] --> L[(data/live)]
    REC[official notices JSON] --> PR[publish_records] --> E[(data/evidence)]
  end
  subgraph Engine["backend (built)"]
    CTX[api/context.py<br/>load_context / load_public] --> A[domain/assess.py]
    B[api/boundary.py<br/>assess_public] --> A
    A --> TR[domain/trip.py] --> TI[timing] & C1[c1 rules] & AC[access]
    C1 --> W[weather lookups] & SH[solar + shade]
    G[api/gates.py] -.-> CTX & B
  end
  R & T & RP & L & E --> CTX
  subgraph Local["Runs locally (built)"]
    API[api/handler.py<br/>served by local_api] --> B & CTX
    UI[React + Vite + MapLibre] --> API
  end
  subgraph Planned["Planned (not built)"]
    SCH[EventBridge Scheduler] --> JOB[ingestion Lambda] --> S3[(S3 snapshots)]
  end
```

- **Evaluator.** One code path for LIVE and HISTORICAL_REPLAY; mode only
  changes which stored data is loaded and how freshness is judged.
- **C1 exposure** (`c1.py`) evaluates rules from the rules file at each
  segment's midpoint passage time. With no rules it returns `UNKNOWN`
  (`NO_RULES_CONFIGURED`), never LOW.
- **C2 timing** (`timing.py`, `trip.py`): fixed 28 km/h; integer millimetres
  and microsecond boundaries; the return is the reversed route after the stay.
- **C3 official access** (`access.py`): closures, restrictions and openings
  against each traversal interval, independent of exposure.
- **API.** Two operations, served over HTTP by `handler.py`:
  `context_public` (GET `/v1/context`) and `assess_public` (POST `/v1/assess`).
  See [API reference](API_REFERENCE.md).
- **AWS.** Planned only; nothing exists in `infra/`.

## E. Data lifecycle

| Data | Source | Stored as | Pinned by | Units and time | Missing data |
|---|---|---|---|---|---|
| Route | OSM via `scripts/fetch_osm.py`, `build_route.py` | `data/route/<version>/route.json`, `weather-mapping.json` | `data/route/current.json` (SHA-256) | integer mm chainage, e7 coordinates | Build refuses gaps |
| Terrain | GLO-30 via `build_terrain.py` | `data/terrain/<version>/terrain.json` | `data/terrain/current.json` | cm heights, hundredths of a degree | Invalid horizons flagged; shade withheld |
| Live weather | Open-Meteo `gfs_global`, 5 points | `data/live/<snapshot>/<fetch>/payload.json` + manifest | `data/live/current.json` | °C, mm, cm; preceding-hour sums; UTC | A gap stays a gap; affected segments `UNKNOWN` |
| Replay | Open-Meteo `era5`, 22–24 Jan 2026 | `data/replay/<id>/` | `data/replay/current.json` | as above | Status `CANDIDATE`, not served |
| Official notices | none connected | `data/evidence/<version>/records.json` | `data/evidence/current.json` | UTC intervals | Unreadable set → `ROUTE_UNAVAILABLE`; empty set → access `UNKNOWN` |
| Research | nine free sources, ten winters | `data/research/` (raw in `data/raw/research/`) | `raw-manifest.json`, `processed-manifest.json` | see [research data dictionary](research/data-dictionary.md) | Never filled |

Time: UTC internally, IST (UTC+5:30) for users; hourly values are looked up
per PRD §6.2 (interpolated temperatures, hour-ending sums).

## F. Core modules

- **Ruleset loader** (`c1.load_rules`): requires `release` = `DRAFT`,
  `EXPOSURE_NOT_ASSESSED` or `RULES`; a publishable file must record approval
  and its exact SHA-256 must be in `config/approved_rulesets.json`. A
  not-assessed release may hold no rule.
- **E2 behaviour** (`assess.py`): when the rules hold no rule, delay cases,
  JRM, overrun and the stay search are not run; their fields are null (never
  zero) and listed in `withheld_fields`; `exposure_notice` is mandatory; the
  critical segment can only be an official issue; a guard stops any pass.
- **Release gate** (`gates.py`, `config/release_gates.json`): checked in
  `load_public` and `assess_public`; opens only when both flags are exactly
  `true`. Closed.
- **Contract validation** (`api/contract.py`): every response is validated
  against `ww.v1` in tests; the schema's conditional rules reject any
  not-assessed response that implies exposure.
- **LIVE vs replay.** LIVE reads `data/live`, ages notices against the server
  clock and refuses past departures; replay reads `data/replay` at its fixed
  reference time. Public replay requires an `ACCEPTED` replay (none exists).

## G. Decisions that constrain everything

Full text in [`docs/decisions.md`](decisions.md).

- **D1:** all exposure classifications stay `UNKNOWN`; no thresholds.
- **E1:** calibration on winters other than January 2026 allowed; no rule
  resulted.
- **E2:** the `EXPOSURE_NOT_ASSESSED` release; public only after M4 shows the
  disclosure prominently and is tested.
- **E3:** M3 closed with a scope exception; R05, R06, R09, R16, R14 and
  real-data tier distances deferred.
- **Route:** starts in Shimla city; Shimla–Dhalli is `CITY_APPROACH`.
- **AWS region:** `ap-southeast-2` (Sydney).
- **Weather models:** `gfs_global` live, `era5` replay; one model each.
- **Freshness:** live forecast fresh up to 7 h after fetch and 18 h after the
  model run started.

## H. Local development

Prerequisites: Python 3.13 or newer, Node 24 or newer, Git. Windows
PowerShell shown; on Linux and macOS use `source .venv/bin/activate`.

```powershell
git clone https://github.com/WinterHacksAWS/WinterWay.git
cd WinterWay
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"          # engine and tests
python -m pip install -e ".[dev,gis]"      # optional: data scripts and all tests
python -m pytest
cd frontend
npm ci
npm test
```

No environment variables or secrets are needed.

| Command | Does | Network |
|---|---|---|
| `python -m pytest` | Full test suite | No |
| `python -m scripts.local_api` | Serves the API on this computer for frontend work | No |
| `python -m scripts.check_package` | Builds the wheel, installs it in a clean venv, smoke-tests it | pip install of `jsonschema` |
| `python -m scripts.rule_review` | Rule review evidence for the packaged rules | No |
| `python -m scripts.live_trip --ids-only <departure UTC> <evaluated UTC>` | Recomputes the recorded genuine trip's IDs offline | No |
| `python -m scripts.research.build` / `audit` | Rebuild and audit the research dataset (needs `data/raw/research`) | No |
| `python -m tests.update_golden` | Rewrite golden responses after an intended change; review the diff | No |
| `npm run dev` / `npm run build` (in `frontend/`) | Serves the website on port 5173 / builds it into `frontend/dist/` | No |
| `npm run generate` (in `frontend/`) | Regenerate TypeScript types after a schema edit | No |
| `npm run test:e2e` (in `frontend/`) | Browser tests of the built site against the real API. Set `PYTHON` if `python` is not the project's. Uses Edge on Windows; elsewhere first run `npx playwright install chromium` | No |
| `npm run screenshots` (in `frontend/`) | Retakes the pictures in `docs/evidence/screenshots/` | Map background only |
| `python -m scripts.measure_api` | Times the API on this computer | No |
| `python -m scripts.refresh_forecast` | Stores a new live forecast (3 requests) and switches the app to it | **Yes, needs owner approval** |
| `python -m scripts.live_check` | Fetches a live forecast (3 requests) | **Yes, needs owner approval** |

## I. Testing

- **Frameworks:** pytest with hypothesis (Python); `node:test` with ajv
  (TypeScript).
- **Latest results:** [M6 test report](evidence/m6-test-report.md).
- **Earlier results, before M4 (Windows):** Python 3.14 with the `gis`
  extra: 1,878 passed, 0 skipped. Python 3.13 without it: 1,826 passed, 19
  skipped (terrain, route builder, solar reference and research tests that
  need the `gis` libraries). Frontend: 9 of 9.
- **Golden files:** `tests/fixtures/two_segment.response.json` (rules mode)
  and `two_segment.not_assessed.response.json` (E2 mode) are read by both the
  Python and TypeScript tests.
- **Known gaps:** terrain rebuild tests need the raw
  GLO-30 tiles in `data/raw/` (local only); no coverage measurement;
  browser tests run in Edge and Chromium only.

## J. AWS

**Nothing is deployed and nothing may be created without owner approval.**
Planned (PRD §10): API Gateway HTTP API → Lambda running the packaged
`backend`; EventBridge Scheduler → ingestion Lambda writing snapshots to S3
and metadata to DynamoDB; CloudWatch logs; Amplify hosting; SAM template in
`infra/`; region `ap-southeast-2`.

### Current Git and GitHub Status

WinterWay's codebase and project documentation have been committed and pushed to the official GitHub repository:

**Repository:** https://github.com/WinterHacksAWS/WinterWay

- **Default branch:** `main`
- **Integration commit:** `0d9385a` — merge of the cleaned local development history with the original GitHub repository history.
- **Cleaned local commits:** 22
- **Original GitHub commit:** `6bc0531`, preserved in the merged history.
- **Total reachable commits then:** 24
- **M4 to M6 work:** 14 commits, `de69676` to `843f3c8`, pushed on 18 December 2026.
- **Feature branch:** `feat/m0-m1-foundation` (deleted from the remote after integration).
- **Working tree:** Clean at the time of final verification.

The five logical implementation and documentation commits were created separately. All 17 Claude co-author trailers were removed through a verified local history rewrite before integration.

The original GitHub history was preserved using a merge commit with both histories as parents. No force-push was used.

The backup branch, original Git references, rewrite bundle and commit hash map remain local recovery artifacts. They must not be pushed.

Future development should start from the `main` branch. The frozen Master PRD 3.0 remains the authoritative product specification.

## L. First day

1. Clone <https://github.com/WinterHacksAWS/WinterWay> and read this file and
   [`README.md`](../README.md).
2. Skim [`docs/decisions.md`](decisions.md), especially D1, E2 and E3.
3. Create the virtual environment and install `.[dev]` (section H).
4. Run `python -m pytest`, then `python -m scripts.local_api` to serve the API.
5. In `frontend/`, run `npm ci`, `npm test`, then `npm run dev` with the API running.
6. Read [`docs/API_REFERENCE.md`](API_REFERENCE.md) and the golden
   not-assessed response.
7. Understand the constraints: exposure stays `UNKNOWN`, the gate stays closed,
   no AWS without approval, the PRD is frozen.
8. Start the next task below.

## M. Where M4 to M6 stand

Everything that needs neither AWS, an outside source nor an owner decision is
built. [The submission pack](SUBMISSION.md) lists what is left and who it waits for.

1. **Done.** An HTTP layer: FastAPI locally exposing `GET /v1/context` and
   `POST /v1/assess` by calling `context_public` and `assess_public`, mapping
   unexpected errors to a contract error response.
2. **Done.** A React + Vite + MapLibre UI: the real route, date and departure, stay,
   outbound and return timing, official access, and the
   **exposure-not-assessed disclosure displayed prominently with every result**
   (use `frontend/src/disclosure.ts`).
3. Component tests prove the disclosure is shown (`frontend/test/app.test.tsx`).
   Browser tests do too (`frontend/e2e/`).
4. **Done (M5).** Model values per stretch, full official notices, a printed plan,
   patterns as well as colours, and accessibility checks.
5. **Waiting for the owner:** the release gate, AWS, and a licence.

Details, acceptance criteria and order:
[MVP readiness and execution plan](evidence/mvp-readiness-and-execution-plan.md).
