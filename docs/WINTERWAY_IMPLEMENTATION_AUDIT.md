# WinterWay — Implementation Audit

> **Record of commit `8a36cdc`.** The AWS code and the fog camera were merged afterwards, so "nothing
> exists" for AWS is no longer true. Current state: [PROJECT_HANDOFF](PROJECT_HANDOFF.md). Next work: [NEXT_STEPS](NEXT_STEPS.md).

**Audited:** 19 December 2026 (IST) · **Repository revision:** `main` @ `8a36cdc` (clean working tree) · **Auditor:** Claude Code, for a new contributor
**Acceptance baseline:** WinterWay Master PRD 3.0 (17 Dec 2026). The Final Project Documentation v1.0 (16 Dec 2026) is used as provenance only. Where the two conflict, PRD 3.0 wins (PRD §0.1).

This report was produced without changing source code, dependencies, branches, Git history or AWS. It is the only file added.

### How to read the evidence labels

| Label | Meaning |
|---|---|
| **[RAN]** | I ran it on this machine during the audit |
| **[CI]** | Passed in GitHub Actions on the audited commit. Read from the public GitHub API: run `50351341704` on `8a36cdc`, conclusion `success` |
| **[READ]** | Verified by reading the source code or stored data, without running it |
| **[DOC]** | Only the teammate's documentation claims it. Not independently verified |
| **[UNVERIFIED]** | I could not check it |

### Test execution on this machine (important caveat)

- This machine has **Python 3.11.9 only**. The project requires Python ≥ 3.13 (`pyproject.toml`). Under your restriction I installed nothing: no virtual environment, no `hypothesis`, no `gis` extra and no `npm ci`.
- **[RAN]** `python -m pytest --noconftest` on the existing Python 3.11 interpreter, excluding `tests/test_engine.py` and `tests/test_contract_and_isolation.py` (both import `hypothesis`, which is not installed): **1,779 passed, 18 skipped, 0 failed** in 65 s. All 18 skips are terrain, route-builder or pvlib tests that need the `gis` extra.
- **Not run locally:** the 37 tests in the two `hypothesis` files, the 18 `gis` tests, the frontend unit tests (`npm test`) and the Playwright browser tests. **[CI]** shows all of these passing on Linux and Windows with Python 3.13 and 3.14, and on Node 24 with Chromium, at `8a36cdc`.
- The teammate's own count is 1,909 passed and 1 skipped with the `gis` extra (`docs/evidence/m6-test-report.md`) **[DOC]**. My count is consistent with that once the excluded files are subtracted.

---

## 1. Executive Summary

**In one sentence:** WinterWay has a carefully tested Python engine, real validated road, terrain and weather data, a typed API contract and a local React and MapLibre website. **None of it runs on AWS, and the product deliberately assesses no winter exposure.** Every segment is `UNKNOWN` and every trip is `INSUFFICIENT_DATA`, by owner decision D1.

| Area | Real state |
|---|---|
| Shared engine (C2 timing, C3 official access, traces, solar and terrain shade, freshness, coverage) | **Built and well tested.** It matches PRD §8 and §9 closely. |
| C1 exposure rules (R06) | **Evaluator built. No rules exist.** The owner decided that no numeric threshold can be justified (D1). A rule-free `EXPOSURE_NOT_ASSESSED` release is approved instead (exceptions E2 and E3). |
| Real data (OSM, GLO-30, Open-Meteo GFS, ERA5) | **Pinned, checksummed and validated.** One genuine LIVE trip is recorded. The replay is still a `CANDIDATE`, not accepted. |
| HTTP API | **Two of the four operations** (`GET /v1/context`, `POST /v1/assess`) work through a framework-free `handle()`, served locally by FastAPI. Outlook and matrix are not exposed. |
| Frontend | **Built locally.** It has the planner, map, per-stretch outbound and return times, official notices, the disclosure banner, error and stale states, and printing. Browser tests pass in CI. It has **no** replay, delay, JRM or stay-comparison UI, and it refuses to render an assessed result. |
| AWS (R12, R15) | **Nothing exists**: no SAM template, no Lambda entry point, no ingestion job (`backend/jobs/` is empty), no S3, DynamoDB, Scheduler or Amplify. `infra/README.md` is one line. |
| Public release gate | **Closed** (`config/release_gates.json`). The public code path answers `503 RULES_NOT_PUBLISHABLE` to every request. The website works only through the local "preview" server. |

**Actual milestone position:** M0 and M2 are partial (both missing AWS proof). M1 is complete. M3 is closed under a scope exception and is **not PRD-compliant**. M4 is partial (local only). M5 is blocked. M6 is partial. The project is working on M4 and M6 tasks that need no AWS and no owner decision. The **critical path is AWS deployment and scheduled ingestion (R12, R15)**. That is the biggest unblocked piece of P0 work, and it barely touches the teammates' files.

**Two time-critical risks**

1. **The stored live forecast is already stale.** It was fetched on 2026-12-18 at 15:25 UTC, and the freshness limit is 7 hours. **Its coverage ends on 20 December 2026 at 20:55 IST**, about 3 hours before the event closes. After that, the local demo refuses every departure. Only a new fetch fixes this (owner approval each time), or the scheduled ingestion described in §11.
2. **`CLAUDE.md` §8 is out of date.** It says "M3 has not started", but the repository closed M3 under E3 and built most of M4. Any agent following `CLAUDE.md` literally will be misled. Updating it is an owner decision (decision 7 in `docs/decisions.md` allows the owner to change that section only).

---

## 2. Current Repository Architecture

### 2.1 Technologies actually in use (verified in manifests)

| Layer | Technology | Evidence |
|---|---|---|
| Backend language | Python ≥ 3.13 (CI: 3.13, 3.14) | `pyproject.toml`, `.github/workflows/ci.yml` |
| Runtime dependency | `jsonschema==4.26.0` **only** | `pyproject.toml` `[project].dependencies` |
| Dev dependencies | pytest 9.0.3, hypothesis, FastAPI 0.168.3, uvicorn, httpx2 | `[dev]` extra |
| Offline GIS dependencies (never in Lambda) | numpy, pandas, pvlib, pyproj, rasterio | `[gis]` extra |
| Frontend | React 19, Vite 8, TypeScript 7, MapLibre GL 6.22, Vitest, Playwright, axe | `frontend/package.json` |
| Contract | JSON Schema `contracts/ww.v1.schema.json` (1,293 lines), with generated TS types in `frontend/src/contract/ww.v1.ts` | `contracts/generate-types.mjs`, checked by `npm run check:generated` |
| Base map | OpenFreeMap public tiles (owner decision, 18 Dec) | `frontend/src/RoadMap.tsx` |
| Weather | Open-Meteo, `gfs_global` (LIVE) and `era5` (replay) | `config/weather.json`, decisions 11 and 12 |
| Cloud | **None present in code** | no `boto3`, no `template.yaml`, no `lambda_handler` (grep found none) |

