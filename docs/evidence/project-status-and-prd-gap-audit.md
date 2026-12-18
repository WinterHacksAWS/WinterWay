# WinterWay — Project Status and PRD Gap Audit

## Repository Status

This audit reflects the committed and integrated repository state on the official GitHub `main` branch.

- Repository: https://github.com/WinterHacksAWS/WinterWay
- Default branch: `main`
- Latest integration commit: `0d9385a`
- Cleaned local development commits: 22
- Original GitHub initial commit: `6bc0531` (preserved)
- Total reachable commits: 24
- Working tree: Clean at the time of verification.

The five logical commits cover the historical research foundation, D1 science decision, E2 implementation, E3/M3 closure evidence, and developer handoff documentation.

All 17 Claude co-author trailers were removed through a verified history rewrite. The resulting history was integrated with GitHub's original history without force-pushing.

**Important:** Git history completion does not imply product completion or full PRD compliance. M3 was closed under the E3 scope exception. Deferred requirements and the closed public release gate remain as documented in this audit.

Status words: **COMPLETE**, **PARTIAL**, **NOT STARTED**, **BLOCKED**,
**DEFERRED**, **MODIFIED UNDER APPROVED EXCEPTION**, **NOT APPLICABLE**. A
requirement is never COMPLETE only because unit tests pass: tests on the
synthetic two-segment fixture prove logic, not a working product.

## A. Executive summary

- **What exists:** a tested Python engine (timing, round trip, official
  access, traces, sun and terrain shade, freshness, coverage), real stored
  route, terrain and weather data, a JSON Schema contract with generated
  TypeScript types, a ten-winter research dataset, and one recorded genuine
  LIVE trip.
- **What does not exist:** any HTTP server (no FastAPI app, no Lambda
  handler), any user interface (no React, Vite or MapLibre code), any AWS
  infrastructure (no SAM template), scheduled ingestion.
- **Exposure:** not assessed. D1 keeps every exposure classification
  `UNKNOWN`; no threshold exists. Every trip is `INSUFFICIENT_DATA` unless an
  official closure blocks it.
- **Milestones:** M0 partial (AWS proof), M1 complete, M2 partial (scheduled
  AWS run), **M3 closed under the E3 scope exception — not compliant with the
  original M3 criteria**, M4–M6 not started.
- **Current phase:** repository baseline and handoff, before M4.
- **Main limitations:** no exposure assessment (scientific), no official road
  source (external), no deployment (authorisation), tested on Windows only.

## B. Traceability matrix

### Requirements (PRD §2.2)

