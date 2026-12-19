# WinterWay: CTO reassessment

**Date:** 19 December 2026, about 13:30 IST · **Audited revision:** `main` @ `81a8090` · **Baseline:** `0d9385a`
**Specification:** WinterWay Master PRD 3.0 (SHA-256 `95dd9771…94f90`, unchanged; kept outside the repository)

No code, test, infrastructure or existing document was changed. This file is the only addition. Nothing was deployed or committed.

**Claim labels:** **VERIFIED** = I ran it or read the code. **UNVERIFIED** = claimed by a document, or not checkable here. **NOT FOUND** = searched for and absent. **ASSUMPTION** = my inference.

---

## 1. Executive summary

WinterWay is a tested Python trip engine, a typed API and a React/MapLibre website that work **on a developer's computer**. Since the handoff the team added the HTTP API, the website, AWS ingestion and Lambda code, a SAM template, CI and a separate "fog camera" app. **Nothing is deployed, the public release gate is closed, and winter exposure is not assessed.**

| Question | Answer |
|---|---|
| Did the engine, contract, safety configuration or data research change? | **No.** VERIFIED: empty diff for `backend/domain/`, `backend/api/{context,boundary,gates}.py`, `contracts/`, `config/`, `data/{route,terrain,evidence,replay,research}` |
| Was anything deleted or renamed? | **No.** VERIFIED (`git diff --diff-filter=DR 0d9385a main` is empty) |
| Do the tests pass? | **Yes** (section 5.4) |
| Is there a working product a stranger can open? | **No** |
| Is it PRD-compliant? | **No.** M3 stays closed under exception E3; M2, M4, M6 are partial |

**The three things that matter today**

1. **Time.** PRD §16.3 puts the feature freeze at **18:00 IST today** and the internal submission target at **20:30 IST on 20 December**.
2. **AWS.** Code exists; no stack does. It needs your account, budget and approval.
3. **The stored forecast.** It is stale now (all 80 traversals `STALE`), and the app refuses every departure after **20 December, 20:30 IST**.

---

## 2. Project overview

### 2.1 Vision, users, journey

A traveller can change when they leave and how long they stay. WinterWay shows what that does to the same Shimla–Narkanda stretches going out and coming back, and states official road access separately (PRD §1–§3). Users: a tourist in Shimla, a resident making an out-and-back trip, and a judge.

| PRD journey step (§2.1) | Today |
|---|---|
| Open LIVE with source, model, coverage, refresh, health, access | Built locally; health is always `UNAVAILABLE` |
| Choose endpoints, date, departure, stay | Built |
| Assess: two aligned strips, map, one selected stretch | Built (times and access only; no exposure tiers) |
| Compare a shorter stay, 15-minute overrun | **Absent** (E2/E3) |
| Delays, matrix, outlook | **Absent** |
| Historical replay and reset | **Absent** from the public product |

### 2.2 Requirements

- **Functional:** R01–R16 (section 6).
- **Non-functional:** UTC inside, Asia/Kolkata outside; missing data is `UNKNOWN`; access independent of exposure; one evaluator; reproducible IDs; no frontend decision logic; scoped IAM; bounded requests; never claim ice, pavement, traction or safety.

### 2.3 Technology

| Layer | Used | Where |
|---|---|---|
| Engine and API | Python ≥ 3.13, `jsonschema==4.26.0` only at runtime | `backend/` |
| Local server | FastAPI, uvicorn (dev extra only) | `scripts/local_api.py` |
| Contract | JSON Schema `ww.v1`, generated TypeScript | `contracts/`, `frontend/src/contract/ww.v1.ts` |
| Website | React 19, Vite 8, TypeScript 7, MapLibre GL 6 | `frontend/` |
| Cloud (code only) | SAM, Lambda, HTTP API, S3, DynamoDB, EventBridge Scheduler, CloudWatch; `ap-southeast-2` | `infra/template.yaml` |
| Data | OpenStreetMap, Copernicus GLO-30, Open-Meteo (`gfs_global` live, `era5` replay), OpenFreeMap background | `data/`, `config/weather.json` |
| Tests | pytest, hypothesis, moto, Vitest, `node:test`, Playwright, axe | `tests/`, `frontend/test/`, `frontend/e2e/` |
| Separate app | ONNX Runtime Web with YOLOX models | `fog-camera/` |

---

## 3. Work completed before the handoff (through `0d9385a`)

