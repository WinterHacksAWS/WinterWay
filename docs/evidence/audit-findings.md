# Audit findings and their status

From the M0–M2 audit of commit `eaea40f`. Fixed means changed and covered by a
test or a rerun check. **Everything marked open is unresolved.**

## Open

| ID | Severity | Finding | When |
|---|---|---|---|
| F7 | MEDIUM | Different data can share one result ID, because IDs rely on version names given by the caller. Trace IDs now react to a notice going stale, and nothing more. | M3 |
| F8 | MEDIUM | The freshness rule exists, but snapshots record no fetch or model-run time, so it is not connected. | M3 |
| F9 | MEDIUM | Air temperature is off where the road is higher or lower than its weather point. Described, not calculated. | M3, before thresholds are approved |
| F10 | MEDIUM | No stored quality flag for weak terrain. | M3 |
| F12 | MEDIUM | No tunnel handling, because terrain shading does not exist. The written record is corrected. | M3 |
| F13 | MEDIUM | A replay's status, dates and limitations can be edited without an error. Its origin note and overwriting are fixed. | M3 |
| F14 | MEDIUM | Some malformed weather answers crash without a label, a position of NaN passes the grid check, and the returned dates are not compared with the requested ones. | M3 |
| F15 | MEDIUM | The road manifest has no checksum, and the weather mapping is built from it. | M3 |
| F16 | MEDIUM | The contract has no place for the weather point, thresholds, shade or terrain quality. | M3 |
| F17 | MEDIUM | A LIVE departure in the past is accepted. Dates without data are refused. | M3 |
| L2 | LOW | A verified opening can be labelled STALE when an older notice also applies. | M3 |
| L3 | LOW | The displayed pace and the pace used in the arithmetic are separate numbers. | Any time |
| L4 | LOW | `Access.basis` is never used. | Any time |
| L7 | LOW | The road builder ignores `vehicle=no` and `motorcar=no`. No current road has them. | Any time |
| L8 | LOW | The road manifest does not record its build settings. | Any time |
| L10 | LOW | The raw answer behind the recorded live probe was not kept. | M3 |
| L12 | LOW | Indirect Python packages and runtime versions are not pinned. pytest 9.0.2 has a known vulnerability, fixed in 9.0.3. | Before deployment |
| L13 | LOW | The map download depends on one public server. | Any time |
| L14 | LOW | The PRD is not in the repository, and the tagline in `CLAUDE.md` promises more than the PRD allows. The decisions and status are up to date. | Owner |
| L15 | LOW | The repository has no licence file of its own. The terrain notice is fixed. | Before publishing |
| L16 | LOW | No lint, Python type check, build script or CI. | M4 |

The informational notes I1 to I5 were not acted on.

## Fixed

| ID | Severity | Finding |
|---|---|---|
| F1 | HIGH | Current data could enter a historical replay. |
| F2 | HIGH | Old official notices could count as fresh. They are now aged when the request arrives. |
| F3 | HIGH | The packaged backend could not start. |
| F4 | MEDIUM | Some input crashed the server code. |
| F5 | MEDIUM | Tests failed on correct code when the machine was busy. |
| F6 | MEDIUM | Nothing tested the real coordinates or the terrain reader. |
| F11 | MEDIUM | A gap in the terrain, or a swapped file, went unnoticed. |
| L1 | LOW | What a closure's end means. Decided by the owner, and extended to vehicle restrictions. |
| L5, L6, L9, L11 | LOW | Long error messages, the bypass comparison, unlabelled errors for damaged road and replay files, and the terrain height reference. |

## Follow-up after the owner's review

This fixed F2 and applied choice 3. The commit that adds this page is the
follow-up commit: `git log --diff-filter=A --format=%h -- docs/evidence/audit-findings.md`

Checked on Windows, from a clean copy:

| Command | Result |
|---|---|
| `python -m pytest`, Python 3.14 | 334 passed |
| `python -m pytest`, Python 3.13, without the `gis` extra | 302 passed, 6 skipped |
| `python -m scripts.check_package`, Python 3.13 and 3.14 | Package starts |
| `npm test` in `frontend/` | Types match, no type errors, 2 passed |

Not tested: Linux. This is not evidence of deployment readiness.