No technology outside PRD §3 was introduced. No parallel engine exists. Strands, Bedrock, MQTT and similar items from the old dossier are absent, which is correct under PRD §2.3.

### 2.2 Module layout and data flow

```
data/ (pinned, checksummed)            config/ (rules, weather, gates)
  route/ terrain/ live/ replay/ evidence/         │
          │                                       │
          ▼                                       ▼
backend/io/*  ──load+verify──►  backend/api/context.py  load_context() → Context (+ context_id from content hashes)
                                           │
   HTTP ─► backend/api/handler.py handle() ─┤ (framework-free; meant for FastAPI and a future Lambda)
                                           ▼
                                backend/api/boundary.py  parse_request() → validation, CONTEXT_CHANGED, past/coverage checks
                                           ▼
                                backend/domain/assess.py assess()
                                   ├─ trip.Evaluator   (per-request leg cache; midpoint timing)
                                   │    ├─ c1.evaluate (exposure; returns UNKNOWN under E2)
                                   │    └─ access.resolve_access (C3 official evidence)
                                   ├─ comparisons.journey_resilience / compare_stays / overrun  (skipped under E2)
                                   └─ _trace / _ids  (deterministic plan, comparison and trace IDs)
                                           ▼
                                ww.v1 AssessResponse  ─►  frontend/src/useTrip.ts → Result.tsx / RoadMap.tsx
```

- **Frontend to backend connection [READ]:** `frontend/src/api.ts` calls `/v1/context?mode=LIVE` and `/v1/assess`. `VITE_API_BASE` defaults to the same origin, and the Vite dev server proxies `/v1` to `127.0.0.1:8000` (`vite.config.ts`). The website is served by `scripts/local_api.py`, which by default runs a **preview** `Service` that bypasses the release gate and answers only to localhost.
- **The frontend contains no decision logic [READ].** It displays backend values. The one rule it applies itself is a "most restrictive access per segment" choice for colouring the map line (`Result.tsx`, `MILDEST_FIRST`). That is presentation, not classification.

### 2.3 Functional, partial, mocked or placeholder

| Component | State |
|---|---|
| `backend/domain/*` | Functional and tested |
| `backend/io/*` loaders | Functional, but they read the **local filesystem** (`Path`). There is no S3 adapter. |
| `backend/api/handler.py` | Functional. The docstring says it is "for the future Lambda handler", but **no Lambda entry point exists**. |
| `backend/domain/outlook.py` (R05) | Computes cells internally. **Not exposed over HTTP.** Capability `outlook: False`. |
| `backend/jobs/` | **Empty placeholder** (only `__init__.py`) |
| `live_pipeline_health` | **Hardcoded** `status: "UNAVAILABLE"` in `backend/api/context.py:256`. This is honest, not fabricated: no ingestion has ever run. |
| `infra/` | **Placeholder**: one-line README |
| `data/evidence` | Real but **empty** record set (`{"records": []}`). No official source is connected. |
| `tests/fixtures/two_segment.py` | Synthetic §14 fixture. It is kept out of the shipped package (`pyproject` packages list; `scripts/check_package.py`). |

### 2.4 Duplication and inconsistencies found

- **No duplicate calculation logic** between frontend and backend, and no second engine.
- `backend/api/context.py` is the single place where contexts are built. LIVE and replay share it, which is correct (PRD §3).
- Documentation overlap is heavy: three status documents (`PROJECT_HANDOFF.md`, `project-status-and-prd-gap-audit.md`, `mvp-readiness-and-execution-plan.md`) plus many M3 evidence files. They agree with each other, but `CLAUDE.md` §8 disagrees with all of them.

---

## 3. Git Development History Summary

- **40 commits on `main` only.** Origin has a single branch, `main` @ `8a36cdc`, and there are no pull requests (GitHub API). There are two CI runs, both successful.
- **Authors:**
  - **AnshDarji** (25 commits, 17–18 Dec): contract, the §14 fixture and engine (M0/M1), validated real data (M2), the pre-M3 remediation, M3 stages 1–8, the D1 research dataset, the E2 not-assessed release, and the E3 closure docs.
  - **codeforhim** (15 commits, 18 Dec): the HTTP API (`de69676`), React and Vite (`7108f29`), the map, planner and results, the forecast refresh script and one new live fetch, browser tests, printing and notices, screenshots, API measurement, the CI workflow, and the M6 report.
- Per `project-status-and-prd-gap-audit.md` [DOC], the local history was rewritten to strip AI co-author trailers, then merged with GitHub's initial commit (`0d9385a`) without a force-push. `docs/evidence/commit-hash-map.md` maps old hashes to new ones.
- I checked commit messages against the code. For example, "stage 6 C1 rule evaluator without real thresholds" matches `c1.py` plus an empty `rules`. "Serve context and assess over HTTP" matches `handler.py` plus `local_api.py`. **I found no commit that claims more than the code contains.** Commit `8a36cdc`, "record the push and the first passing CI run", is confirmed by the GitHub API.

---

## 4. Requirement-wise R01–R16 Status Table

The teammate's documents use "MODIFIED UNDER APPROVED EXCEPTION" and "DEFERRED". Under your status scheme those requirements are **BLOCKED**, because an owner and science decision (D1) stops them. Their code may still exist and be tested on the fixture.

