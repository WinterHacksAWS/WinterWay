# Audit findings and their status

From the M0–M2 audit of commit `eaea40f`. Fixed means changed and covered by a
test or a rerun check. **Everything marked open is unresolved.**

## Open

| ID | Severity | Finding | When |
|---|---|---|---|
| F7 | MEDIUM | Different data can share one result ID, because IDs rely on version names given by the caller. Fixed: trace IDs reflect each notice's content and standing, and a context built from stored data takes its ID from content hashes (M3 stages 1, 2 and 8). | Fixed in M3 |
| F9 | MEDIUM | Air temperature is off where the road is higher or lower than its weather point. Described, not calculated. | M3, before thresholds are approved |
| F10 | MEDIUM | **Flags are stored** (M3 stage 4): per sample and per horizon direction, and missing error estimates stay empty. Still open: what the rules do with weak terrain (D4). | D4 |
| F12 | MEDIUM | **Both tunnels are recorded**, including the untagged parts. Still open: whether their road is left out of shade or the segment is unknown (D5). Until then it is unknown. | D5 |
| F16 | MEDIUM | The contract had no place for the weather point, thresholds, shade or terrain quality. Fixed: the fields exist (D11) and contexts built from stored data fill them (M3 stage 8). A notice's `stale` flag still describes the moment of asking; each trace also states its age on entry. | Fixed in M3 |
| F17 | MEDIUM | A LIVE departure in the past was accepted. It is now refused, with no allowance (D10). Dates without data are refused. | Fixed in M3 stage 8 |
| L2 | LOW | A verified opening can be labelled STALE when an older notice also applies. | Fixed in M3 stage 7 |
| L4 | LOW | `Access.basis` is never used. | Fixed in M3 stage 7 (removed) |
| L10 | LOW | The raw answer behind the recorded live probe was not kept. Fixed: the stage 11 live check of 18 December 2026 stored its raw answer (`data/live/`, SHA-256 in `m3-stage11-live-check.json`). | Fixed in M3 stage 11 |
| L12 | LOW | Indirect Python packages and runtime versions are not pinned. The vulnerable pytest 9.0.2 was replaced by 9.0.3 on 18 December. | Before deployment |
| L13 | LOW | The map download depends on one public server. | Any time |
| L14 | LOW | The PRD is not in the repository, and the tagline in `CLAUDE.md` promises more than the PRD allows. The decisions and status are up to date. | Owner |
| L15 | LOW | The repository has no licence file of its own. The terrain notice is fixed. | Before publishing |
| L16 | LOW | No lint or Python type check. A CI workflow is written (`.github/workflows/ci.yml`) but has never run, because nothing has been pushed. | First push |

The informational notes I1 to I5 were not acted on.

## Fixed

| ID | Severity | Finding |
|---|---|---|
| F1 | HIGH | Current data could enter a historical replay. |
| F2 | HIGH | Old official notices could count as fresh. The first fix, `4bf315a`, was incomplete. Open notices are now aged on entry to each segment as well as when the question is asked. |
| F3 | HIGH | The packaged backend could not start. |
| F4 | MEDIUM | Some input crashed the server code. |
| F5 | MEDIUM | Tests failed on correct code when the machine was busy. |
| F6 | MEDIUM | Nothing tested the real coordinates or the terrain reader. |
| F8 | MEDIUM | Freshness is now worked out, at each request, from the stored fetch time and the oldest model-run start. A LIVE context cannot be declared FRESH. |
| F11 | MEDIUM | A gap in the terrain, or a swapped file, went unnoticed. |
| F13 | MEDIUM | A replay manifest could be edited. `current.json` pins it, and it must agree with its own data. Publishing an unaccepted replay is refused in stage 8. |
| F14 | MEDIUM | Malformed weather answers crashed or passed. Every refusal is now labelled, and the hours must be the ones requested. |
| F15 | MEDIUM | The road manifest was unprotected. It is pinned, checked against `route.json`, and no longer feeds the weather mapping. |
| L3 | LOW | The displayed pace now drives the arithmetic. |
| L7 | LOW | The road builder reads every level of the access tags. The road is unchanged. |
| L8 | LOW | The road manifest records a hash of its build settings. |
| L1 | LOW | What a closure's end means. Decided by the owner, and extended to vehicle restrictions. |
| L5, L6, L9, L11 | LOW | Long error messages, the bypass comparison, unlabelled errors for damaged road and replay files, and the terrain height reference. |

## Follow-up after the owner's review

Commit `4bf315a` applied choice 3 and only partly fixed F2. Its results:

Checked on Windows, from a clean copy:

| Command | Result |
|---|---|
| `python -m pytest`, Python 3.14 | 334 passed |
| `python -m pytest`, Python 3.13, without the `gis` extra | 302 passed, 6 skipped |
| `python -m scripts.check_package`, Python 3.13 and 3.14 | Package starts |
| `npm test` in `frontend/` | Types match, no type errors, 2 passed |

## F2 correction

`4bf315a` was recorded as fixing F2. **That was wrong.** It checked a notice's age
only when the question was asked. A notice confirmed at 06:00 and asked about at
17:00 still gave `OPEN` for a segment entered at 19:00, when it was 13 hours old.
No test covered this. The owner found it and approved a stricter rule, which is
in `docs/decisions.md`.

The correction is the commit that adds `review-4bf315a.md` (now `docs/evidence/review-4bf315a.md`): `git log --diff-filter=A --format=%h -- review-4bf315a.md`

| Case, with a notice confirmed at 06:00 and asked about at 17:00 | Result |
|---|---|
| 1. Entry at 19:00 | `UNKNOWN`, `STALE` |
| 2. Entry at 17:59:59 | `OPEN` |
| 3. Entry at 18:00:00 and 18:00:01 | `UNKNOWN`, `STALE` |
| 4. The limit passes between two segments | First `OPEN`, second `UNKNOWN` |
| 5. Outbound fresh, return stale | Trip access unverified |
| 6. Fresh on entry, validity ends before exit | `UNKNOWN` |
| 7. Closure or restriction over 12 hours old | Still blocks |
| 8. Case 1 as a replay | `UNKNOWN`, `STALE` |

Seven of the 14 new test cases fail on `4bf315a`. The others guard behaviour that was already right.

Checked on Windows, from a clean copy:

| Command | Result |
|---|---|
| `python -m pytest`, Python 3.14 | 348 passed |
| `python -m pytest`, Python 3.13, without the `gis` extra | 316 passed, 6 skipped |
| `python -m scripts.check_package`, Python 3.13 and 3.14 | Package starts |
| `npm test` in `frontend/` | Types match, no type errors, 2 passed |

Not tested: Linux. This is not evidence of deployment readiness.
