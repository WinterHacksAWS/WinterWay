# Task ledger

Written only by the orchestrator. Status: todo, active, review, done, blocked.
Source: `docs/NEXT_STEPS.md` (order) and `docs/CHECKS_AND_AUDITS.md` (checks). Prepared 19 December 2026, about 15:45 IST. **Feature freeze: 19 December, 18:00 IST.** Owner approved starting TA, T5a, T5b and TB at about 15:50 IST.

## Owner actions

"D n" is decision n in NEXT_STEPS. Record each answer in `docs/decisions.md`.

| ID | Action | Blocks |
|---|---|---|
| O0 | Commit the framework and PRD, then get them onto `main` | Parallel worktrees, S1 (check 5.2) |
| D1 | AWS account, budget alert, permission to deploy with the schedule off | S1 and every later AWS step |
| D2 | One real forecast fetch on AWS | S2 |
| D3 | Amplify hosting with access to the repository | S3 |
| D4 | Open the release gate | S4 |
| D5 | Turn on the 3-hourly schedule | S6 |
| D6 | Submit with exposure not assessed | S7 |
| D7 | Repository licence | S7 (check 9.8) |
| D8 | New forecast for the local website | Fallback video, check 3.7 |
| D9 | Protect `main` | Nothing |
| D10 | Done, 19 Dec: `CLAUDE.md` §8 approved and replaced | nothing |
| T5-A | Done, 19 Dec: owner chose `lambda_entry.py` | nothing |
| DOCKER | Done, 19 Dec: Docker Desktop started | nothing |

**Owner direction, 19 Dec about 16:00 IST:** build end to end first; no deployment now. S1 to S6 are deferred, along with D1 to D5 and D9.

## Tasks

