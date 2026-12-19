# WinterWay: end-to-end project status

19 December 2026, evening IST. Against [Master PRD 3.0](../WinterWay_Master_Project_Context_PRD.md) (SHA-256 `95dd9771...4f90`, unchanged). Companions: [roadmap](END_TO_END_COMPLETION_ROADMAP.md), [owner decisions](OWNER_DECISIONS_REQUIRED.md).

**WinterWay is not complete, not deployed and not released.** It works on one computer, shows trip times and road access, and grades no exposure.

## Update, 19 December about 18:50 IST (read this first)

The no-approval tasks have since been built, checked by `qa` and a read-only review, and their findings fixed. Sections 2 to 7 below describe the state **before** that work.

**Final run on the current files:** 2,164 Python tests (none skipped), 9 contract and 57 component tests, 42 browser tests (2 skipped), production build, package check and `npm audit` all passed. SAM validate, build, bundle checks and Linux import passed after the last backend change. Protected files unchanged; release gate closed. Still uncommitted and never run on AWS.

**Status changes:** S08 (reload is announced, stale forecast explained), S13 (map colour per leg), S16 and T04 (hours, part days, times outside the forecast flagged and refused by the server) are now COMPLETE.

| Now | Complete | Partial | Blocked | Deferred | Not started | N/A |
|---|---|---|---|---|---|---|
| 72 items | 25 | 27 | 9 | 6 | 3 | 2 |
| Share of 70 applicable | 36% | 39% | 13% | 9% | 4% | |

The 16 product requirements are unchanged: 3 complete, 8 partial, 5 blocked or deferred.

**S22 is also COMPLETE** (20:00: the server logs a missing trace; 2,165 Python tests passed).

**Still partial although work was done:** S04 (warnings now shown; grades need D1), S23 (`amplify.yml` added, never run by Amplify; assets stay in the Lambda by decision 11), S29 (rate-limit wording exists, but a cross-origin browser will probably see a network error instead), S32 (sensitivity and local timings recorded; no user test or cloud figures).

**Section 7 departures now fixed:** 2, 3, 5, 6 and 7, and the planner and rate-limit points of 8. **Still open:** bundled assets, the server default trip, context nulls without reasons, field-name mapping, scheduler resource type.

## 1. Repository state
- Branch `chore/agent-framework`; `HEAD`, `main` and `origin/main` (local ref, not fetched) are `81a8090`.
- **Nothing since then is committed**: 27 modified files and about a dozen new paths, including the PRD, `.claude/` and `frontend/src/Compare.tsx`.
- `config/`, `contracts/`, `data/` unchanged. Rules file SHA-256 begins `1fc94066`. Release gate closed (both flags `false`).
- Stored forecast fetched 18 December 15:25 UTC: stale; covers departures until 20 December 20:30 IST. Official record set: 0 records. No licence file. No `amplify.yml`.

## 2. Verification

Run on the current files for this report:

| Check | Result |
|---|---|
| `pytest` | 2,135 passed, none skipped |
| `scripts.check_package` | Passed |
| `npm test` | 9 contract and 37 component tests passed |
| `npm run test:e2e` (Edge) | 42 passed, 2 skipped (screenshot script) |
| `npm audit` (frontend) | 0 vulnerabilities |

SAM validate, build, bundle checks and Linux import passed earlier today, before later frontend-only edits.

**Second review:** a read-only agent checked the unnumbered PRD clauses against the code and named files and tests for what it judged met. It ran no tests and did not read the terrain calculation, access internals or data checksums. I confirmed its main new findings (unused warnings and segment pairs, bundled assets, silent reload, no rate-limit handling).

**Not run at all:** anything on AWS, GitHub CI on this work, real phones, Firefox, Safari, screen reader, user testing, a fresh forecast.

## 3. Method and counts
One line each for the PRD's requirements `R01–R16`, its tests `T01–T21`, and 35 clauses without a PRD number, numbered `S01–S35` here. The grouping of the S clauses is mine, so another reviewer could count differently.

- **COMPLETE:** implemented and verified locally. It does not mean proven in production.
- **PARTIAL:** something missing or unverified. **BLOCKED:** needs road-outcome evidence (D1). **DEFERRED:** postponed by a recorded decision. **NOT STARTED.** **N/A:** tests for features not shipped.

| Set | Total | Complete | Partial | Blocked | Deferred | Not started | N/A |
|---|---|---|---|---|---|---|---|
| R | 16 | 3 | 8 | 3 | 2 | 0 | 0 |
| T | 21 | 6 | 7 | 3 | 2 | 1 | 2 |
| S | 35 | 11 | 17 | 3 | 2 | 2 | 0 |
| **All** | **72** | **20** | **32** | **9** | **6** | **3** | **2** |
| **Share of 70 applicable** | | **29%** | **46%** | **13%** | **9%** | **4%** | |