| Area | What exists | Evidence | Level |
|---|---|---|---|
| Route (M2) | Shimla city → Dhalli → NH-5 → Narkanda, 60,639.623 m, 40 stretches; the city approach is labelled separately | `data/route/`, `backend/io/route_asset.py`, `docs/evidence/m2-summary.md` | Tested, validated against the stored source |
| Terrain | GLO-30 elevation, horizons, solar and shade | `data/terrain/`, `backend/domain/{solar,shade}.py` | Tested; weak-terrain (D4) and tunnel (D5) rules undecided |
| Weather | Five points, one model per snapshot, strict normalisation; 7 h / 18 h freshness | `backend/io/{open_meteo,snapshot}.py`, `backend/domain/freshness.py` | Tested; five points fall in only 3 model cells |
| Engine (M1, M3) | Timing, round trip, official access, traces, coverage | `backend/domain/{timing,trip,assess,access}.py` | Tested; T08 hand-checked on a real trip |
| Research (E1) | Ten winters of free data; NH-5 closure search | `data/research/`, `docs/research/` | Research only |
| Security | Request boundary, approved-ruleset hashes, release gate | `backend/api/{boundary,gates}.py`, `config/` | Tested |

**Decisions that still bind**

- **D1:** every exposure grade is `UNKNOWN`. The evidence could not calibrate or validate any threshold.
- **E2:** release mode `EXPOSURE_NOT_ASSESSED`. Exposure fields are withheld as `null` or `[]`, never zero; the disclosure is mandatory.
- **E3:** M3 closed with R05, R06, R09, R14, R16 and real tier distances deferred. **Not PRD-compliant.**
- **Ruleset:** `config/c1_ruleset.json`, rule-free, SHA-256 `1fc9406677325baed0b5258da91138c2e81bd557b0a4dbe473cd79d4a3155869` (VERIFIED unchanged).
- **One genuine LIVE trip:** departure 18 Dec 10:00 UTC, `INSUFFICIENT_DATA`, access `UNKNOWN` (`docs/evidence/m3-genuine-live-trip.json`).
- **Gate:** `config/release_gates.json` has both flags `false` (VERIFIED).

The handoff had **no** HTTP server, website, AWS code or CI.

**Distinctions**

| Level | Applies to |
|---|---|
| Implemented and tested | Engine, contract, gate, data loaders |
| Validated against real data | Route, terrain, weather ingestion checks, one live trip |
| Validated scientifically | **Nothing about exposure** |
| PRD-compliant | R01, R08, R11 on their own terms |
| Release-ready | **Nothing** |

---

## 4. Work completed after the handoff

44 commits (40 ordinary, 4 merges). `main` has 68 commits. All three remote feature branches are fully merged.

### 4.1 Contributors and timeline

| When (IST) | Who | What | Commits |
|---|---|---|---|
| 18 Dec 17:13 | AnshDarji account, co-authored by a Copilot agent | Status passages reworded | `5d4cf7e` |
| 18 Dec 21:15–23:06 | codeforhim (Saharsh Srivastava) | HTTP API, website, forecast refresh, browser tests, screenshots, measurements, CI, submission draft | `de69676`…`8a36cdc` (15) |
| 19 Dec 01:46–02:36 | Swastik Gupta | Audit, ingestion, S3/DynamoDB store, both Lambda entry points; PR #1 | `f71f831`…`1c3e6c6`, merge `09d4316` |
| 19 Dec 03:47–04:08 | Swastik Gupta | Lambda packaging, SAM template, infra tests, CI fix | `68bc8c4`…`7377418` (6) |
| 19 Dec 05:38–06:04 | codeforhim | Fog camera; PR #2 | `ddb8f31`…`3ad16c5`, `0804a78`, `eddef5c` |
| 19 Dec 06:50–06:59 | codeforhim | Next steps, checklist, doc refresh; PR #3 | `aab2000`, `81a8090` |

Lines since baseline: frontend +3,716, fog camera +3,331, docs +2,330, tests +2,312, backend +1,309, infra +560, scripts +419, CI +65.

**Process (VERIFIED from the public GitHub API):** each PR was merged by its own author. PR #1 had one automated Copilot review comment; PRs #2 and #3 had no review. `main` is not protected. CI failed once on `main` (`160799e`) and was fixed by `7377418`.

### 4.2 Significant additions

