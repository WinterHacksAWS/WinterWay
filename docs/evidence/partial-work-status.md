# Partially done work

As of 19 December 2026, about 17:10 IST, on `chore/agent-framework` (from `81a8090`). Nothing is committed, pushed or deployed. It covers work inside and outside the PRD. **T7 and T8 were still being checked by QA when this was written.** For what is complete and for the last full test run, see [local-build-handoff.md](local-build-handoff.md).

## A. Product features

| Item | Built so far | Why it's partial | Needed to finish |
|---|---|---|---|
| Winter exposure rules (R06) | Rule evaluator, with tests | No rules: no evidence to set thresholds (D1) | Road-outcome observations, then owner approval |
| Delay margin (R09) | Works on the artificial test journey | Withheld on real data (E2, E3) | Exposure rules |
| Shorter-stay comparison (R16) | Works on the test journey | Withheld on real data (E2, E3) | Exposure rules, then website controls |
| Day outlook (R05) | Internal calculation | No API or screen; deferred (E3) | Scope decision, approved response format, rules |
| Historical replay (R14) | Stored data and a private code path | Not accepted or public (E3) | Exposure rules, acceptance, screen |
| Terrain and shade (R02) | Elevation, horizons, shade | Weak terrain data and tunnels undecided (D4, D5); no rule uses shade | Owner decisions, then rules |
| Weather (R03, R04) | Model, five points, validation, date selection | No scheduled run; stored forecast out of date | An approved fetch; deployment |
| Map and strips (R07) | Map and strips, now horizontal | No per-grade distances; new layout awaiting QA | QA; exposure rules |
| Official road access (R10) | Rules for closures and restrictions | No official source, so always "unverified" | A verifiable official feed |
| Live update status (R15) | All four states, tested with stand-ins | Never run on AWS | Deployment and a real fetch |
| Failure handling and demo (R13) | Error states, local app | No hosted demo | Deployment |

## B. Awaiting verification

| Item | State | Needed |
|---|---|---|
| T7: horizontal strips, map-unavailable message, no past days, outside-forecast warning | Implemented; the agent's tests pass | QA and a final run |
| T8: killed updates, mismatched snapshots, bad stored pointer | Implemented; the agent's tests pass | QA and a final run |

## C. Milestones, AWS and submission

| Item | Built so far | Why it's partial | Needed |
|---|---|---|---|
| M0, AWS readiness | Local tools and build work | No proof AWS resources can be created | AWS account and owner approval |
| M2, real data | Road, terrain and weather checked | No scheduled run | Deployment |
| M4, public product | Works locally | No hosting, replay or real AWS status | Deployment; scope decision on replay |
| M6, submission (S7) | Draft write-up and video script | No video, licence or form | Owner, after deployment or a local recording |
| AWS system (R12) | Code and template; local build passes | Never deployed | Deployment phase |
| Monitoring | Failure metric and logs | No alarm | A template change and an address to notify |

## D. Testing and quality

| Item | Done | Why it's partial | Needed |
|---|---|---|---|
| Audit checks | First audit: 27 passed; the one failure is fixed | 8 not run | Phones, other browsers, screen reader, users, fresh forecast, `pip-audit` approval, owner account access |
| Screenshots | Exist | Show the old vertical strips | Regeneration (loads online map tiles) |
| GitHub automated tests | Engine and website | None of the new work has run there; fog camera excluded | Commit and push by the owner |
| Dependencies and code quality | Direct versions pinned | No Python lint or types; indirect packages unpinned | A small tooling task |

## E. Outside the PRD

| Item | Built so far | Why it's partial | Needed |
|---|---|---|---|
| Fog camera | Separate working page with tests | Not linked, not in GitHub tests, untested on real phones | Real devices and an owner decision |
| Research dataset | Ten winters of data and a closure search | Cannot support any threshold | Road-outcome records |
| Agent framework | Agents, skills, permissions, ledger | Shell and script writes can bypass protection; parallel worktrees unused on real work | Owner commit; stronger sandboxing if wanted |

## The main blockers
1. **No road-condition evidence.** Exposure rules and the features that depend on them can't be finished.
2. **Deployment is deferred.** AWS status, scheduled data and the hosted demo wait for it.
3. **People and devices.** Several checks can't be automated.