| ID | Original description | Status | Implementation | Tests | Evidence | Remaining work / reason | MVP relevance |
|---|---|---|---|---|---|---|---|
| R01 | Validated ordered NH-5 geometry, waypoints, measured distance | COMPLETE (route modified by owner decision) | `scripts/build_route.py`, `backend/io/route_asset.py`, `data/route/` | `tests/test_route_asset.py`, `tests/test_route_coordinates.py` | `docs/evidence/m2-summary.md`, `m2-route-crosscheck.json` | Route starts in Shimla city and labels the city approach separately (decision 17 Dec) | High |
| R02 | Versioned GLO-30 elevation and daylight terrain-shadow estimates | PARTIAL | `scripts/build_terrain.py`, `backend/io/terrain_asset.py`, `backend/domain/solar.py`, `shade.py`, `data/terrain/` | `test_terrain*.py`, `test_sun_and_shade.py`, `test_solar_*.py` | `m2-terrain.json` | Computed and traced; D4 (weak terrain) and D5 (tunnels) undecided. Unused by any rule (D1) | Low under D1 |
| R03 | One declared hourly model, five points, validated ingestion | PARTIAL | `backend/io/open_meteo.py`, `snapshot.py`, `scripts/probe_weather.py`, `scripts/live_check.py` | `test_weather.py`, `test_forecast_freshness.py`, `test_input_integrity.py` | `m2-weather-probe.json`, `m3-stage11-live-check.json` | No scheduled ingestion (`backend/jobs/` is empty) | High |
| R04 | Real coverage, IST date/time selection, partial days, rollover | PARTIAL | `backend/api/boundary.py`, `context.py` | `test_context_build.py`, `test_context_isolation.py` | `m3-stage11-live-check.json` | Backend validation complete; selection UI is M4 | High |
| R05 | Corridor Day Outlook data/API | DEFERRED (E3) | `backend/domain/outlook.py` (internal only) | `test_context_build.py` (outlook test) | `m3-outlook-response-proposal.md` | Response shape unapproved; every kilometre would be `UNKNOWN` | Out of MVP under D1 |
| R06 | Reproducible qualitative exposure rules | DEFERRED (D1, E3) | `backend/domain/c1.py` (evaluator), `config/c1_ruleset.json` (rule-free) | `test_c1_rules.py`, `test_rule_review.py` | `d1-decision-package.md`, `d1-closure-records-report.md` | No defensible thresholds or outcome data | Not achievable now |
| R07 | MapLibre map, distance spans, two aligned strips | NOT STARTED | — | — | — | M4 | High (map, timing strips) |
| R08 | Outbound, stay, reversed return, passage time | COMPLETE | `backend/domain/timing.py`, `trip.py` | `test_engine.py`, `test_prd14_fixture.py` | `m3-genuine-live-trip.json` (hand-checked to the microsecond) | — | High |
| R09 | Initial delays and JRM | MODIFIED UNDER APPROVED EXCEPTION (withheld) | `backend/domain/comparisons.py` | `test_prd14_fixture.py` (fixture only) | — | Meaningful only with exposure rules; withheld under E2 | Deferred |
| R10 | Independent official access, evidence quality, provenance | PARTIAL | `backend/domain/access.py`, `backend/io/records.py`, `scripts/publish_records.py` | `test_official_access.py`, `test_context_isolation.py`, `test_exposure_not_assessed.py` | empty published set `data/evidence/` | No official source connected; LIVE access is always `UNKNOWN` | High (honest "unverified" state) |
| R11 | Backend Decision Trace | COMPLETE | `backend/domain/assess.py` (`_trace`) | `test_engine.py`, `test_stage1_contract.py` | genuine trip response traces | — | Medium |
| R12 | Actual AWS deployment, scheduled ingestion, hosted UI | NOT STARTED (BLOCKED: no authorisation) | `infra/README.md` only | — | — | SAM template, Lambda handlers, Amplify | High for submission |
| R13 | Automated checks, truthful failures, integrated demo | PARTIAL | `backend/api/boundary.py` (errors), test suite | all tests | — | No integrated demo; no handler mapping unexpected errors | High |
| R14 | Reproducible Historical Replay demo and reset | DEFERRED (E3; replay excluded) | `backend/io/replay.py`, `data/replay/` | `test_context_build.py` (private path) | — | Replay stays `CANDIDATE`; acceptance needs approved rules (§6.4) | Out under D1 |
| R15 | Real cloud ingestion status | NOT STARTED | — | — | — | Needs R12 | Medium |
| R16 | Bounded stay comparison, recheck, overrun | MODIFIED UNDER APPROVED EXCEPTION (withheld) | `backend/domain/comparisons.py` | `test_prd14_fixture.py` (fixture only) | — | Needs exposure rules | Deferred |
| A01 | Departure × Stay Matrix (P1) | NOT STARTED | — | — | — | Needs exposure rules to mean anything | Out |
| A06 | Shared analytics panel (P1) | NOT STARTED | — | — | — | Needs R05 or A01 | Out |

### Acceptance tests (PRD §15)

| Test | Status | Where |
|---|---|---|
| T01 | COMPLETE | `test_route_asset.py`, `test_route_coordinates.py` |
| T02 | PARTIAL (D4, D5 open) | `test_sun_and_shade.py`, `test_terrain*.py`, `test_solar_*.py` |
| T03 | COMPLETE for the provider checks; scheduled path not built | `test_weather.py`, `test_input_integrity.py`, `test_forecast_freshness.py` |
| T04 | COMPLETE in the backend; UI part not started | `test_context_build.py`, `test_context_isolation.py` |
| T05 | DEFERRED | outlook calculation test only |
| T06 | DEFERRED for real rules; evaluator boundaries tested with test values | `test_c1_rules.py` |
| T07 | NOT STARTED (UI) | — |
| T08 | COMPLETE | `test_engine.py`, `test_prd14_fixture.py`, genuine trip hand-check |
| T09 | COMPLETE on the fixture only; withheld on real data | `test_prd14_fixture.py` |
| T10 | COMPLETE (logic) | `test_official_access.py` |
| T11 | COMPLETE | `test_engine.py`, `test_stage1_contract.py` |
| T12 | NOT STARTED | — |
| T13 | NOT STARTED (no UI) | — |
| T14 | NOT APPLICABLE (A01 not shipped) | — |
| T15 | PARTIAL: engine alignment tested on the fixture; UI not started | `test_prd14_fixture.py` |
| T16 | COMPLETE on the fixture; withheld on real data | `test_prd14_fixture.py` |
| T17 | DEFERRED (replay excluded) | private-path tests only |
| T18 | NOT STARTED | — |
| T19 | PARTIAL | full suite; clean-checkout check via `scripts/check_package.py` |
| T20 | NOT APPLICABLE (A06 not shipped) | — |
| T21 | PARTIAL: schema/client agreement and request rejection tested; response ordering is a UI concern | `test_contract_and_isolation.py`, `frontend/test/` |