| Addition | What and why | How it works and integrates | Tested | Complete? |
|---|---|---|---|---|
| **HTTP handler** `backend/api/handler.py` | One framework-free answer path for local and Lambda | `handle()` routes `GET /v1/context`, `POST /v1/assess`; 16 KB body cap; safe errors; `PUBLIC` service always applies the gate | `tests/test_http_api.py` | Yes, for 2 of 4 PRD operations |
| **Local server** `scripts/local_api.py` | Build the website while the gate is closed | `create_app()`; the default "preview" **skips the gate**, binds 127.0.0.1, checks client and Host; `--public` applies it | Same file, incl. `test_the_preview_answers_only_to_this_computer` | Yes. Not shipped |
| **Website** `frontend/src/` | R07, R13 | `useTrip()` cancels older requests and reloads once on `CONTEXT_CHANGED`; `Result` throws if the notice is missing and `Guard` shows nothing; `RoadMap`, `Notices`, `Why` | 22 component, 9 contract, 32 browser tests | Local only; no replay, delay or stay controls; cannot render an assessed result |
| **Forecast refresh** `scripts/refresh_forecast.py` | Manual new snapshot without touching M3 evidence | `fetch_once()` then proves the context loads; added `data/live/…T11Z-d56f89d1d4df` | NOT FOUND: no dedicated test | Manual tool |
| **Ingestion** `backend/jobs/ingest.py`, `backend/io/store.py` | R03, R15, PRD §10.1 | Slot ID → skip if done → 5-point fetch with bounded retries → validate → write payload then manifest → read back → conditional pointer → status | `tests/test_ingest.py` | Code yes; never run on AWS |
| **AWS store** `backend/io/aws_store.py` | Real S3 and DynamoDB | `S3DynamoStore`: `If-None-Match`, conditional `PutItem`, AWS errors reduced to fixed codes | `tests/test_aws_store.py` (moto) | UNVERIFIED on AWS |
| **Ingestion Lambda** `backend/jobs/handler.py` | Scheduler target | `lambda_handler` → `run()`; returns `FAILED` instead of raising | `tests/test_ingest_handler.py` | As above |
| **API Lambda** `backend/api/lambda_entry.py` | Cloud API with the same engine | Copies static data to `/tmp`, reads the pointer on **every** request, verifies checksums, withdraws LIVE if anything is wrong; exact-origin CORS | `tests/test_api_lambda.py` | As above |
| **Packaging** `scripts/build_lambda.py` | Reproducible bundle without `data/live` | `stage()` builds a wheel; `check_bundle()` enforces contents | `tests/test_build_lambda.py`, `test_lambda_artifact.py` | Staging VERIFIED (53 files); `sam build` UNVERIFIED |
| **SAM template** `infra/template.yaml` | R12 | Private S3, DynamoDB `WinterWayMeta`, 2 functions, HTTP API (10 req/s), schedule **disabled**, 3 log groups, 2 metric filters, 3 least-privilege roles | `tests/test_infra_template.py` | Not deployed |
| **CI** `.github/workflows/ci.yml` | Linux and Windows proof | Python 3.13/3.14 matrix plus website job | VERIFIED green at `81a8090` | No fog camera, no SAM validate |
| **Fog camera** `fog-camera/` | Owner request recorded in `docs/decisions.md` | Dark-channel fog removal plus pretrained YOLOX in the browser; no shared code or data with the planner | 14 unit (VERIFIED), 18 browser (UNVERIFIED) | Experimental; **outside the PRD** |
| **Documents** | Handover | `NEXT_STEPS`, `CHECKS_AND_AUDITS`, `SUBMISSION`, two AWS handoffs, two audits, screenshots | n/a | Mostly accurate (section 7) |

**Dependencies:** runtime unchanged. Dev extra gained FastAPI, uvicorn, httpx2, boto3, moto, pyyaml; pytest 9.0.2 → 9.0.3. New npm trees in `frontend/` and `fog-camera/`.

### 4.3 Against the handoff and the PRD

| Type | Item |
|---|---|
| Recorded refinements | OpenFreeMap background; one extra live fetch; two M4 API readings **still to be confirmed** (preview bypasses the gate; 404/405/500 carry no `code`) |
| Scope addition | Fog camera. PRD §2.3 excludes extras such as ML training; this is inference only, but it is new product scope, built the day of the freeze. CLAUDE.md §2 forbids competing features without direction |
| Regressions | **None found** in the engine or tests |
| Deviations not recorded | Vertical rather than horizontal strips (PRD §5.3); no "map unavailable" text when tiles fail (§11.3); `AWS::Scheduler::Schedule` instead of SAM `ScheduleV2` (§10); a small access merge in React (§3) |
| Duplicated or disconnected | `live_health()` is written but **never called**; two overlapping AWS handoffs; two audits kept as dated records |

