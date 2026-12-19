# Local build handoff, 19 December 2026

**Superseded later the same day:** see the update at the top of [END_TO_END_PROJECT_STATUS.md](END_TO_END_PROJECT_STATUS.md) for the current tests, statuses and limits.

About 16:30 IST. Branch `chore/agent-framework` on `81a8090`. **Nothing is committed, pushed or deployed. The product is not complete against PRD 3.0.**

## Completed
| Task | What | By |
|---|---|---|
| Framework | Six agents, three skills, permission rules, ledger | main session |
| TA | SAM validate, build, bundle tests and Linux import (checks 5.3 to 5.6) | data-ops |
| T5a | The Lambda API serves the real update status in LIVE | data-ops |
| T5b | One website sentence per update status | frontend |
| T6 | Keyboard focus stays on the stretch buttons at both ends (check 4.3) | frontend |
| TB, TB2 | Independent audit, then validation of T5 and T6 | qa |
| Docs | Statements made out of date by T5 corrected | main session |

## Works locally
Choose a trip on the website and get out and return times on the real road, a map with two strips and a selected stretch, road access shown as unverified, the "exposure not assessed" notice, a printable plan and truthful error states. **The stored forecast is out of date**, so weather values read "Not available"; after 20 December 20:30 IST every departure is refused.

## Final checks (about 16:26, own computer, Windows, Python 3.14.2)
| Check | Result |
|---|---|
| Python tests | 2,123 passed, 0 skipped |
| Package check | Passed |
| Contract and component tests | 9 and 28 passed |
| Production build | Passed; map chunk over 500 kB |
| Browser tests (Edge) | 32 passed, 2 skipped (screenshot script) |
| `sam validate --lint`, `sam build`, Linux import | Passed; `boto3` 1.43.127 |
| Protected files, secret search, release gate | No change to `config/`, `contracts/`, `data/`, `decisions.md`; no key found; gate closed |

## Defects and limits
- A forecast update killed part-way leaves status `OK` until 7 hours pass (`backend/jobs/ingest.py`, `live_health`). The time of the last success is still shown.
- The status reads the pointer a second time, so a publish between the reads could show a newer time than the forecast on screen, for one reply. Found by reading the code, not reproduced.
- At 375x667 the last sentence of the notice is below the fold.
- The day list offers a day that is wholly past; a return after the forecast ends is not flagged in the times section.
- A NULL folder in the stored pointer would give a 500 (read from code, not reproduced).
- No alarm on failed updates, no licence file, indirect packages unpinned, no Python lint or types.
- Permission rules do not stop shell or script writes to protected files; `git status` and the PRD hash detect them.

## Needs people, devices, data or approval
| Item | Needs |
|---|---|
| 3.7 weather values match the source; weather on screen | A fresh forecast (owner approval) |
| 4.1 real phones, 4.2 Firefox and Safari, 4.4 screen reader, 4.9 five new users | People and devices |
| TC fog camera, section 8 (optional) | Real phones |
| 7.3 `pip-audit` | Approval to install |
| 7.7, 7.8 AWS sign-in and GitHub settings | Owner |
| Sections 1.6 and 1.7 on a pull request | A commit and pull request |

## Deferred
| Item | Reason |
|---|---|
| S1 to S6 deployment, decisions 1 to 5 and 9 | Owner: deployment is a later phase |
| S7 submission, decisions 6 and 7 | Follows deployment or the local recording |
| Exposure rules and all that depends on them | No evidence for thresholds (D1, E2, E3) |

## Gaps against PRD 3.0
| Requirement | State |
|---|---|
| R01, R08, R11 | Met |
| R02 | Partial: weak terrain (D4) and tunnels (D5) undecided; no rule uses shade |
| R03, R04, R15 | Partial: no scheduled run and no real cloud status |
| R05 day outlook | Not built (E3) |
| R06 exposure rules | None (D1, E3) |
| R07 map and strips | Partial: no tier distances; strips run vertically, while §5.3 describes a horizontal chainage axis (not a recorded exception) |
| R09 delays and margin, R16 shorter stay | Engine passes on the artificial fixture only; withheld on real data |
| R10 official access | Partial: no official source |
| R12 AWS | Code only; T12 not run |
| R13 failures and demo | Partial: no hosted demo. With the background map blocked the road is still drawn, but no "map unavailable" message appears (§11.3) |
| R14 historical replay | Not in the product (E3) |
| A01 matrix, A06 panel (P1) | Not built |

Exception E3 explains the deferrals. It does not make those requirements met.
