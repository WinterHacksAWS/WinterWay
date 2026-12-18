# M3 handoff, 18 December 2026

## Status: PARTIAL, blocked on owner decisions

| Stages | Count |
|---|---|
| Complete (1 to 7) | 7 |
| Partial (8) | 1 |
| Blocked (9, 10, 11) | 3 |

No real segment has been classified. There are no approved thresholds, so M3's
own exit test ("at least one genuine end-to-end trip", PRD M3 row) is not met.

## Stages

| # | Title | Status | Commit | Left open |
|---|---|---|---|---|
| 1 | Protect inputs and identities | Complete | `c2de0e7` | |
| 2 | Contract additions | Complete | `f420efc` | |
| 3 | Forecast times and freshness | Complete | `d7d3390` | New snapshot path never run against the provider |
| 4 | Terrain asset | Complete | `e5aa553` | D4 weak terrain, D5 tunnels |
| 5 | Sun and shade | Complete | `505f682` | Error limits against `pvlib` were set by me |
| 6 | Rule evaluator, without real thresholds | Complete | `a7a8032` | D2 |
| 7 | Complete official access | Complete | `02bf238` | No official source (D12) |
| 8 | Real context, coverage and outlook | Partial | `4b57e75`, `2795b10` | Outlook response and its trace links |
| 9 | Your approved rules | Blocked | | D1, D2 |
| 10 | First genuine trip | Blocked | | D1, D7, D8 |
| 11 | Internal LIVE check and M3 exit | Blocked | | D1, D13 |

Stage 0 (decisions) is partly done. Requirements, tests and fault results for
each stage are in `m3-overnight-run.md`.

## Final test run

From a clean copy of the committed files, on Windows:

| Command | Result |
|---|---|
| `python -m pytest`, Python 3.14.2 with `gis` | 1,805 passed, 1 skipped |
| `python -m pytest`, Python 3.13.11 without `gis` | 1,762 passed, 18 skipped |
| `python -m scripts.check_package`, both | package starts, 35 files |
| `npm run check:generated` | types match the schema |
| `npm run typecheck` | no errors |
| `npm test` | 6 passed |

The skips need the raw terrain tiles or mapping libraries. Fault injection in
the final audit: 2 planted in the audit fixes and 7 in the journey-comparison
code, all caught. No coverage tool is installed, so line coverage is unmeasured.

On this PC a full assessment of the whole road takes about 0.29 s and the
response is about 228 KiB. Neither has been measured on Lambda.

## Audit of the whole repository

| Check | Result |
|---|---|
| One evaluator for LIVE and replay | Yes. Mode matters only when data is loaded and checked, and for freshness |
| Missing data gives `UNKNOWN` | Yes |
| Access kept apart from exposure | Yes |
| Contract and TypeScript types | Unchanged since `f420efc`, and they agree |
| Master PRD | Unchanged (SHA-256 `95dd9771...94f90`) |
| AWS | Nothing created, changed or called |
| Git | Branch `feat/m0-m1-foundation`, no remote, nothing pushed |

Found and fixed in the audit: rules disabled by missing data were not named
beside the summary, and responses shared one editable copy of the sun values.

## Known limits

- **Thresholds:** none exist.
- **Weather:** the live fetch and run-time lookup have only been tested with
  made-up answers. There is no scheduled run, so health is `UNAVAILABLE`.
- **M2:** still incomplete for that reason.
- **Terrain:** a 30 m surface model. 35 of 242 samples are patched, tunnels are
  undecided, and temperature is not corrected for road height (F9).
- **History:** ERA5 puts five points in two cells, and a second source gives
  46 to 70% of its precipitation for the storm.
- **Platform:** never run on Linux, which Lambda uses.
- **Departure check:** it uses the hours covered at any weather point, not only
  the visited ones. A gap at a visited point shows as `UNKNOWN`.
- **Dependencies:** not fully pinned; pytest 9.0.2 has a known flaw (L12).
- `CLAUDE.md` section 8 still says M3 has not started. I did not edit it.

## Decisions only you can make

| # | Decision | Where |
|---|---|---|
| D1 | The rules and their cutoffs | `d1-rule-worksheet.md` |
| D2 | Which inputs are required | same sheet |
| D4 | What weak terrain does | `m3-readiness-assessment.md` |
| D5 | Whether tunnel road is left out of shade or is unknown | same |
| | Approve the outlook response | `m3-outlook-response-proposal.md` |
| D7, D8 | Replay trips and the January uncertainty | readiness assessment |
| D13 | Allow one live forecast fetch from this PC | readiness assessment |

Also please confirm the readings listed per stage in `docs/decisions.md`.

## Next engineering task

Stage 9: enter your rules, add the boundary tests, and record the file's hash.

## Update, 18 December 2026 (after the D1 research)

Stage status is unchanged: 1 to 7 complete, 8 partial, 9 to 11 blocked on
owner decisions. M3 is **not** complete: PRD 16.2 needs approved rules and a
genuine end-to-end trip.

Added since, with no change to `backend/`, `config/` or the contract:

- `scripts/rule_review.py` and `tests/test_rule_review.py`: stage 9 tooling
  that produces PRD 7.1 review evidence for whatever rules are approved.
- The ten-winter research dataset (`docs/research/`, `scripts/research/`,
  `data/research/`), its audit, and the D1 decision package
  (`docs/evidence/d1-decision-package.md`).

No other M3 work can proceed without an owner decision: stage 8's remaining
part needs the outlook response approved, stage 9 needs D1 and D2, stage 10
needs D7 and D8, stage 11 needs D13. Running the tests on Linux is still not
done: WSL here has only Python 3.12 and Docker was not running.


## Update: owner decision D1, 18 December 2026

All exposure categories stay `UNKNOWN`; no rule or threshold is approved.
M3 therefore cannot be completed as the PRD stands, and the public API
refuses every request. Details: `m3-d1-consequences.md`. Remaining decisions,
with recommendations: `m3-remaining-decisions.md`. The decision is pinned by
`tests/test_d1_all_unknown.py`.

## Update: M3 closed under exception E3, 18 December 2026

M3 is closed with an approved scope exception, not as PRD-compliant. Evidence,
deferred requirements and test results: `m3-exit-report.md`.