> **Please confirm:** `docs/decisions.md` records approvals on 18–19 December (map provider, a live fetch, the fog camera, "not now" on linking and CI for it). I can't verify who gave them.

---

## 5. Current architecture and implementation

### 5.1 Components

```mermaid
flowchart LR
  subgraph local["Works today (one computer)"]
    D[("data/ and config/")] --> C["context.load_context"]
    C --> H["handler.handle"]
    H --> E["domain engine"]
    L["local_api (FastAPI, preview skips gate)"] --> H
    W["React website"] -->|"/v1 proxy"| L
    W -.->|tiles| OFM["OpenFreeMap"]
  end
  subgraph aws["Written, never deployed"]
    S["Scheduler 3 h, DISABLED"] -.-> I["ForecastIngestionFn"]
    I -.-> B[("S3 snapshots")]
    I -.-> T[("DynamoDB pointer and status")]
    G["HTTP API"] -.-> A["CoreApiFn: lambda_entry"]
    A -.-> B
    A -.-> T
    A -.-> H
  end
  OM["Open-Meteo"] -.-> I
  OM -->|"manual refresh script"| D
  F["fog-camera (separate page, no connection)"]
```

### 5.2 Data flow

1. **Prepare (offline):** `scripts/build_route.py`, `build_terrain.py`, `publish_records.py` write versioned, checksummed assets.
2. **Weather:** today `scripts/refresh_forecast.py` writes `data/live/` and `current.json`. In AWS, `ingest()` writes S3 objects and a DynamoDB pointer.
3. **Context:** `load_context()` verifies everything and derives `context_id` from content hashes.
4. **Request:** `handle()` → `boundary` validation and gate → `assess()`: midpoint passage per stretch at 28 km/h, official access over the whole traversal, traces.
5. **Response:** `ww.v1` with `exposure_assessment`, `exposure_notice`, `withheld_fields`.
6. **Display:** the website renders the backend's values; nothing is stored about users.

| API | State |
|---|---|
| `GET /v1/context`, `POST /v1/assess` | Built |
| `POST /v1/outlook`, `POST /v1/matrix` | NOT FOUND as routes (request types only) |

**Observed now (VERIFIED, preview path, 19 Dec 13:25 IST):** `INSUFFICIENT_DATA`; 80 × `UNKNOWN` tier; access `UNKNOWN`; 80 × `STALE`; health `UNAVAILABLE`; trace weather inputs empty because the forecast is stale. Public path: `503 RULES_NOT_PUBLISHABLE`.

### 5.3 Infrastructure, security, errors, observability

- **IAM:** ingestion may `Put/GetObject` on `live/*` and two items; API is read-only; no wildcard actions on data; bucket private and HTTPS-only; bucket and table retained on delete. Read from the template; not proven on AWS.
- **Secrets:** my pattern search found none in the tree or new history; one match is a deliberate fake in `tests/test_aws_store.py`. Not an exhaustive scan.
- **Errors:** fixed codes, correlation IDs, no exception text to clients.
- **Observability:** structured logs and an `IngestionFailures` metric. **NOT FOUND: any CloudWatch alarm**, so a failure notifies nobody.

### 5.4 Tests and builds I ran (clean clone, Windows 11)

| Check | Command | Result |
|---|---|---|
| Python | `pytest -q -rs -p no:cacheprovider` (3.13.11, `.[dev,gis]`) | **2,094 passed, 14 skipped** (13 need `sam build` output; 1 needs raw terrain tiles) |
| Package | `python -m scripts.check_package` | OK: 33 modules, 43 files |
| Website | `npm ci && npm test` | 9 contract + 22 component passed |
| Build | `npm run build` | OK; warning: map chunk 1,099 kB (303 kB gzipped) |
| Browser | `npx playwright test` (Edge) | 32 passed, 2 skipped (screenshot script) |
| Fog camera | `npm ci && npm test` | 14 passed |
| Dependency audit | `npm audit` in both apps | 0 vulnerabilities |
| Lambda bundle | `python -m scripts.build_lambda` | 53 files, `jsonschema` only; staged handler with empty store answers 503 |
| GitHub CI | run `50425576431` on `81a8090` | All 5 jobs passed |
| Gate rehearsal (throwaway clone) | gate flags `true`, two packaging test files excluded | **9 failed, 2,053 passed, 1 skipped**: all nine assert a closed gate. Public LIVE then answers 200 with the notice; replay stays `503 REPLAY_UNAVAILABLE` |

