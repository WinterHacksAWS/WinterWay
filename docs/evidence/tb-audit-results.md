# TB: audit of commit 81a8090

19 December 2026, about 15:50 to 16:05 IST, own computer (Windows 11, Python 3.14.2, Edge). Run by the `qa` agent in a throwaway clone. Phone results are emulated sizes. The stored forecast was out of date. Sections 2, 3, 4 and 7 of `docs/CHECKS_AND_AUDITS.md`: **27 Pass, 1 Fail, 8 Not run.** No stop condition was met. This does not cover the uncommitted T5 changes.

| Result | Checks |
|---|---|
| Pass | 2.1, 2.2, 2.4 to 2.11, 3.1 to 3.6, 3.8, 4.5 to 4.8, 7.1, 7.2, 7.4 to 7.6 |
| Pass with a limit | 2.3: at 375x667 the last sentence of the notice is below the fold |
| Fail | 4.3 |
| Not run | 3.7 (needs a fresh forecast), 4.1, 4.2, 4.4, 4.9 (need people), 7.3 (needs approval to install pip-audit), 7.7, 7.8 (owner) |

## Failure: 4.3, keyboard only
- `frontend/src/Result.tsx`, the previous and next stretch buttons.
- Step to the first or last stretch with the keyboard. The focused button becomes `disabled`, focus falls to the page body and nothing shows where you are. Shift+Tab recovers.
- Could it make the road look safer than we know? No.

## Observations, not failures
- The Day list still offers 18 December, which is wholly past.
- A 20 December 19:00 departure returns at 1:19 am on 21 December, and the times section does not say this is past the forecast.
- `README.md` lines 3 and 4 still say the product compares modelled winter exposure.
- One assessment answer measured 159 KB; the checks document says about 223 KB.

Deferred under E3, not met: R05, R06, R09, R14, R16 and real-data tier distances.

## TB2: after T5a, T5b and T6 (about 16:13 to 16:25)

Uncommitted changes applied to the clone. 1.1 to 1.5, 2.1 to 2.6, 2.10 and 4.3 pass (2.3 with the same limit). The new keyboard test fails on the old `Result.tsx`. All four update statuses were produced through the ingestion job, a stand-in store, the Lambda entry point and the website. **The 4.3 failure above is fixed.** No blocking defect. Minor findings are in `local-build-handoff.md`.