| ID | Owner | Depends on | Status | Files | Tests / checks | Blockers |
|---|---|---|---|---|---|---|
| TA | data-ops | none | done | none expected (build output only); `infra/` if a check fails | 5.3 to 5.6 Pass, rebuilt after all changes (16:25). `ok`, boto3 1.43.127 | None. 5.2 still needs a clean tree on `main` (O0) |
| T5a | data-ops | T5-A | done | `backend/api/lambda_entry.py`, `infra/template.yaml`, `tests/test_api_lambda.py`, `tests/test_infra_template.py` | Verified 16:07: 2123 passed, 0 skipped; package check ok. IAM read unproven until AWS | Older AWS handoff docs still say the API reads the pointer only |
| T5b | frontend | T5a | done | `frontend/src/Result.tsx`, its component test | Verified 16:11: npm test (9 + 27), e2e 32 passed, 2 skipped | Ship with T5a. Outdated docs updated by orchestrator |
| T6 | frontend | T5b | done | `frontend/src/Result.tsx`, its component test | Verified by TB2 in a real browser; final run e2e 32 passed, 2 skipped | No screen reader used |
| TB | qa | none (rerun after T5) | done | none (report only) | 27 Pass, 1 Fail (4.3), 8 Not run: `docs/evidence/tb-audit-results.md`. Repeat 2 to 4 and 7 after T5 | Runs in a throwaway clone. 4.1, 4.2, 4.4, 4.9 need people. 3.7 needs D8. 7.3 needs approval. 7.8 is the owner's |
| TB2 | qa | T6 | done | none (report only) | All requested checks pass: `docs/evidence/tb-audit-results.md` | None blocking |
| TC | owner or team | none | todo (optional) | none | section 8 | Needs real phones. First to drop |
| S1 | data-ops | TA, O0, D1 | deferred | none | 5.1 to 5.10; 6.1 to 6.5, 6.7, 6.8 | D1, O0 |
| S2 | data-ops | S1, D2 | deferred | none | 6.9 to 6.14 (6.14's website part after S4) | D2 |
| S3 | data-ops | S1, D3 | deferred | stack parameter `AllowedOrigins` | public page shows "not open yet" | D3 |
| S4 | owner; qa for tests | S1, S2, S3, D4 | deferred | `config/release_gates.json` (owner), the gate tests listed in NEXT_STEPS step 4, `docs/decisions.md` | 1.1 to 1.6, 6.3, 6.6; redeploy | D4 |
| S5 | qa | S4 | deferred | none | sections 2, 4, 6 on the public address | S4 |
| S6 | data-ops | S5, D5, T5 deployed | deferred | stack parameter `ScheduleState` | 6.15 to 6.17 | D5 |
| S7 | orchestrator; owner submits | S5 (S6 unless dropped), D6, D7 | deferred | `docs/SUBMISSION.md`, `LICENSE` | section 9 | D6, D7 |

## If time runs out (from NEXT_STEPS)
Drop TC first, then S6 with T5. Keep S1 to S4, the checks and the video. If AWS is not approved or working by Sunday midday: D8, record locally, and say it is not deployed.

## Final state, 19 Dec about 16:30
Local scope done and verified; 2,123 Python tests, 0 skipped. Handoff: `docs/evidence/local-build-handoff.md`. **The project is not complete against the PRD.** Waiting on the owner: O0 (commit), D8 (forecast), human checks, `CLAUDE.md` §8 line on live health.

## Milestone M-A: close unblocked PRD gaps (owner instruction, 19 Dec about 16:30). Implementation by 17:30
Reasons: `docs/evidence/engineering-decisions-19dec.md`.

| ID | Owner | Depends on | Status | Files | Tests / checks | Blockers |
|---|---|---|---|---|---|---|
| T7 | frontend | none | done | `frontend/src/`, `frontend/test/`, `frontend/e2e/` | Agent: npm test (9 + 34), e2e 34 passed, 2 skipped. In TB3 | TB3 pass; two defects moved to T11 |
| T8 | data-ops | none | done | `backend/jobs/ingest.py`, `backend/api/lambda_entry.py`, their tests | Agent: 2133 passed, 0 skipped; 5.3 to 5.6 pass. In TB3 | TB3 pass; identical-content republish race left, recorded |
| TB3 | qa | T7, T8 | done | none (report only) | Pass except one failed map tile; 2119 passed, 14 skipped in clone; e2e 34 passed, 2 skipped | |
| T9 | frontend | T7 | done | `frontend/src/`, `frontend/e2e/site.spec.ts` | Verified by TB4 | e2e waits for TB3 to free the ports |
| T10 | data-ops | T8 | done | `infra/template.yaml`, `tests/test_infra_template.py`, one line in `infra/README.md` | Template tests 31 passed; validate and build ok; 76 Lambda tests (agent) | Never fired on AWS; empty topic notifies nobody |
| T11 | frontend | TB3 | done | `frontend/` | Verified by TB4 | with T9 e2e run |

**Owner, 19 Dec about 17:35:** work is not limited by time; the 18:00 freeze does not restrict this work. PRD and NEXT_STEPS completion comes before partial items. Deployment and replay are not yet approved.

## Milestone M-B: no-approval roadmap tasks (owner instruction, 19 Dec about 18:18)
| ID | Owner | Depends on | Status | Files | Tests / checks | Blockers |
|---|---|---|---|---|---|---|
| F01 | qa | none | done | none | Kept. 0 value mismatches; 3 defects sent to frontend | |
| E02,E04,E05,E08,E06,E07-web,E03 | frontend | in that order | done | `frontend/` | QA5 checked; its four defects fixed (T13) | e2e after F01 frees ports. E03 is website-only: no contract or backend change |
| E11,E13,E15,E07-infra | data-ops | none | done | `backend/io/open_meteo.py`, `tests/test_weather.py`, `amplify.yml`, `infra/`, `tests/test_infra_template.py` | pytest 2146, 0 skipped; validate, build, bundle and Linux import ok | 429 wording may not reach a cross-origin browser (CORS on gateway errors needs an owner decision) |
| E10 | qa | F01 | done | none (report) | `docs/evidence/e10-sensitivity-and-timing.md` | Precipitation sensitivity untested (all zero) |
| E16 | orchestrator | all above | done | `docs/` | Statuses updated; screenshots regenerated and looked at; submission draft text not rewritten | |
| RV1 | architecture-reviewer | M-B | done | none (read-only) | No critical or high; two low mandatory findings, sent to frontend (T14) | |
| QA5 | qa | M-B | done | none (report) | Defects fixed (T13). Clean-copy regression (T19) still needs a commit | |
| P1 | data-ops | current test run | done | `backend/api/lambda_entry.py`, `tests/test_api_lambda.py` | pytest 2164, 0 skipped; rebuilt; assessment 218 KB to 19 KB | Base64 reply unproven on HTTP API |
| T13 | frontend | QA5 | done | `frontend/` | npm 9 + 54; e2e 42 passed, 2 skipped. Data-changed position tested for order only | |
| T14 | frontend | RV1 | done | `frontend/src/`, tests | npm 9 + 57; e2e 42 passed, 2 skipped | |

## 19 Dec about 18:50
All no-approval roadmap tasks are done. Waiting on the owner: O0 commit (then T19 and CI), approvals for scope items, forecast fetch, AWS.

## 19 Dec 20:00
S22 done by orchestrator (server logs a missing trace). Pytest 2165 passed, 0 skipped, after rebuild.


## Any Route (E6), branch `ww/any-route`, overnight run of 20 December 2026

Plan: `docs/ANY_ROUTE_PLAN.md`. Run rules: `docs/ANY_ROUTE_OVERNIGHT.md`. Decisions: `docs/evidence/any-route-run-log.md`.
The LLM never commits. Status: todo, active, done, blocked, human (needs a person).

| ID | Role | Needs | Status | Files | Tests / checks | Notes |
|---|---|---|---|---|---|---|
| AP-01 | orchestrator | none | done | `docs/decisions.md`, `docs/NEXT_STEPS.md`, `docs/CHECKS_AND_AUDITS.md`, `README.md`, this ledger | 1.1 to 1.4 baseline | E6 pasted word for word |
| AP-02 | qa | AP-01 | done | `tests/test_pilot_unchanged.py`, `tests/fixtures/pilot/` | AT-01 | |
| AP-03 | backend | AP-02 | done | `backend/io/area_asset.py`, `config/areas.json`, `pyproject.toml`, `scripts/check_package.py`, `.gitattributes`, tests | AT-22 | |
| AP-04 | data-ops | AP-03 | done | `scripts/fetch_area.py`, `scripts/area_roads.py`, tests | AT-06, AT-22 | |
| AP-05 | data-ops | AP-04 | done | `scripts/area_terrain.py`, `scripts/terrain.py`, tests | AT-13 | |
| AP-06 | data-ops | AP-04 | done | `scripts/area_places.py`, tests | AT-02 | |
| AP-07 | data-ops | AP-05, AP-06 | done | `scripts/build_area.py`, `data/areas/`, `frontend/public/areas/`, tests | AT-22 | |
| AP-08 | qa + person | AP-07, AP-09 | done, person's sign-off left | `scripts/crosscheck_area.py`, `docs/evidence/area-himachal-roads.md` | 20 trips | A person must sign |
| AP-09 | backend | AP-03 | done | `backend/domain/road_search.py`, tests | AT-06, AT-07 | |
| AP-10 | backend | AP-09 | done | `backend/io/area_route.py`, tests | AT-08 to AT-12 | |
| AP-11 | backend, frontend | AP-02 | done | `contracts/ww.v1.schema.json`, generated types, tests | AP-02 answers valid | |
| AP-12 | backend | AP-10, AP-11 | done | `backend/api/*`, `config/release_gates.json`, `scripts/local_api.py`, tests | AT-04, 05, 07, 11, 14, 19, 20, 21 | |
| AP-13 | backend | AP-10 | done | `backend/io/records.py`, `scripts/publish_records.py`, tests | AT-16 | |
| AP-14 | data-ops | AP-03 | done | `backend/jobs/area_*.py`, `backend/io/aws_store.py`, tests | AT-14, AT-15 | No real fetch; `tests/test_area_ingest.py` 13 passed |
| AP-15 | data-ops | AP-12, AP-14 | done | `backend/api/lambda_entry.py`, `infra/`, `scripts/build_lambda.py`, tests | template tests | Deployed nowhere; `sam validate --lint` valid; template, bundle and Lambda tests pass |
| AP-16 | frontend | AP-11 | done | `frontend/src/api.ts`, `useTrip.ts`, `navigation.ts`, `Problem.tsx`, `App.tsx`, tests | PRD section 10 | Every case shows its message, no old times (`test/places.test.tsx`) |
| AP-17 | frontend | AP-16 | done | `PlanFields.tsx`, `PlaceField.tsx`, `places.ts`, `PickMap.tsx`, `RouteSummary.tsx`, `places.css`, tests | AT-02 to 05, 09, 18 | Browser tests pass on desktop and phone sizes |
| AP-18 | frontend | AP-16 | done | `Stretch.tsx`, `Compare.tsx`, `Why.tsx`, `Strips.tsx`, `RoadMap.tsx`, `Reading.tsx`, `Journey.tsx` | AT-17 | Home page text waits for the gate |
| AP-19 | qa | AP-12, AP-17, AP-18 | done, person's check left | `frontend/e2e/any-route.spec.ts`, `tests/e2e_server.py` | browser tests | 22 passed; a real phone and a screen reader need a person |
| AP-20 | data-ops | AP-07, AP-15 | done here, container run left | `scripts/measure_api.py`, `docs/evidence/area-performance.md`, `infra/template.yaml` | PRD section 11 | Every target has a number from this computer; the Lambda container run needs Docker and the image download (a person) |
| AP-21 | architecture-reviewer | all | done | none | review | Two reviews: 13 findings, then 6 more; all fixed or kept with a reason (run log 48 to 67) |
| AP-22 | owner + data-ops | AP-21 | human | none | plan section 8 | Each step needs the owner's yes |
| AP-23 | orchestrator | AP-22 | pre-release part done | `README.md`, `docs/API_REFERENCE.md`, `docs/NEXT_STEPS.md`, `docs/CHECKS_AND_AUDITS.md` section 11 | | Says "built, not live"; the after-release part waits for AP-22 |
