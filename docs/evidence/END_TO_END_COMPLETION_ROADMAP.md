# WinterWay: end-to-end completion roadmap

19 December 2026. Status detail: [END_TO_END_PROJECT_STATUS.md](END_TO_END_PROJECT_STATUS.md). Decisions (Q numbers): [OWNER_DECISIONS_REQUIRED.md](OWNER_DECISIONS_REQUIRED.md). **Nothing below is approved by being listed.**

Agents: `backend`, `frontend`, `data-ops`, `qa`, `architecture-reviewer`; `orchestrator` coordinates. "Owner" means only you. **Parallel** names what it can run beside. Every code task ends with the relevant checks of `CHECKS_AND_AUDITS.md` section 1.

**Update, 19 December about 18:50:** F01, E02 to E08, E10, E11, E13, E15, E16 and reply compression are **done and checked** (uncommitted). E12 is decided: keep as is (engineering decision 11). The next step on the critical path is F02, your commit.

## Stage 0: already done
| ID | Delivered | Verified by |
|---|---|---|
| M1, M3 (before today) | Engine, contract, official access, traces; M3 closed under E3 | Tests; `m3-exit-report.md` |
| Before today | HTTP API, website, ingestion and Lambda code, SAM template, CI (teammates) | Tests |
| Framework | Six agents, three skills, permission rules, ledger | Sandbox tests |
| TA | Local SAM build and Linux import | Checks 5.3 to 5.6 |
| T5a, T5b, T8 | Real update status and its wording, three edge-case fixes | `qa` |
| T6, T7, T9, T11 | Keyboard focus, horizontal strips, map message, past days, outside-forecast warning, small-phone notice | `qa` |
| T10 | Failed-update alarm | Template tests |
| TB to TB4 | Audit and revalidation | `tb-audit-results.md` |
| T12 | Going-versus-return comparison | Tests only; **not yet QA-checked** |

## Stage 1: secure the work
| ID | Task | Deliverable | Agent | Depends | Accept when | Verify | Parallel | Owner |
|---|---|---|---|---|---|---|---|---|
| F01 | QA the comparison, or remove it | Verdict on T12 | qa | Q2 | T15 parts met, no verdict wording | browser check | E02–E16 | Decide |
| F02 | Commit, pull request, merge to `main` | Clean `main` | owner | F01, Q1 | CI green, five jobs | check 1.7 | — | **Yes** |

## Stage 2: remaining features and fixes (no approval needed)
| ID | Task (PRD) | Agent | Depends | Accept when | Verify | Parallel |
|---|---|---|---|---|---|---|
| E02 | Show response warnings; "Assessment incomplete" headline (§2.1.3, §13) | frontend | — | Every warning code has wording; access and exposure stay separate | component, browser | backend, data-ops |
| E03 | Announce a reload, mark earlier results, refresh reason when stale (§3.1) | backend + frontend | — | No silent replacement; tests for both | pytest, browser | data-ops; not E02 (shared files) |
| E04 | Map colour follows the chosen leg (§5.3) | frontend | — | Each leg shows its own access; remove the merge | browser | backend |
| E05 | Planner: available hours, partial days, past times disabled (§6.3, T04) | frontend | — | T04 met on screen | component, browser | backend |
| E06 | Show omitted rules, missing inputs, access change, forecast-cell limit; log a missing trace (§9.2) | frontend | F01 | All from backend fields | component | backend |
| E07 | Rate-limit retry wording; CORS on gateway errors (§11.3) | frontend + data-ops | — | 429 gives clear guidance | tests; D05 | backend |
| E08 | Last success time in degraded and stale messages (§10.1) | frontend | — | All four states tested | component | backend |
| E10 | Sensitivity run and local timing measurements (§15.1) | qa | — | Recorded with method; nothing tuned | report review | all |
| E11 | Drop snowfall from a request where unsupported (§6.1) | backend | — | Test with an unsupporting model | pytest | all |
| E13 | Amplify build specification (§10) | data-ops | — | `amplify.yml` builds locally | `npm run build` | frontend |
| E15 | Alarm for runs that never start or time out (§10) | data-ops | — | Template tests; `sam validate` | tests | frontend |
| E16 | New screenshots, submission draft, test report, AWS docs | orchestrator | E02–E08 | Each claim has proof | check 9.1 | — |

Frontend tasks E02, E04, E05, E06 and E08 share `Result.tsx`: run them one at a time.

## Stage 3: items needing approval first
| ID | Task | Approval | Agent | Accept when |
|---|---|---|---|---|
| E09 | Default trip, null reasons, plan field mapping (§11.1, §11.2) | Contract owner, Q26 | backend | Schema and types agree |
| E12 | Move assets to S3 and use `ScheduleV2`, or record both as departures (§10) | Q26 | data-ops | Change built, or decision recorded |
| E14 | Pin indirect packages; add Python lint | New dependencies | data-ops | CI passes |
| E17 | Historical replay: acceptance, API, screen, reset (R14, T17) | Q3 | backend + frontend + qa | T17 passes; every grade "not assessed" |
| E18 | Day outlook (R05, T05) | Q4 | backend + frontend | T05 passes |
| E19 | Delay timings without margin (part of R09) | Q5 | backend + frontend | No margin shown |
| E22 | Matrix and panel (A01, A06) | Q6 (suggested: drop) | — | — |