| ID | Requirement | Status | Key implementation | Tests (evidence) | What is missing or not integrated |
|---|---|---|---|---|---|
| **R01** | Validated road geometry and waypoints | **COMPLETE** | `scripts/build_route.py`, `backend/io/route_asset.py` (`load_route`, `_check_measurements`), `data/route/shimla-narkanda-r1-3c42339fa46f/` | `test_route_coordinates.py`, `test_route_asset.py` [RAN; the 4 builder tests are skipped locally and pass in CI] | The manifest records 60,639.623 m, 7 waypoints (snap distance ≤ 66 m), 40 segments of 1,439–1,722 m, 242 samples, and 8 passed checks [READ]. **Deviation:** the owner chose the Shimla city approach rather than the NH-5 bypass (labelled `CITY_APPROACH`). |
| **R02** | Terrain elevation and daylight shadow | **PARTIALLY COMPLETE** | `scripts/build_terrain.py`, `scripts/terrain.py`, `backend/io/terrain_asset.py`, `backend/domain/solar.py` (Meeus, no library), `backend/domain/shade.py` (`horizon_at`, `solar_terrain`) | `test_sun_and_shade.py`, `test_solar_line.py`, `test_solar_proposal.py`, `test_terrain*.py` [RAN; 11 gis/pvlib skips locally, pass in CI] | GLO-30 tile `N31_E077`, 72 azimuths × 5°, 30 m to 8 km, 10 m step [READ]. Open items: D4 (weak terrain flags, 35 of 242 samples patched) and D5 (tunnels; `r1.s005` has no shade value). Shade is computed and traced, but no rule consumes it (D1). |
| **R03** | Weather ingestion and validation | **PARTIALLY COMPLETE** | `backend/io/open_meteo.py` (`request_url`, `normalise`, `_check_*`), `backend/io/snapshot.py` (`build_manifest`, `publish_snapshot`), `scripts/probe_weather.py`, `scripts/live_check.py`, `scripts/refresh_forecast.py` | `test_weather.py`, `test_input_integrity.py`, `test_forecast_freshness.py` [RAN] | The exact §6.1 request with `gfs_global` and five points is stored in the live manifest [READ]. **No scheduled ingestion.** Every fetch so far was manual. |
| **R04** | Real coverage and IST time handling | **PARTIALLY COMPLETE** | `backend/domain/timing.py` (`IST`, `local_to_utc`), `backend/domain/weather.py` (`hours_in_local_day`), `backend/api/context.py` (`local_dates`, gap flags), `backend/api/boundary.py` | `test_weather.py::test_prd_half_hour_example`, `::test_ist_day_holds_the_right_source_hours`; `test_context_build.py::test_a_journey_over_midnight…`, `::test_a_return_beyond_the_window_is_partial_not_low`; frontend `app.test.tsx` [RAN / CI] | The logic is complete. It is only "partial" because coverage comes from one manual fetch, not a rolling scheduled one. |
| **R05** | Corridor Day Outlook | **BLOCKED** (D1; response shape unapproved) | `backend/domain/outlook.py::day_outlook` | `test_context_build.py::test_the_outlook_is_the_same_evaluation_hour_by_hour` and 3 others [RAN] | There is no `POST /v1/outlook` route (`handler.py` `ROUTES` has only 2 entries). Every cell would be `UNKNOWN`. |
| **R06** | Deterministic exposure rules | **BLOCKED** (D1). The evaluator is complete; **no rules exist** | `backend/domain/c1.py` (`load_rules` with approved-hash check, `evaluate` strongest-tier), `config/c1_ruleset.json` (`rules: []`), `config/approved_rulesets.json` | `test_c1_rules.py`, `test_rule_review.py`, `test_d1_all_unknown.py` [RAN] | Every segment returns `UNKNOWN` (`NO_RULES_CONFIGURED`), never LOW, as the PRD requires. Rule boundaries are tested only with test values. |
| **R07** | MapLibre map and paired strips | **PARTIALLY COMPLETE** | `frontend/src/RoadMap.tsx`, `Result.tsx` (stretch selector, "Going" and "Coming back" passages), `Why.tsx`; backend `pair_segments`, `segment_pairs` | `frontend/e2e/site.spec.ts` ("the road is drawn and can be picked on the map", keyboard), `app.test.tsx` [CI] | The map, the shared chainage axis and linked selection exist. **Tier colouring, tier distances and the visual comparison of changed rules are not drawn**, because there are no tiers. `Result.tsx` throws if `exposure_assessment === "ASSESSED"`, so it cannot show assessed results at all. |
| **R08** | Outbound, stay and return solver | **COMPLETE** | `backend/domain/timing.py::elapsed` (integer half-mm to µs, rounded half up), `trip.py::Evaluator._evaluate_leg` (entry, midpoint and exit from cumulative mm), `trip.py::Evaluator.trip` (return = arrival + stay) | `test_prd14_fixture.py::test_baseline_times`, `::test_stay_table`; `test_engine.py` [RAN / CI]. Genuine trip hand-checked [DOC: `m3-genuine-live-trip.json`] | Nothing. `estimated_arrival_ist` is an alias of passage, as PRD §8.1 asks. |
| **R09** | Delay sensitivity and JRM | **BLOCKED** (D1/E2: withheld on real data). Logic is complete on the fixture. | `comparisons.py::journey_resilience`; `assess.py` delay cases 0/30/60; the evaluator cache gives 13 unique trips | `test_prd14_fixture.py::test_jrm_*`, `::test_initial_delay_and_overrun_are_different_questions`; `test_engine.py` asserts `trips_computed == 13`, `legs_computed == 26` [CI] | Under E2, `assess()` skips the sweeps (`cases = {}`, `jrm = None`). No frontend control exists. |
| **R10** | Official road accessibility | **PARTIALLY COMPLETE** | `backend/domain/access.py::resolve_access` (12 h staleness on entry, supersession, half-open intervals, vehicle effect), `backend/io/records.py`, `scripts/publish_records.py` | `test_official_access.py`, `test_context_isolation.py`, `test_exposure_not_assessed.py`; e2e "an official closure is shown apart from exposure" [RAN / CI] | The logic is complete. **No official source exists**: the published set is empty, so LIVE access is always `UNKNOWN`. That is a supported, truthful state. |
| **R11** | Decision Trace | **COMPLETE** | `assess.py::_trace`, `_Ids` (content-hash plan, comparison and trace IDs), `record_digest` | `test_stage1_contract.py`, `test_engine.py`, `test_context_build.py::test_the_context_id_follows_every_input`, golden responses [RAN / CI] | The trace includes source point, intervals, raw and normalised values, solar and terrain data, and omitted rules. Rule IDs are always empty (no rules). |
| **R12** | Actual AWS deployment | **NOT STARTED** | — (`infra/README.md` only) | — | SAM template, CoreApiFn, ForecastIngestionFn, S3, DynamoDB, HTTP API, Amplify. Deploying needs owner AWS authorisation. **Writing the template does not.** |
| **R13** | Testing and truthful failure handling | **PARTIALLY COMPLETE** | `boundary.py` error codes, `handler.py` (never raises; 16 KB body cap), `App.tsx` failure states, `Guard.tsx` | ≈1,909 Python tests, 31 frontend, 32 browser [CI]; 1,779 Python [RAN] | Strong locally. There is no deployed demo, no lint or type check for Python (L16), and transitive dependencies are not pinned (L12). |
| **R14** | Historical replay demo | **BLOCKED** (needs approved rules, PRD §6.4; E3) | `backend/io/replay.py` (checksum, status), `data/replay/era5-20260121T00Z-a1912c7a3631/` (`status: CANDIDATE`, 22–24 Jan 2026 IST) | `test_weather.py::test_replay_*`, `test_context_build.py::test_a_candidate_replay_is_never_served_publicly` [RAN] | `REPLAY_UNAVAILABLE` on every public path. No UI button. Simulated presets are not built. |
| **R15** | Cloud ingestion status | **NOT STARTED** | Health is hardcoded `UNAVAILABLE` | — | It needs R12: a DynamoDB status item and a real context health block. |
| **R16** | Shorter-stay comparison and overrun | **BLOCKED** (D1/E2). Logic is complete on the fixture. | `comparisons.py::compare_stays`, `_change_found`, `overrun`; `assess.py::_adjustment` | `test_prd14_fixture.py` (all negative cases in §14) [RAN] | Withheld on real data (`adjustment: null`). No frontend preview, "Use this plan" or "Restore original". |