## C. Milestones (PRD §16.2)

| Milestone | Objective | Done | Remaining | Status |
|---|---|---|---|---|
| M0 Audit and contracts | Files, stack, cloud access, enums, contracts, geometry versioning | Contract `ww.v1`, enums, owners, route versioning (`docs/route-versioning.md`) | Proof that AWS resources can be created | PARTIAL |
| M1 Small complete journey | Two-segment test through Python and the contract; 120/105/90 min outcomes | `tests/fixtures/two_segment.py`, golden responses, TS contract test | — | COMPLETE |
| M2 Real data | Pinned OSM, DSM, weather; five points; replay candidate; first scheduled run and health | Route, terrain, weather and replay pinned and checked (`m2-summary.md`) | First scheduled AWS run and live health (owner deferred) | PARTIAL |
| M3 Real engine | Approved rules, C1–C3, coverage, R05, tiers, JRM, R16, traces, genuine trip | C1–C3, coverage, traces, genuine LIVE trip, stage 11 check (`m3-exit-report.md`) | R05, R06, R09, R16, real tier distances, replay | **CLOSED UNDER E3 SCOPE EXCEPTION** |
| M4 Public core | Map, paired strips, comparison, evidence, replay/reset, AWS health, signed-out load | — | Everything; see the MVP plan | NOT STARTED |
| M5 Priority extras | Matrix, Outlook tab | — | Needs exposure rules | NOT STARTED (mostly blocked by D1) |
| M6 Freeze and submit | Test plan, evidence, video, submission | — | Everything | NOT STARTED |

## D. Exceptions

| | E1 Historical calibration | E2 `EXPOSURE_NOT_ASSESSED` release | E3 M3 scope exception |
|---|---|---|---|
| Departs from | M3 instruction against fitting thresholds to storm data | PRD §7.1: a release file must hold rules | PRD §16.2 M3 exit |
| Rationale | Allow evidence-based rules if outcome data appears | Serve timing and official access while exposure is not assessed | Close the engineering milestone without hiding gaps |
| Scope | Winters other than January 2026; January 2026 held out | Rule-free release; exposure withheld; mandatory disclosure | M3 closed with R05, R06, R09, R16, R14, tier distances deferred |
| Restrictions | No tuning to January 2026; closures are not ice measurements | Gate closed until M4's tested disclosure; no unaccepted replay | Not PRD-compliant; nothing reported as met that is not |
| Consequence | No rule resulted: no outcome data exists (D1) | API logic ready, not public | M4 can start |

## E. Technical debt and limitations

- **Science:** no exposure rule; ERA5 wetter than IMD gauges; GFS snowfall
  unlike ERA5's; grid cells sit 244–1,363 m below the road
  ([research report](../research/winter-dataset.md)).
- **Data:** five weather points in 2–3 model cells; temperature not corrected
  for road height (F9); 35 of 242 terrain samples patched; no official road
  source; Open-Meteo free API is non-commercial.
- **API:** no HTTP layer; the not-assessed guard raises a plain error that a
  future handler must turn into an error response; outlook response
  unapproved.
- **Frontend:** only generated types and a disclosure helper exist.
- **Deployment:** no SAM template, Lambda, S3, DynamoDB, Scheduler or Amplify.
- **Testing:** Windows only (no Linux run); terrain rebuild tests need local
  raw tiles; no coverage measurement; pytest 9.0.2 has a known flaw (L12).
- **Repository:** `CLAUDE.md` §8 status is out of date (owner approval needed);
  all 17 existing commits carry an AI co-author trailer (owner decision: remove
  them locally, with a backup, before the first push).

## F. Gaps blocking later milestones

- **M4:** HTTP API layer (FastAPI locally, Lambda handler), React/Vite app,
  MapLibre map with a tile source (provider undecided, §4.1), the disclosure
  shown prominently, then the owner opening the gate.
- **M5:** blocked by D1 except purely timing-based views.
- **M6:** AWS authorisation and deployment (R12, R15), demo video, Linux run,
  clean-checkout validation, owner decision on submitting with exposure not
  assessed.