**Not run:** `sam validate`/`sam build` (SAM CLI absent), the Docker Linux import check, anything on AWS, `pip-audit`, fog-camera browser tests and model download, Firefox, Safari, real phones, user testing.

### 5.5 Local runtime

```powershell
python -m pip install -e ".[dev,gis]"
python -m scripts.local_api
```

```powershell
cd frontend; npm ci; npm run dev
```

---

## 6. PRD traceability

Statuses: VERIFIED, PARTIAL, BLOCKED, DEFERRED, MISSING, EXCLUDED (under an approved exception, which is **not** compliance).

| Req | Implementation | Files | Evidence | Status | Gap | Next action |
|---|---|---|---|---|---|---|
| R01 geometry | Validated route, measured distance | `route_asset.py`, `data/route/` | `test_route_*.py` (T01) | **VERIFIED** (route modified by decision) | — | — |
| R02 terrain | Elevation, shade per passage | `terrain_asset.py`, `shade.py` | `test_terrain*.py` | **PARTIAL** | D4, D5; no rule uses it | After event |
| R03 weather | Model, 5 points, validation, ingestion | `open_meteo.py`, `ingest.py` | `test_weather.py`, `test_ingest.py` | **PARTIAL** | No scheduled run | Deploy |
| R04 coverage | Dates, partial days, rollover | `boundary.py`, `context.py` | `test_context_build.py`, e2e | **PARTIAL** | Fresh scheduled data | Deploy, schedule |
| R05 outlook | Internal calculation only | `outlook.py` | `test_context_build.py` | **EXCLUDED** (E3) | Route, shape | After event |
| R06 rules | Evaluator, no rules | `c1.py`, `c1_ruleset.json` | `test_c1_rules.py` | **EXCLUDED** (D1, E3) | Outcome data | Needs observations |
| R07 map, strips | Map, two strips, linked stretch | `RoadMap.tsx`, `Result.tsx` | e2e, component tests | **PARTIAL** | Tier distances; layout vertical | Accept or record |
| R08 timing | Outbound, stay, return | `timing.py`, `trip.py` | `test_engine.py`, §14 fixture | **VERIFIED** | — | — |
| R09 delays, JRM | Engine on fixture only | `comparisons.py` | `test_prd14_fixture.py` | **EXCLUDED** (E2, E3) | Rules | After event |
| R10 access | Evidence model, precedence, notices | `access.py`, `records.py`, `Notices.tsx` | `test_official_access.py` | **PARTIAL** | No official source; set is empty | Keep "unverified" |
| R11 trace | Inline traces, "Why" panel | `assess.py`, `Why.tsx` | `test_engine.py` | **VERIFIED** | No values when stale | Fresh forecast |
| R12 AWS | Template, Lambdas, packaging | `infra/`, `jobs/`, `lambda_entry.py` | stand-in tests only | **BLOCKED** (approval); code PARTIAL | Stack, Amplify | Section 8, M2/M4 |
| R13 failures, demo | Error states, integrated locally | `boundary.py`, `App.tsx` | suite, e2e | **PARTIAL** | No hosted demo | Deploy |
| R14 replay | Candidate data, private path | `replay.py`, `data/replay/` | private tests | **EXCLUDED** (E3) | Acceptance, UI | After event |
| R15 status | `live_health()` computed, not served | `ingest.py`, `context.py` | `test_ingest.py` | **PARTIAL** | Not wired; no real run | Task 5 |
| R16 stay comparison | Engine on fixture only | `comparisons.py` | `test_prd14_fixture.py` | **EXCLUDED** (E3) | Rules | After event |
| A01 matrix (P1) | — | — | — | **MISSING** | — | Drop |
| A06 panel (P1) | — | — | — | **MISSING** | — | Drop |

**Acceptance tests:** met on their own terms: T01, T04, T08, T10, T11, T21. Partial: T02, T03, T07, T13, T15, T18, T19. Fixture only: T09, T16. Deferred: T05, T06 (real rules), T17. Not run: T12. Not applicable: T14, T20.

### Contradictions