**Summary:** 3 COMPLETE (R01, R08, R11) · 6 PARTIALLY COMPLETE (R02, R03, R04, R07, R10, R13) · 5 BLOCKED (R05, R06, R09, R14, R16) · 2 NOT STARTED (R12, R15).

---

## 5. Acceptance Test T01–T21 Status Table

"Synthetic only" means the test passes only on the §14 two-segment fixture or on hand-built inputs. **That proves algorithm behaviour, not real-world validity** (PRD §15).

| Test | Exists? | Location (representative) | Result | Synthetic only? | Gaps or missing edge cases |
|---|---|---|---|---|---|
| **T01** R01 | Yes | `test_route_coordinates.py`, `test_route_asset.py` | Pass [RAN]; builder subset [CI] | No (real OSM asset) | Subroute clipping at interior waypoints is tested; I found no explicit numeric tolerance in the PRD's wording for conservation. |
| **T02** R02 | Yes | `test_sun_and_shade.py`, `test_solar_line.py`, `test_solar_proposal.py`, `test_terrain_reader.py` | Pass [RAN]; pvlib reference checks [CI] | Mixed: real tile sample `tests/fixtures/kufri_glo30.tif` | Rebuilding from the raw tiles is skipped everywhere (the tiles are not in the repository). D4 and D5 are undecided. |
| **T03** R03 | Yes | `test_weather.py::test_bad_batches_are_rejected`, `::test_unsupported_snowfall_is_recorded_not_replaced`, `::test_one_missing_value_stays_a_gap`, `::test_totals_start_an_hour_before_the_first_label`; `test_input_integrity.py` | Pass [RAN] | Mostly synthetic payloads, plus checks on the stored real payload | No test of a *scheduled* ingestion run (none exists). |
| **T04** R04 | Yes | `test_weather.py::test_prd_half_hour_example` (10:45 IST → 05:15 UTC, ¼ interpolation, sum ending 06:00 UTC), `test_context_build.py` (midnight, window, partial return); `app.test.tsx` "only the offered days can be picked" | Pass [RAN / CI] | Mixed | Past departure refused (D10) ✔. Partial first and last day ✔ (`test_a_partial_day_has_only_its_available_hours`). |
| **T05** R05 | Partial | `test_context_build.py::test_the_outlook_is_the_same_evaluation_hour_by_hour`, `::test_flagged_spans_*`, `::test_a_stale_outlook_is_all_unknown` | Pass [RAN] | Uses draft or test rules | No API endpoint, so nothing is tested through HTTP. |
| **T06** R06 | Partial | `test_c1_rules.py` (below, at and above cutoffs, strongest tier, shade-needs-atmosphere, invalid config → UNKNOWN) | Pass [RAN] | **Yes. No real rule exists.** | Unrunnable for real until thresholds are approved. |
| **T07** R07 | Partial | `test_prd14_fixture.py::test_same_stretch_is_paired_across_legs`; e2e map/keyboard; `assess.py::_ranges` | Pass [RAN / CI] | Tier sums are synthetic only | Tier metres and range-merge rendering in the UI are untestable (no tiers). |
| **T08** R08 | Yes | `test_prd14_fixture.py::test_baseline_times`, `::test_stay_table`, `::test_closure_after_the_midpoint_still_blocks_the_trip`; `test_engine.py` (reverse duration equality, determinism; hypothesis) | Pass [RAN; hypothesis part CI] | Fixture, plus one genuine trip hand-check [DOC] | — |
| **T09** R09 | Yes | `test_prd14_fixture.py::test_jrm_never_crosses_an_earlier_failure`, `::test_jrm_unknown_before_failure_is_not_a_margin`, `::test_jrm_caps_at_120`, `::test_selected_delay_is_applied_once`; `test_engine.py` (13 trips and 26 legs) | Pass [RAN / CI] | **Yes** | Withheld on real data (E2). |
| **T10** R10 | Yes | `test_official_access.py` (supersession chains, doubtful records, expiry → UNKNOWN), `test_context_isolation.py` (12 h on entry, cases 1–8 in `audit-findings.md`), `test_prd14_fixture.py::test_closure_suppresses_…` | Pass [RAN] | Yes: the real set is empty | No real authority feed exists to test against. |
| **T11** R11 | Yes | `test_stage1_contract.py`, `test_context_build.py::test_the_context_id_follows_every_input`, `::test_plan_ids_differ_between_contexts`, golden files | Pass [RAN] | Mixed | Trace rule IDs are never populated on real data. |
| **T12** R12 | **No** | — | **Not run** | — | Needs a deployment. |
| **T13** R13 | Partial | `frontend/e2e/site.spec.ts` (16 tests × desktop and phone), `frontend/test/app.test.tsx`; `scripts/measure_api.py` | Pass [CI] (not run locally) | Uses the stored real forecast through the local API | "Cold LIVE flow" is local, not hosted. Delays are withheld. Firefox, Safari and real phones are untested. |
| **T14** A01 | No (A01 not shipped) | — | N/A | — | — |
| **T15** R07/R16 | Partial | `test_prd14_fixture.py::test_adjustment_explains_what_changed`, `::test_same_stretch_is_paired_across_legs` | Pass [RAN] | **Yes** | The UI shows both passages but no rule or evidence diff. The "warming return" and "worsening return" cases need tiers. |
| **T16** R16 | Yes (fixture) | `test_prd14_fixture.py`: `test_stay_table`, `test_prd_expected_partial_response`, `test_minimum_110_leaves_no_grid_point`, `test_minimum_105_has_no_earlier_option`, `test_unknown_at_nearest_stay_stops_the_claim`, `test_high_outbound_cannot_be_repaired`, `test_no_passing_time_found`, `test_using_the_suggestion_matches_its_preview_and_can_be_undone` | Pass [RAN] | **Yes** | Not reachable on real data. There is no UI to "use" or "restore". |
| **T17** R14 | Partial | `test_weather.py::test_replay_is_complete_and_only_a_candidate`, `::test_corrupt_or_missing_replay_is_an_error`, `::test_a_relabelled_or_incomplete_replay_is_refused`; `test_context_build.py::test_each_mode_reads_only_its_own_data`, `::test_current_notices_stay_out_of_replay_and_simulated_ones_out_of_both` | Pass [RAN] | Real ERA5 data, private path only | No accepted replay, no reset flow, no UI. |
| **T18** R15 | **No** | — | **Not run** | — | Duplicate slot, late older write and interrupted S3 publication are all untested because no publisher exists. |
| **T19** R13 | Partial | Full suite; `scripts/check_package.py` (package starts from a clean install) [CI] | Pass [CI] | — | No lint or type check for Python. No coverage measurement. |
| **T20** A06 | No (not shipped) | — | N/A | — | — |
| **T21** R13 | Yes | `test_contract_and_isolation.py`, `test_http_api.py`, `frontend/test/contract.test.ts`, `app.test.tsx` ("a late answer to an older plan is dropped", "new data is fetched once when the context has changed") | Pass [RAN `test_http_api`; rest CI] | — | Covers only the 2 shipped operations. 404, 405 and 500 replies carry no contract `code` (owner decision pending). |