**Product requirements alone (16): 19% complete, 50% partial, 31% blocked or deferred.** Counts are unweighted and say nothing about effort. No separate implementation-progress percentage is given, because nothing measures it.

## 4. Requirements

| ID | Demands | Status | Exists (evidence) | Missing and remaining work | Blocker; approval |
|---|---|---|---|---|---|
| R01 | Validated road geometry, waypoints, distance | COMPLETE | `route_asset.py`; T01 tests | Nothing (route starts in Shimla city by decision) | — |
| R02 | GLO-30 elevation and shade | PARTIAL | `terrain_asset.py`, `shade.py`; terrain tests | Weak-terrain and tunnel rules | D4, D5; Q9 |
| R03 | One model, five points, validated ingestion | PARTIAL | `open_meteo.py`, `ingest.py`; tests with stand-ins | A real scheduled run | AWS; Q11, Q12 |
| R04 | Real coverage, IST selection, partial days | PARTIAL | `boundary.py`, planner; T04 tests | Screen: available hours, partial days, disabled past times (E05); fresh rolling data | Engineering; AWS |
| R05 | Day outlook data and API | DEFERRED | `outlook.py` | Response format, route, screen | E3; Q4 |
| R06 | Reproducible exposure rules | BLOCKED | `c1.py`, rule-free release | All thresholds | D1; Q8 |
| R07 | Map, distance spans, aligned strips | PARTIAL | `RoadMap.tsx`, horizontal strips | Tier spans; map colour per leg (E04) | D1; engineering |
| R08 | Outbound, stay, return timing | COMPLETE | `timing.py`; §14 fixture | Nothing | — |
| R09 | Delays and Journey Resilience Margin | BLOCKED | `comparisons.py`; fixture tests | Real margins; no screen | D1, E2; Q5, Q8 |
| R10 | Official access, quality, provenance | PARTIAL | `access.py`; access tests | An official source | External |
| R11 | Backend decision trace | COMPLETE | `assess.py`; reproducibility tests | Nothing (screen detail is S22) | — |
| R12 | AWS deployment, schedule, hosted UI | PARTIAL | template, Lambdas; local build | Deploy, host, run | AWS; Q11–Q15 |
| R13 | Checks, truthful failures, demo | PARTIAL | test suites, error states | Warnings and refresh notices (E02, E03, E07); hosted demo | Engineering; AWS |
| R14 | One-click replay and reset | DEFERRED | stored data, private path | Acceptance, API, screen | E2, E3; Q3 |
| R15 | Real cloud ingestion status | PARTIAL | served by the Lambda API; tests | A real run; timestamps on degraded and stale (E08) | AWS |
| R16 | Stay comparison and overrun | BLOCKED | `comparisons.py`; fixture tests | Real suggestion; no screen | D1, E2; Q8 |

## 5. Acceptance tests

| Test | Covers | Status | Missing |
|---|---|---|---|
| T01 | Route | COMPLETE | — |
| T02 | Sun and terrain | PARTIAL | D4, D5 |
| T03 | Provider, units, gaps | COMPLETE | — |
| T04 | Dates, past departure, overflow | PARTIAL | Past times are refused by the server but not disabled on screen |
| T05 | Outlook | DEFERRED | R05 |
| T06 | Rules at cutoffs | BLOCKED | Real rules |
| T07 | Strips and tier metres | PARTIAL | Tier metres |
| T08 | Timing | COMPLETE | — |
| T09 | Delays and margin | BLOCKED | Fixture only |
| T10 | Access logic | COMPLETE | — |
| T11 | Trace | COMPLETE | — |
| T12 | Deployed end to end | NOT STARTED | Deployment |
| T13 | Cold LIVE flow | PARTIAL | Delays, hosted run, real phone |
| T14 | Matrix, if shipped | N/A | — |
| T15 | Same-stretch differences | PARTIAL | Comparison not QA-checked; no rule differences |
| T16 | Stay comparison | BLOCKED | Fixture only |
| T17 | Replay | DEFERRED | R14 |
| T18 | Real ingestion run | PARTIAL | Stand-ins only |
| T19 | Regression, clean checkout | PARTIAL | Clean-checkout run of committed work |
| T20 | Analytics panel, if shipped | N/A | — |
| T21 | Contract and forged input | COMPLETE | For the two operations built |

## 6. Other PRD clauses

**Complete (11):** S01 first-screen data (§2.1); S03 planning inputs and shown pace; S09 fixture and mode isolation (§3.1); S11 route asset (§5.1); S14 one batch weather request (§6.1); S15 time alignment (§6.2); S18 verdict order (§8.2); S19 pure evaluation (§8.6); S21 independent access fields (§9.1); S31 worked fixture (§14); S34 decision log and handoff (§18, checked by me only).

