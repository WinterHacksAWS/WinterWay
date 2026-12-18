# Review: follow-up commit `4bf315a`

| | |
|---|---|
| Purpose | Apply owner choice 3 and fix audit finding F2 before M3 |
| Date | 18 December 2026 |
| Size | 9 files, 267 lines added, 25 removed |
| Built on | `c5cefd5` (remediation) and `eaea40f` (M2), both unchanged |
| Outcome | **Not accepted on its own.** Its F2 fix was incomplete. |

> **Correction.** This review first said that F2 was fixed and recommended accepting. Both were wrong.
>
> `4bf315a` checked a notice's age only when the question was asked. A notice confirmed at 06:00 and asked about at 17:00 still gave OPEN for a segment entered at 19:00, when it was 13 hours old. No test covered this.
>
> The owner then approved a stricter rule: age is also checked on entry to each segment, out and back separately. The commit that adds this file applies it. The sections below describe `4bf315a` itself, with the wrong statements corrected.

`report.md` (now `docs/evidence/pre-m3-remediation-report.md`) covers the whole remediation.

## 1. Assessment

**Do not accept this commit without the correction that follows it.** Choice 3 works as decided. F2 was only partly fixed.

- F2 (HIGH) stayed open in this commit and is fixed by the correction. Ten MEDIUM findings remain open.
- While writing this review I found one small gap, described in section 5. It does not affect any verdict.
- Accepting this does not approve M0–M2 or start M3.

## 2. F2: the age of official notices

**The problem.** A notice older than 12 hours must not verify access. Age was measured from the weather snapshot's time, so a notice could look fresh long after it had expired.

**Example.** The snapshot is from 08:00 and an "open" notice was confirmed at 07:00.

| Request arrives | Real age | Before | Now |
|---|---|---|---|
| 09:00 | 2 h | Access verified | Access verified |
| 18:59:59 | Just under 12 h | Access verified | Access verified |
| 19:00 | 12 h | **Access verified (wrong)** | Unverified |
| 20:00 | 13 h | **Access verified (wrong)** | Unverified |

**The fix in this commit, which was incomplete.** It did not look at the age on entry to the road.

| Change | Where |
|---|---|
| The server clock is read on every LIVE request | `backend/api/boundary.py:48-49` |
| LIVE refuses to run without that time | `backend/domain/models.py:270-277`, `trip.py:196` |
| Age is measured against it | `backend/domain/access.py:39-41` |
| A notice dated after the request is not relied on | `backend/domain/access.py:44-46, 94` |
| A replay keeps its own fixed time and refuses any other | `backend/domain/models.py:264-265` |

## 3. Choice 3: vehicle restrictions

**The problem.** Your closure rule did not cover restrictions on vehicles. When one ended, an older "open" notice counted again.

**Example.** An open notice is from 06:59. A vehicle restriction is confirmed at 07:00 and ends at 09:30. The road is entered at 09:30.

| | Before | Now |
|---|---|---|
| Access | **OPEN** | UNKNOWN |

**The fix.** Closures and restrictions now share one rule (`backend/domain/access.py:65-76, 99`). It applies whatever the restriction meant for the vehicle. Only a notice confirmed after the restriction can show the road as open. The ended restriction stays visible and no longer blocks.

## 4. Tests

31 tests were added, all in `tests/test_context_isolation.py`. None covered a notice going stale between the request and entry. Line numbers in this page are for `4bf315a`.

| What you asked to cover | Boundaries tested | Line |
|---|---|---|
| Notice age when asked, **not on entry** | 18:59:59, 19:00, 19:00:01 | 243 |
| Notice issue time | Exactly at the request, and 1 second after | 265 |
| Validity period | Starts 1 second late, ends 1 second early, no end given | 279, 283 |
| Restriction timing | Ends before, at and after entry | 203 |
| Newer evidence | Same second as the restriction, and 1 second later | 211 |
| Journey entry | Notice expires exactly on entry | 279 |
| Closures never weaken with age | 9 days old | 287 |

| Check | Result |
|---|---|
| `python -m pytest`, Python 3.14 | 334 passed |
| `python -m pytest`, Python 3.13, without the mapping libraries | 302 passed, 6 skipped |
| `python -m scripts.check_package`, Python 3.13 and 3.14 | Package starts |
| `npm test` | Types match, no type errors, 2 passed |
| Planted faults | 41 of 41 caught, 15 of them aimed at this commit |
| Separate evaluator | Agreed on 4,000 random journeys. It covers choice 3 but not the F2 clock. |

All were run on Windows. Linux is untested.

## 5. Known limits

1. **Small gap found during this review.** If a notice is dated slightly after a request, asking again later can change access from unverified to verified while the trace ID stays the same. The verdict is right both times. Only the ID fails to show the change. It belongs to open finding F7, which is planned for M3 and now mentions this case.
2. **The result does not say why a notice was not relied on.** One dated in the future is listed with no explanation. A notice's own `stale` flag describes the moment of asking, while each segment's evidence label also covers the moment of entry.
3. **LIVE depends on a correct server clock.** A slow clock would make notices look younger than they are.
4. **Not proven with real notices.** No official source is connected, so every test uses made-up ones.

## 6. Still unresolved

| Finding | Issue |
|---|---|
| F7 | Different data can share one result ID |
| F8 | Forecast freshness is not connected |
| F9 | Temperature is off where the road and weather point differ in height |
| F10 | No stored flag for weak terrain |
| F12 | No tunnel handling |
| **F13** | A replay's status can be edited unnoticed |
| **F14** | Some malformed weather answers crash |
| **F15** | The road manifest has no checksum |
| F16 | The contract lacks fields M3 needs |
| F17 | A LIVE departure in the past is accepted |

The open LOW findings are in `docs/evidence/audit-findings.md`.

| Milestone | Outstanding |
|---|---|
| M0 | Proof that AWS resources can be created |
| M1 | PRD exit checks met. F7, F16 and F17 also affect this code. |
| M2 | First scheduled AWS run and live health data |

## 7. Your review

To see the code changes:

```powershell
git diff c5cefd5 4bf315a -- backend
```

To run the tests for this commit, with the environment from `README.md` active:

```powershell
python -m pytest tests/test_context_isolation.py
```

To see the F2 correction:

```powershell
git diff 4bf315a HEAD -- backend tests
```

- [ ] The F2 correction follows my rule
- [ ] Choice 3 behaves as I intended (section 3)
- [ ] I accept the limits in section 5
- [ ] I accept the F2 correction, not `4bf315a`, as the pre-M3 baseline