### Spot checks of the topics you flagged

| Topic | Finding |
|---|---|
| UTC and IST, half-hour offset | `timing.IST = UTC+05:30` fixed, with no DST. The §6.2 example is reproduced exactly in `test_weather.py::test_prd_half_hour_example` ✔ [RAN] |
| Missing and stale weather | Stale → every segment `UNKNOWN` (`trip.py::exposure_at`, decision 4). A missing hour is never bridged ✔ |
| Coverage boundaries | The departure must be inside coverage (else 400). A return outside it gives a partial `UNKNOWN` result (decision 13) ✔ |
| Terrain shadow | Circular wrap at north, night handling, all-samples-required. Tested ✔. Unused by rules. |
| Exposure rule boundaries | Tested with test thresholds only ✔ / real: N/A |
| Reverse traversal, midpoint passage | `Evaluator._evaluate_leg` uses `route.span(dest, origin)`. Chainage is preserved. Reverse duration equality is tested ✔ |
| JRM | Contiguous prefix, stops at the first fail or unknown, 13 shared offsets ✔ (fixture) |
| Official closure precedence | `TripStatus` order matches PRD §8.2. Closures over 12 h old still block. Expiry never gives OPEN ✔ |
| UNKNOWN accessibility | The default when no records exist. Shown as "unverified" in the UI ✔ |
| Trace reproducibility | Content-hash IDs. A clean-copy determinism run is recorded [DOC] ✔ |
| Replay isolation | A mode reads only its own data and notices. `SIMULATED` notices are kept out of both modes ✔ |
| Request-scoped simulation | **Not built.** The replay presets of PRD §6.4 do not exist. LIVE rejects `replay_preset_id` (`SIMULATION_NOT_ALLOWED`) ✔ |
| Schema validation and stale context | jsonschema on every request. `CONTEXT_CHANGED` 409 when `(context_id, mode, preset)` differ. The client retries once ✔ |

---

## 6. Phase-wise M0–M6 Completion Report

| Milestone | Objective (PRD §16.2) | Done (evidence) | Remaining | Blockers | Exit met? |
|---|---|---|---|---|---|
| **M0** Audit and contracts | Files, stack, cloud access, enums, contracts, geometry versioning | `contracts/ww.v1.schema.json`, enums in `backend/domain/models.py`, `docs/route-versioning.md`, ownership table in `decisions.md`, region decision (`ap-southeast-2`) | **Proof that AWS resources can be created** | AWS authorisation | **No** (partial) |
| **M1** Small complete journey | §14 fixture in Python and through the client contract; 120, 105 and 90 min outcomes | `tests/fixtures/two_segment.py`, `two_segment.response.json` golden, `test_prd14_fixture.py` [RAN], `frontend/test/contract.test.ts` [CI] | — | — | **Yes** |
| **M2** Real data | Pinned OSM, DSM and weather manifests; five points; time semantics; historical candidate; **first scheduled run and health** | Route, terrain, live and replay manifests with SHA-256 pointers; `docs/evidence/m2-*.json`; `m2-summary.md` | First scheduled AWS run, live health | Owner deferred; AWS | **No** (partial) |
| **M3** Real engine | Approved rules, C1–C3, coverage, R05, tier distances, JRM, R16, traces, one genuine trip | C1 connected (UNKNOWN), C2, C3, coverage, traces, genuine LIVE trip, stage 11 live check (`m3-exit-report.md`, `m3-genuine-live-trip.json`) | R05, R06, R09, R16, tier distances, replay | **D1 (no defensible thresholds)** | **No.** Closed under owner exception E3, explicitly *not* PRD-compliant |
| **M4** Public core | Map, paired strips, comparison, evidence, replay/reset, AWS health, signed-out load | HTTP API (2 ops), React app, map, planner, per-stretch times, notices, disclosure, states, responsive, axe checks, e2e in CI | Comparison UI, replay/reset, real AWS health, **public URL**, gate decision | D1, AWS, owner gate | **No** (partial, local only) |
| **M5** Priority extras | Matrix after direct-solve tests; Outlook tab | Printable plan (O02) and polish (O03), which are P2 items | A01, A06 | D1 | **No** (blocked) |
| **M6** Freeze and submit | Execute the test plan, record outputs, proof, video, submit | `m6-test-report.md`, screenshots, `SUBMISSION.md` draft, CI green | AWS proof, video, signed-out link test, submission | AWS, owner decisions | **No** (partial) |

**Old four-day plan (Final Documentation v1.0 §14), for context only:** Developer 1 (geo and environment) and Developer 3 (evidence and quality) are effectively covered by AnshDarji's work. Developer 4 (frontend, *minus Amplify*) is covered by codeforhim. **Developer 2's AWS half (SAM, S3, DynamoDB, API, EventBridge) has no owner and no code.** The Thursday gate "SAM skeleton deployed" and the Friday gate "C1/C2/C3 run on AWS" were both missed. LFTP from the old plan is correctly dropped by PRD 3.0, which absorbed it into R16.

**Where the project actually is:** M4/M6 local work is largely done. The project is stalled on **(a) AWS (R12, R15)**, which is unowned and buildable, and **(b) D1**, which is external science and not buildable.

---

## 7. Data and AWS Infrastructure Audit

### 7.1 Data

| Item | Configuration in repo | Validated? | Notes |
|---|---|---|---|
| OSM road geometry | `data/route/source/osm-shimla-narkanda-r1.json` (OSM as of 2026-12-17 16:35 UTC, sha256 pinned) → `route.json` | **Yes**: 8 recorded checks pass; tests [RAN] | 32 OSM ways, 2,309 nodes, ODbL attribution present. Distances are horizontal geodesic (slopes not counted, as documented). |
| Waypoints | 7 OSM place nodes snapped ≤ 66 m (limit 100 m) | Yes | Shimla start is the city road, not the NH-5 bypass (owner decision) |
| Copernicus GLO-30 DSM | `data/terrain/source-manifest.json`: tile `N31_E077`, DEM, EDM and other aux files with URLs and sha256; EGM2008 heights | Yes, for the stored asset; **raw tiles are not in the repo** | Horizon rays: 72 × 5°, 30 m to 8 km. 35 of 242 samples patched (F10/D4). 4 tunnel spans recorded (F12/D5) |
| Weather API and model | `config/weather.json`, live `gfs_global`; the exact §6.1 URL is stored in the manifest | **Yes**: probe and stage 11 check, raw payload kept | Five points: SHIMLA, KUFRI, THEOG, MATIANA, NARKANDA (the road-snapped waypoint coordinates). They fall in **only 2–3 model grid cells** [DOC] |
| Live snapshots | `data/live/gfs_global-20261218T04Z…` and `…T11Z…`; pointer → `2026-12-18T152514Z` | Yes (checksummed) | **STALE now** (fetch age > 7 h). Coverage ends **2026-12-20 15:25 UTC (20:55 IST)** |
| Historical reanalysis | `data/replay/era5-20260121T00Z-a1912c7a3631/` (ERA5, 21 Jan 18:30 UTC → 24 Jan 18:30 UTC = 22–24 Jan IST), `status: CANDIDATE` | Integrity yes; **acceptance no** | `era5_land` lacked precipitation; `era5_seamless` blends datasets (decision 12) |
| Official evidence | `data/evidence/evidence-657fff9d909c/records.json` = `{"records": []}` | Truthfully empty | No public official NH-5 status source was found |
| Research dataset (D1) | `data/research/` (10 winters; IMD, MODIS, MERRA-2 and ERA5 features) | [DOC] | Supports the D1 decision; not used at runtime |
| Units, nulls, provenance | Units in manifests; nulls carry `AbsenceReason`; provenance REAL, HISTORICAL or SIMULATED is enforced per mode | Yes [READ] | Temperature is not corrected for road height (F9, 244–1,363 m grid-to-road difference [DOC]) |