| ID | Clause | Status | Missing | Blocker | Task |
|---|---|---|---|---|---|
| S02 | Prominent replay action (§2.1) | DEFERRED | The action | Q3 | E17 |
| S04 | Headline and all warnings (§2.1.3, §13) | PARTIAL | **Response warnings are never shown**; no "assessment incomplete" headline for an unresolved restriction; tiers | Engineering; D1 | E02 |
| S05 | Shorter-stay preview, use, restore | BLOCKED | All, including the minimum-stay input | D1 | E20 |
| S06 | Delays, matrix, outlook in one context | PARTIAL | Controls | D1, E3 | E19 |
| S07 | Historical mode and reset | DEFERRED | All | Q3 | E17 |
| S08 | One pinned context and refresh (§3, §3.1) | PARTIAL | **The page reloads on a changed context without saying so**; old results not marked; no refresh reason when weather turns stale | Engineering | E03 |
| S10 | Preflight register (§4.1) | PARTIAL | Rules, replay, cloud and cost rows | D1, AWS | — |
| S12 | Tier distances and new-on-return (§5.3) | BLOCKED | All | D1 | E20 |
| S13 | Strips and map per leg (§5.3) | PARTIAL | Map merges both legs into one access colour | Engineering | E04 |
| S16 | Coverage shown to the user (§6.3) | PARTIAL | Hours, partial days, earliest departure, disabled times | Engineering | E05 |
| S17 | Tiers and rule table (§7) | BLOCKED | All | D1 | E20 |
| S20 | Matrix (§8.7, A01, P1) | NOT STARTED | All | Q6 | E22 |
| S22 | Explain the difference (§9.2, §13) | PARTIAL | Comparison not QA-checked; omitted rules, missing inputs, access change and forecast-cell limits not shown; missing trace not logged | Engineering | E01, E06 |
| S23 | AWS components (§3, §10) | PARTIAL | No Amplify setup. Route, terrain, replay and evidence are **bundled in the Lambda, not in S3**; plain `AWS::Scheduler::Schedule` instead of SAM `ScheduleV2` | AWS; Q26 | E12, E13 |
| S24 | Two-step publication (§10.1) | PARTIAL | Proof on AWS; degraded and stale messages lack the last success time | AWS; engineering | E08 |
| S25 | Status and run proof (§10.2) | PARTIAL | Matched real run | AWS | D06 |
| S26 | Guardrails (§10.3) | PARTIAL | IAM and throttles unproven; no measurements | AWS | D05 |
| S27 | Four operations and default trip (§11.1) | PARTIAL | `/v1/outlook`, `/v1/matrix`; server default trip | Q4, Q6, Q26 | E09 |
| S28 | Data shapes (§11.2) | PARTIAL | Two context nulls have no reason; plan field names differ with no written mapping | Contract owner; Q26 | E09 |
| S29 | Failure states (§11.3) | PARTIAL | **No rate-limit retry guidance** | Engineering | E07 |
| S30 | Wording, mobile, accessibility (§13) | PARTIAL | Real phones, screen reader | People | H01 |
| S32 | Engineering evidence (§15.1) | PARTIAL | No sensitivity run, cloud latency or cost, user test | Engineering, AWS, people | E10, H03 |
| S33 | Submission (§17) | PARTIAL | Video, licence, form, AWS proof | Owner | Stage 9 |
| S35 | Analytics panel (A06, P1) | NOT STARTED | All | Q6 | E22 |

S06 and S10 have no single task: they close with E19/E20 and the AWS stages.

## 7. Departures not recorded in `decisions.md`
1. Assets bundled in the Lambda instead of S3 (only "Owner to confirm" in an AWS handoff).
2. The website reloads on `CONTEXT_CHANGED` without telling the user.
3. No refresh reason when live weather turns stale.
4. No server default trip.
5. One merged map colour instead of one per leg.
6. Response warnings not rendered.
7. A missing trace is not logged; degraded and stale messages lack timestamps.
8. Planner does not show hours or partial days; no rate-limit wording; context nulls without reasons; field names unmapped; snowfall always requested; scheduler resource type.

Each should be fixed (roadmap E02 to E12) or accepted by the owner (Q26).

## 8. Other defects and limits
- A killed forecast update shows as fine for up to 15 minutes; a publish of identical content during a request can show a newer time.
- The failure alarm notifies nobody without an SNS topic and misses runs that never start or time out.
- Temperatures are not corrected for road height (F9). Indirect packages unpinned; no Python lint or types.
- Stored screenshots show the old layout. Permission rules do not stop script writes to protected files.

## 9. Dependencies
| Kind | Items |
|---|---|
| Owner | 26 decisions or actions |
| Scientific | Road-outcome records before any threshold (R06, R09, R16, tiers) |
| External | Open-Meteo; OpenFreeMap (no uptime promise); no public official road-status source |
| AWS | Account, permissions, budget, deployment, Amplify access |
| Engineering | E01 to E16 |
| People | Phones, browsers, screen reader, five users |
| Release | Gate, schedule, licence, submission |

**D1, E2 and E3** are explained at the top of the decisions document.