| # | Contradiction |
|---|---|
| 1 | The PRD's core promise (what changes in winter conditions on the way back) is not delivered; the product shows timing and access. This is a product change in effect, not only deferral |
| 2 | `CLAUDE.md` §8 says M3 has not started |
| 3 | `README.md` says Python 3.12 is refused and `pyproject.toml` requires ≥ 3.13, yet `m6-test-report.md` and `m6-local-measurements.json` record results from **Python 3.12** |
| 4 | The gap audit's "Repository Status" still cites `0d9385a` and 24 commits (now `81a8090`, 68); handoff documents describe `eddef5c` |
| 5 | The website says "Automatic forecast updates are not running" for every status except `OK` |

---

## 7. Bugs, debt, risks, undocumented changes

| ID | Severity | Finding | Where | Label |
|---|---|---|---|---|
| F1 | **High** | Forecast stale now; all departures refused after 20 Dec 20:30 IST | `data/live/` | VERIFIED |
| F2 | **High** | No deployment, no hosted site, no AWS proof | — | VERIFIED |
| F3 | **High** | Gate closed, so a deployed public site would show only the closed page | `config/release_gates.json` | VERIFIED (by design) |
| F4 | Medium | Health never served; misleading sentence once ingestion runs, and it disappears after one manual run with the schedule off | `context.py`, `Result.tsx` | VERIFIED |
| F5 | Medium | No alarm on failed ingestion; handler never raises, so Lambda reports success | `template.yaml`, `jobs/handler.py` | VERIFIED |
| F6 | Medium | S3 conditional writes, DynamoDB conditions, IAM, metric filters, Linux import and runtime `boto3` version are unproven | AWS code | UNVERIFIED |
| F7 | Medium | `main` unprotected; PRs self-merged without human review | GitHub | VERIFIED |
| F8 | Medium | M6 report and timings come from an unsupported Python (CI does cover 3.13/3.14) | evidence files | VERIFIED |
| F9 | Medium | Fog camera: camera-based "see through fog" near driving is a safety and reputation risk despite its warning; not in CI; accuracy script not in the repository | `fog-camera/` | VERIFIED / accuracy UNVERIFIED |
| F10 | Low | Folder pattern accepts `..`, so a tampered pointer could write outside the live cache in `/tmp` | `lambda_entry.py` `_FOLDER` | VERIFIED pattern; exploit needs table write access |
| F11 | Low | Gateway-generated errors (such as 429) would carry no CORS header, so the site would report an unreachable server | `template.yaml` | ASSUMPTION |
| F12 | Low | Transitive packages unpinned; Actions pinned by tag; no Python lint or types | L12, L16 | VERIFIED |
| F13 | Low | No licence file | L15 | VERIFIED |
| F14 | Low | 15 s API timeout; cold start measured only locally (1.7 s) | `template.yaml` | UNVERIFIED on AWS |
| F15 | Low | Assessment answer is about 223 KB uncompressed | measurements | UNVERIFIED (not re-measured) |

**Scientific integrity:** no invented threshold, forecast, closure or test result found. Missing values stay `UNKNOWN`; no `LOW` appears; the website throws rather than show a result without the notice.

---

## 8. Remaining work and roadmap

### 8.1 Readiness by subsystem

| Subsystem | Readiness |
|---|---|
| Evaluation engine | Ready for timing and access; exposure not available |
| Backend and API | Ready locally; status not served; 2 of 4 operations |
| Frontend and UX | Good locally; not checked on real phones, Firefox, Safari, screen reader or with users |
| Weather data | Manual and stale; automation untested on AWS |
| Terrain, route | Ready, with D4/D5 open |
| Historical replay | Not ready |
| Scientific reliability | No validated exposure claim possible |
| Testing | Strong locally and in CI; no cloud tests |
| AWS and deployment | Code only |
| Security, observability | Reasonable design; no alarm, unproven IAM, open branch |
| Documentation, release | Extensive, a few stale claims; no licence, video or form |

### 8.2 By milestone