### 7.2 AWS — the four levels you asked to separate

| AWS item | 1. Written in repo | 2. Deployed | 3. Executed | 4. Verified end to end |
|---|---|---|---|---|
| S3 buckets and object layout | ✗ (local `data/` layout is S3-ready in shape: immutable versioned folders plus a `current.json` pointer) | ✗ | ✗ | ✗ |
| Lambda: CoreApiFn | ✗ (`backend/api/handler.py::handle` is the intended core; no Lambda event adapter) | ✗ | ✗ | ✗ |
| Lambda: ForecastIngestionFn | ✗ (`backend/jobs/` empty; building blocks exist in `backend/io/open_meteo.py`, `backend/io/snapshot.py`, `scripts/live_check.py::fetch_once`) | ✗ | ✗ | ✗ |
| API Gateway HTTP API | ✗ | ✗ | ✗ | ✗ |
| DynamoDB `WinterWayMeta` | ✗ | ✗ | ✗ | ✗ |
| EventBridge Scheduler (ScheduleV2) | ✗ (cadence decided: every 3 h) | ✗ | ✗ | ✗ |
| AWS SAM template | ✗ (`.gitignore` already ignores `.aws-sam/` and `samconfig.toml`) | ✗ | ✗ | ✗ |
| IAM roles | ✗ | ✗ | ✗ | ✗ |
| Amplify hosting | ✗ (frontend builds to `dist/`; `VITE_API_BASE` hook exists) | ✗ | ✗ | ✗ |
| CloudWatch logs and evidence | ✗ (the handler already logs correlation IDs, without request data) | ✗ | ✗ | ✗ |

The account is restricted to **`ap-southeast-2`** by a managed policy (owner decision of 17 Dec). I did not access, list or modify any AWS resources, and I printed no credentials. No secrets were found in source by my greps for `AWS_`, `SECRET` and `api_key`. The teammate reports a history-wide secret scan [DOC].

---

## 8. Frontend and Backend Integration Status

| Concern | Status |
|---|---|
| Contract source of truth | One JSON Schema. TS types are generated and CI checks them for drift (`npm run check:generated`). Python validates requests with the same schema (`backend/api/contract.py`). ✔ |
| Operations | `GET /v1/context` ✔, `POST /v1/assess` ✔, `POST /v1/outlook` ✗, `POST /v1/matrix` ✗ (A01 not shipped; the request type exists in the schema per decision 6) |
| Modes | The frontend hardcodes `mode: "LIVE"`. No HISTORICAL_REPLAY path in the UI. |
| Request fields | The frontend always sends `selected_delay_min: 0` and **omits `minimum_stay_minutes`**. No delay or stay-comparison controls. |
| Stale-context handling | 409 `CONTEXT_CHANGED` → one automatic reload and retry (`useTrip.ts`). Aborts drop out-of-order replies. ✔ Tested. |
| Loading and unavailable states | Loading/updating status, `role="alert"` failures with codes, retry, and "isn't open to the public yet" for a closed gate. ✔ |
| Map failure | Falls back to the road drawn on a plain background (owner decision). ✔ |
| Public vs local | **Public path = 503 for everything while the gate is closed.** Only `scripts/local_api.py` preview mode serves trips, and only to localhost. |
| Assessed results | `Result.tsx` **throws** when `exposure_assessment === "ASSESSED"`. Once rules are ever approved, the frontend needs tier rendering, distances, R09 and R16 UI before it can show anything. That is deliberate and safe now, but it is a known integration debt. |
| Health | Context returns `UNAVAILABLE`. The UI says "Automatic forecast updates are not running". Truthful. |

---

## 9. Critical Bugs, Risks and Blockers

I found **no functional bug** in the engine paths I read or ran. The risks below are ranked by impact on submission.

| # | Severity | Item | Evidence | Effect |
|---|---|---|---|---|
| 1 | **Critical (P0)** | No AWS deployment and no scheduled ingestion (R12, R15, T12, T18) | `infra/README.md`, empty `backend/jobs/` | Two P0 requirements fail. Judges' "Built on AWS" criterion (§17) is unmet. |
| 2 | **Critical (time)** | Live forecast coverage ends 20 Dec 20:55 IST and is already STALE | `data/live/.../manifest.json` `fetched_utc 2026-12-18T15:25:14Z`, `LIVE_HORIZON = 48h`, `MAX_FETCH_AGE = 7h` | The local demo stops offering any departure before the deadline. A fetch is needed (owner approval) or the scheduler. |
| 3 | High | D1: no exposure rules, so R05, R06, R09, R14 and R16 are blocked | `config/c1_ruleset.json` `rules: []` | The product's signature interaction (same stretch out and back, shorter-stay comparison) cannot be shown on real data. External science blocker. |
| 4 | High | Public release gate closed | `config/release_gates.json` | Even a deployed API would answer 503 until the owner opens it. The condition (frontend disclosure built and tested) now appears satisfied per e2e tests [CI]. |
| 5 | Medium | `CLAUDE.md` §8 is stale ("M3 has not started") | compare with `README.md` and `decisions.md` | Misleads agents and new contributors. |
| 6 | Medium | Backend loaders are filesystem-only (`Path`) | `backend/api/context.py::load_context(data: Path, …)` | Lambda needs either the data bundled into the package or downloaded to `/tmp` from S3 on cold start. This is a design decision for R12. |
| 7 | Medium | Environment mismatch for contributors | Python 3.11 here vs `>=3.13` required | I could not run the full suite locally. Set up a 3.13 environment before coding. |
| 8 | Medium | Weather point spacing: 5 points share only 2–3 grid cells; no lapse correction (F9) | `docs/research/winter-dataset.md` [DOC] | Matters only once rules exist. Must be disclosed. |
| 9 | Low | Transitive dependencies unpinned (L12); no Python lint or types (L16); no LICENCE file (L15) | `audit-findings.md` | Hygiene before deployment and publication. |
| 10 | Low | OpenFreeMap has no uptime guarantee (L13) | `RoadMap.tsx` | Fallback exists. |
| 11 | Low | 404, 405 and 500 replies have no contract `code` | `handler.py::_outside_contract` | Awaiting the owner, who owns the contract. |
| 12 | Info | Open-Meteo free tier is non-commercial | `mvp-readiness…` §J | Keep the project non-commercial; attribution is present. |