## Stage 4: scientific and data validation (blocked)
| ID | Task | Depends | Accept when |
|---|---|---|---|
| V01 | Obtain official daily NH-5 road status for several winters, with open days | Q8; outside source | Provenance and gaps recorded |
| V02 | Calibrate and validate on non-held-out winters; freeze; test on January 2026 | V01 | Protocol followed |
| V03 | Decide D4, D5, F9 | Q9 | Recorded |
| E20 | Approve rules; then tier distances, JRM, stay comparison and their screens (R06, R09, R16) | V02, V03, owner approval | T06, T09, T16 on real data |
| E21 | Official access feed adapter (R10) | A verifiable permitted source | Notices tested with real records |

## Stage 5: integration and full testing
| ID | Task | Agent | Depends | Accept when | Owner |
|---|---|---|---|---|---|
| I01 | Full regression on a clean checkout of merged `main` (T19) | qa | F02 and any stage 2, 3 work | Checks 1.1 to 1.7 | No |
| I02 | Fresh forecast locally; weather values match source (check 3.7) | qa | Q18 | Pass | **Approve fetch** |
| H01 | Real Android and iPhone; Firefox and Safari (4.1, 4.2) | people | I01 | Recorded | Arrange |
| H02 | Screen reader (4.4) | people | I01 | Notice read before times | Arrange |
| H03 | Five new users (4.9, PRD §1) | people | I01 | Results recorded, none says road is open | **Yes** |
| I03 | Architecture and security review; `pip-audit` | architecture-reviewer, qa | I01 | No mandatory findings | Q21 |

## Stage 6: infrastructure readiness
| ID | Task | Agent | Depends | Accept when | Owner |
|---|---|---|---|---|---|
| D01 | AWS account, deploy role, budget alert | owner | Q11 | Checks 5.7, 5.8 | **Yes** |
| D02 | Rebuild and validate; review change set | data-ops | F02, D01 | Checks 5.1 to 5.6, 5.9, 5.10 | Review |

## Stage 7: AWS deployment
| ID | Task | Agent | Depends | Accept when | Owner |
|---|---|---|---|---|---|
| D03 | Deploy, schedule `DISABLED` | data-ops | D02 | Public context answers `RULES_NOT_PUBLISHABLE` | **Approve** |
| D04 | One real forecast fetch | data-ops | D03, Q12 | `PUBLISHED`; duplicate is a no-op | **Approve** |
| D05 | Infrastructure checks, throttling, cold start, cost | qa | D04 | Checks 6.1 to 6.13 | No |
| D06 | Amplify hosting and CORS origin | data-ops | D03, E13, Q13 | Signed-out page loads | **Approve** |

## Stage 8: production verification and public release
| ID | Task | Agent | Depends | Accept when | Owner |
|---|---|---|---|---|---|
| P01 | Open the release gate by pull request; keep closed-gate tests | owner + qa | D04–D06, Q14 | Public trip, notice first | **Yes** |
| P02 | Honesty and website checks on the public address (2, 4, 6) | qa | P01 | All pass or explained | No |
| P03 | Enable schedule; observe one unattended run; match snapshot across log, table and page | data-ops | P02, Q15 | Checks 6.14 to 6.17 (T18, R15) | **Approve** |

## Stage 9: submission and release
| ID | Task | Depends | Accept when | Owner |
|---|---|---|---|---|
| R1 | Licence; protect `main` | Q19, Q20 | Visible on GitHub | **Yes** |
| R2 | Record video under three minutes, within 7 hours of a fetch | P03 (or I02 for a local video) | Checks 9.3 to 9.5 | **Yes** |
| R3 | Open site, video and repository signed out; final write-up | R2 | Checks 9.1, 9.2, 9.6 to 9.8 | Review |
| R4 | Submit once; keep receipt | R3, Q23 | Receipt saved | **Only you** |

## Stage 10: handoff and after the event
| ID | Task | Accept when |
|---|---|---|
| C1 | Final handoff: state, runbook, open items | Another team can run and deploy it |
| C2 | Disable schedule; keep or delete stack (Q17) | No unintended cost |

## Summary
**Critical path to a public release:** F01 → F02 → D01 → D02 → D03 → D04 → D06 → P01 → P02 → P03 → R2 → R3 → R4. It depends mostly on your approvals. Stage 2 does not block it but should precede the final checks and video.

**Parallel now:** frontend (E02, then E04, E05, E08), backend (E11, E03 server part), data-ops (E13, E15, E07), qa (E10, F01).

**Engineering tasks remaining:** 12 need no approval (E02–E08, E10, E11, E13, E15, E16); 3 need approval (E09, E12, E14); 4 are optional features (E17–E19, E22); 2 are blocked (E20, E21). With F01 that is 22. Deployment, verification, people and release steps are listed separately.

**Technically complete** (PRD finish line, §15): every P0 requirement R01 to R16 met with its test, real scheduled cloud run, hosted app, replay. **Not achievable now**, because R06, R09 and R16 need evidence that does not exist. The achievable target is "complete within E2 and E3": stages 1, 2, 5, 6, 7 and 8, with every deferral stated.

**Publicly released** additionally needs: gate opened, signed-out URL, schedule running or a named person fetching every two days, licence, video, submission.

## Major risks
| Risk | Effect | Response |
|---|---|---|
| Uncommitted work lost | Today's changes gone | F02 first |
| Deadline 20 December | Deployment may not fit | Fallback: local video, stated as not deployed (needs Q18) |
| Code never run on AWS | Surprises in IAM, S3 conditions, runtime `boto3` | Deploy early with schedule off |
| Stored forecast expires 20 December 20:30 | Local demo refuses all trips | Q18 before recording |
| Usage limits on agents | Work stalls | Fewer agents, small tasks |
| Judged as a winter-risk tool while grading nothing | Credibility | Say "not assessed" plainly |
| No road-outcome evidence | Core product promise unmet | Stated limitation; V01 |

No durations are given: most of the path waits on approvals, outside services and people.