| M | Task | Why | Depends on | Priority | Deliverable | Accept when |
|---|---|---|---|---|---|---|
| M0 | Account, budget alert, deploy approval | Unblocks all AWS | You | P0 | Entry in `decisions.md` | `aws sts get-caller-identity` shows the named account |
| M2 | Local SAM and Linux import checks | Largest risk that needs no account | SAM CLI, Docker | P0 | Command output | `sam validate --lint`, `sam build`, 3 Lambda test files with no skips; Docker check prints `ok` |
| M2 | Deploy with schedule `DISABLED` | R12 | M0 | P0 | Stack outputs | Public context answers `503 RULES_NOT_PUBLISHABLE` |
| M2 | One approved real ingestion | R03, R15, T18 | Deploy | P0 | Log lines, pointer item, two objects | `PUBLISHED`; repeat gives `DUPLICATE_SLOT` |
| M4 | Serve live health and fix the sentence (**feature; before 18:00**) | R15, F4 | Engine owner | P0 | Code, IAM change, tests | `OK`, `DEGRADED`, `STALE`, `UNAVAILABLE` each tested and worded truthfully |
| M4 | Failure alarm (**before 18:00**) | F5 | Template | P1 | Alarm resource | A forced failure raises it |
| M4 | Amplify hosting and CORS | Public address | M0, deploy | P0 | URL | Opens signed out |
| M4 | Open the gate | Anyone can see a trip | Verified site, you | P0 | PR updating the flags and the nine tests | Signed-out trip with the notice first |
| M4 | Enable schedule | Scheduled proof; site keeps working | Health served | P0 | Run nobody started | Website shows that snapshot ID |
| M4 | Replay, stay comparison, delays | PRD P0 | Outcome data | **After event** | — | — |
| M5 | Matrix, outlook | P1 | Rules | Drop | — | — |
| M6 | Deployed checks, video, submission | Judging | M4 | P0 | Video, form receipt | `CHECKS_AND_AUDITS.md` §§2, 4, 6, 9 |
| M6 | Licence, branch protection, `CLAUDE.md` §8 | Completeness, safety | You | P1 | Changes | Visible on GitHub |

```mermaid
flowchart LR
  A[Owner: account and approval] --> B[SAM and Linux checks]
  B --> C[Deploy, schedule off]
  H[Serve health and alarm before 18:00] --> C
  C --> D[One real fetch]
  D --> E[Amplify and CORS]
  E --> F[Owner opens gate]
  F --> G[Enable schedule]
  G --> S[Check, record, submit]
```

### 8.3 Blockers by goal

| Goal | Blocker |
|---|---|
| Working local app | **None.** Fresh data needs a fetch you approve |
| Complete product | No exposure rules, replay, comparisons |
| Reliable scientific assessment | No road-outcome observations. Not solvable this weekend |
| Full PRD compliance | The same, plus deployment |
| Deployment | Your AWS approval |
| Public release | Deployment, hosted disclosure check, your gate decision |

---

## 9. CTO assessment

The engineering is careful and the honesty rules survived the handover: the team added a lot without weakening the engine, the gate or D1. The weak points are operational. There is a great deal of documentation and **no running cloud system**, the merge process has no human check, and the fog camera spent effort outside the core shortly before the freeze. The product as it stands is an honest round-trip timing and access planner; it should be presented as that, not as winter-risk assessment.

**Recommendation:** freeze scope now, spend today on deployment, and leave the fog camera out of the submission unless you want to defend it.

### Next 10 actions

1. **Today:** choose the AWS account, set a budget alert, approve deploying with the schedule off.
2. **Today:** run SAM validate and build, the artifact tests and the Docker Linux check.
3. **Before 18:00:** serve live health and correct the website sentence.
4. **Before 18:00:** add an ingestion failure alarm.
5. Deploy with the schedule off; confirm the closed-gate answer.
6. Approve one real ingestion and save the evidence.
7. Host on Amplify and set the allowed origin.
8. Run the website checks on a real phone, then open the gate by pull request.
9. Enable the schedule; capture one unattended run. If AWS is not working by Sunday midday, record locally with a fresh fetch and say it is not deployed.
10. Protect `main`, add a licence, update `CLAUDE.md` §8, confirm the decision entries, then record and submit before 20:30 on 20 December.

---

## Appendix: limits of this audit

- No AWS access was used. Nothing about cloud behaviour is verified.
- The older audit, AWS design document (494 lines) and research data were sampled, not reviewed line by line. New application code, the SAM template and the workflow were read; the fog camera's source, most new tests and the styles were not read line by line.
- GitHub facts come from unauthenticated public API calls; settings such as collaborators are not visible.
- Screenshots were not reviewed by eye; layout claims rest on browser tests.
- I cannot verify event rules, deadlines beyond the PRD, or who approved the recorded decisions.