**Security [READ]:** request bodies are capped at 16 KB. Inputs are allowlisted (mode, waypoints, vehicle `UNSPECIFIED`). No client-supplied URLs, keys or thresholds are accepted. The local preview refuses non-localhost hosts and ignores proxy headers. Logs carry no request data. No issues found.

**Performance [DOC, local only]:** context 66 ms warm, 1.7 s cold; assess 171 ms median, 223 KB raw / 19 KB compressed (`m6-local-measurements.json`). These are not Lambda figures. The 223 KB response with inline traces for 80 traversals is acceptable but worth gzip at API Gateway.

**Scope:** no out-of-scope features found. The P2 printable summary was built before the P0 AWS work, which is a prioritisation concern, not a defect.

---

## 10. Completed vs Partially Completed vs Not Started Work

**Completed (verified by tests I ran or CI):**
- §14 two-segment fixture, all positive and negative cases (M1)
- Validated route asset and its loader (R01)
- Midpoint timing engine, round trip and reverse leg (R08)
- Decision Trace and deterministic IDs (R11)
- Official access logic, including 12 h ageing on entry, supersession and expiry rules (R10 logic)
- Freshness policy (7 h fetch, 18 h model run)
- Coverage and IST handling (R04 logic)
- JRM, delay cases and the R16 search on the fixture
- E2 not-assessed release with the mandatory disclosure, enforced backend and frontend
- ww.v1 contract with generated TS types
- HTTP handler for 2 operations; local FastAPI server
- React and MapLibre website with planner, per-stretch times, notices, states, printing, axe checks and e2e tests
- CI on Linux and Windows

**Partially completed:**
- Terrain shade (D4, D5 open)
- Weather ingestion (manual only)
- R07 strips (no tiers)
- Outlook (internal only)
- Replay (candidate only)
- R13 hardening
- M6 evidence (no video, no AWS)

**Not started:**
- SAM template, Lambda entry points, ForecastIngestionFn
- S3, DynamoDB, Scheduler, HTTP API, Amplify
- Real pipeline health (R15)
- Outlook and matrix endpoints
- Replay UI and reset
- Delay, JRM and stay-comparison UI
- Simulated replay presets
- Demo video, usability test

---

## 11. Recommended Next Tasks for Me (priority order)

These tasks were chosen because they are **P0**, **unblocked by D1**, and sit in files **no teammate is working in** (`backend/jobs/`, `infra/`, a new Lambda adapter). Deploying needs owner AWS approval. **Building and testing locally does not.**

### Task 1 — Reproducible local environment and baseline (prerequisite)
- **PRD:** R13, T19 · **Complexity:** Low
- **Expected:** Python 3.13 virtual environment plus `pip install -e ".[dev,gis]"`, `npm ci`, and the full suite green locally, matching CI.
- **Files:** none modified. `pyproject.toml`, `frontend/package-lock.json` read only.
- **Dependencies:** your approval to install Python 3.13 and packages, which I did not do during this audit.
- **Acceptance:** `python -m pytest` reports about 1,909 passed and 1 skipped. `npm test` passes, as do `npm run test:e2e` and `python -m scripts.check_package`.

### Task 2 — ForecastIngestionFn with safe two-step publication
- **PRD:** R03, R12, R15; T03, T18; §6.1, §10.1
- **Expected:** `backend/jobs/ingest.py` does the following:
  1. Takes a deterministic scheduled-slot ID and a separate invocation ID.
  2. Fetches the five-point batch once, reusing `backend/io/open_meteo.py::request_url` and `normalise` and the logic in `scripts/live_check.py::fetch_once`.
  3. Writes the payload and manifest to an immutable S3 key, reusing `backend/io/snapshot.py::build_manifest`.
  4. Updates the DynamoDB active pointer **conditionally**, only for a newer slot.
  5. Records last attempt separately from last success.
  6. Bounds retries.
  7. Writes a structured log.

  Put the storage behind a small interface so it is unit-testable without AWS.
- **Existing files to reuse:** `backend/io/open_meteo.py`, `backend/io/snapshot.py` (`build_manifest`, `oldest_run_start`, `_check_hours`), `scripts/live_check.py`, `config/weather.json`.
- **Create:** `backend/jobs/ingest.py`, `tests/test_ingest.py`. Possibly `backend/io/store.py` (S3 and DynamoDB adapter).
- **Dependencies:** `boto3` is preinstalled in the Lambda runtime but is a new dev dependency for tests. `moto`, or a hand-written fake, needs owner approval as a dev dependency.
- **Acceptance (T18):** a duplicate slot is a no-op; an older late write does not overwrite a newer pointer; an interrupted S3 write never becomes active; a failed newer run shows degraded status while the old snapshot stays; no replay data appears in live health; the provider is never called during assessment.
- **Complexity:** High

### Task 3 — CoreApiFn Lambda adapter and S3-backed data loading
- **PRD:** R12; T12, T21; §10, §11.1
- **Expected:** `backend/api/lambda_entry.py` translates an API Gateway HTTP API v2 event to `handler.handle(method, path, query, body, data)` and back, adding CORS and `Cache-Control`. It resolves the active data bundle from the DynamoDB pointer and S3 into `/tmp` on cold start, reused when warm.
- **Existing files to reuse:** `backend/api/handler.py` (unchanged), `backend/api/context.py::load_public`.
- **Create:** `backend/api/lambda_entry.py`, `tests/test_lambda_entry.py`. Add the module to the package list in `pyproject.toml` (a small, reviewable change).
- **Dependencies:** Task 2's pointer format.
- **Acceptance:** same status and body as the local API for identical requests; makes no weather call; gives a 503 with a safe code when the bundle is missing or corrupt; `scripts.check_package` still passes.
- **Complexity:** Medium

### Task 4 — AWS SAM template (write and validate; deploy only after approval)
- **PRD:** R12, R15; §10, §10.3
- **Expected:** `infra/template.yaml` with:
  - a private versioned S3 bucket
  - a DynamoDB `WinterWayMeta` table (on-demand)
  - CoreApiFn on an HTTP API, with throttling and a CORS allowlist
  - ForecastIngestionFn with ScheduleV2 `rate(3 hours)`, start disabled or parameterised
  - least-privilege IAM
  - log retention
  - `Region` as a parameter (default `ap-southeast-2`)
  - cost tags

  Also add deployment steps in `infra/README.md`.
- **Create:** `infra/template.yaml`, `infra/README.md` (replacing the one-line placeholder, which is the only existing file touched).
- **Dependencies:** Tasks 2–3. The SAM CLI to run `sam validate --lint` locally. **Owner approval and credentials** for `sam deploy`.
- **Acceptance:** `sam validate --lint` passes; `sam build` succeeds without the `gis` extra. After approval: stack outputs plus one real scheduled invocation in CloudWatch whose `snapshot_id` matches `GET /v1/context`.
- **Complexity:** Medium

### Task 5 — Real live pipeline health in the context response
- **PRD:** R15; T18; §10.2
- **Expected:** replace the hardcoded `live_pipeline_health: UNAVAILABLE` with values read from the DynamoDB status item:
  - `last_attempt_utc`, `last_attempt_status`, `last_successful_ingestion_utc`
  - `source_issue_utc`, `model_id`, `coverage_*`, `snapshot_id`
  - the correlation ID

  Keep `UNAVAILABLE` when no item exists. Never display health in replay data.
- **Files:** `backend/api/context.py` (lines around 256). **This is a shared file, so coordinate with AnshDarji.** The contract fields probably already exist; check `LivePipelineHealth` in the schema before any change. Contract changes are owner-owned.
- **Acceptance:** degraded status after a failed newer run; stale suppression unchanged; frontend text stays truthful (`Result.tsx` already branches on `status !== "OK"`).
- **Complexity:** Medium

**Optional, after the above:** Amplify configuration (`amplify.yml`, `VITE_API_BASE`). It is Low complexity but touches the frontend build, so agree it with codeforhim first.

---

## 12. Exact Recommended Starting Point

1. Read, in this order:
   - `docs/decisions.md` (all, especially D1, E2, E3 and the 18 Dec freshness and region decisions)
   - `backend/api/handler.py`
   - `backend/api/context.py` (`load_public`, `load_context`, lines 54–120 and 250–275)
   - `backend/io/snapshot.py`
   - `backend/io/open_meteo.py`
   - `scripts/live_check.py` and `scripts/refresh_forecast.py`
   - `config/weather.json`, `config/release_gates.json`
   - PRD §6.1, §10, §11.1 and §11.3
2. Set up Python 3.13 and run the full suite (Task 1).
3. Create a branch (for example `feat/aws-ingestion`). Do not work on `main`, per `docs/CONTRIBUTING.md`. **Start Task 2 in `backend/jobs/ingest.py`** behind a storage interface, test-first against the T18 cases.

**Reuse, don't recreate:** `handle()`, `load_public()`, `build_manifest()`, `normalise()`, `request_url()`, `fetch_once()`, the `ApiError` codes, the jsonschema validator, and the immutable folder plus `current.json` pointer pattern, which maps directly onto S3 keys and a DynamoDB pointer.

**Avoid modifying (conflict and authority risk):**

| Path | Why |
|---|---|
| `backend/domain/**` | Engine; owned and heavily tested |
| `contracts/ww.v1.schema.json` | Owner-owned contract |
| `config/c1_ruleset.json`, `config/approved_rulesets.json`, `config/release_gates.json` | Owner decisions |
| `data/**/current.json` and pinned assets | Evidence integrity |
| `tests/fixtures/*.response.json` golden files | Change only through `tests.update_golden` with review |
| `frontend/src/**` | codeforhim's active area |
| Existing docs | Your instruction; also the evidence trail |

---

## 13. Suggested Development Sequence

```
Day-of order (19 Dec freeze 18:00 IST per PRD §16.3, submit 20 Dec 20:30 IST)

 1. Owner: approve AWS budget/credentials + one forecast refresh + CLAUDE.md §8 update   (decisions, parallel)
 2. Me:   Task 1 env  →  Task 2 ingestion (local tests)  →  Task 3 Lambda adapter
 3. Me:   Task 4 SAM template, sam validate/build  →  [owner approval]  →  sam deploy (ap-southeast-2)
 4. Me:   first real scheduled run → CloudWatch log ↔ DynamoDB pointer ↔ /v1/context snapshot_id   (T18 evidence)
 5. Me:   Task 5 real health  (coordinate context.py with AnshDarji)
 6. codeforhim: Amplify hosting with VITE_API_BASE → signed-out load test (T12, T13)
 7. Owner: gate decision → public URL serves the not-assessed release with disclosure
 8. Team: video per §17.1 (state D1 openly), SUBMISSION.md, checklist §17.2
```

If AWS is not authorised in time, still finish Tasks 2–4 with local tests and `sam validate`. Then state plainly in the submission that the system is not deployed (PRD §11.3, §17.2). Never claim deployment without evidence.

---

## 14. Questions and Decisions Requiring Teammate or Owner Confirmation

1. **AWS authorisation:** may I create the SAM stack in `ap-southeast-2`? What budget or cost alarm? Whose credentials, configured locally and never in the repo? (Blocks R12, R15, M0, M2.)
2. **Who owns AWS?** The old plan's Developer 2 role is unfilled. Confirm that I take `infra/`, `backend/jobs/` and a new `backend/api/lambda_entry.py`.
3. **Forecast refresh:** approve a manual `python -m scripts.refresh_forecast` before the live coverage ends on 20 Dec at 20:55 IST, or rely on the scheduler?
4. **Lambda data strategy:** bundle the route, terrain and evidence assets into the deployment package (smaller attack surface; redeploy for each route change) or read everything from S3? I recommend: route, terrain and evidence from S3 with a pointer, as PRD §10 says.
5. **New dev dependencies:** may I add `boto3` (and `moto` or a fake) to the `[dev]` extra for ingestion tests?
6. **Release gate:** the E2 condition (prominent tested disclosure) looks met per CI e2e. Will the owner open `config/release_gates.json` for the public deployment?
7. **Submission framing:** confirm submitting with exposure not assessed (D1), and how the video states it (open item G4 in the MVP plan).
8. **`CLAUDE.md` §8:** the owner should update it. It currently contradicts the repository state.
9. **Contract:** a code for 404, 405 and 500 replies, and whether `LivePipelineHealth` needs fields for Task 5 (owner-owned contract).
10. **Unconfirmed readings:** the readings from M3 stages 3 and 5–8 in `decisions.md` are still "to be confirmed by the owner" (A6).
11. **Earlier documentation conflicts** (resolved in favour of PRD 3.0 unless the owner says otherwise):
    - the old 7-verdict model (`RETURN_TRAP_MODELLED`, `FEASIBLE_WITH_CAUTION`, `FEASIBLE`) vs PRD 3.0's 5 statuses
    - LFTP vs R16
    - segment-entry timing vs midpoint
    - +30/+60/+90 delays vs +0/+30/+60
    - Strands/Bedrock (excluded by PRD 3.0)

    The code follows PRD 3.0 in every case.

---

*End of audit. No implementation has been started. Awaiting your approval.*
