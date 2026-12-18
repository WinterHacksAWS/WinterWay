# M3 closure assessment

18 December 2026. Assessment only: nothing implemented, approved or opened.

## 1. E2 verification

All 25 reported E2 changes are present in the working tree (release states and
loader checks, notice, context flag, guard, official-only critical segment,
withheld fields, null pair flag, gate module checked at context and boundary,
closed gate file, draft release, schema definitions and conditions, generated
types, frontend helper, packaging, smoke check, decision record, golden
example). The schema parses; the PRD checksum is unchanged; the approved list is
empty; the gate is closed.

## 2. Tests

| Run | Collected | Passed | Skipped |
|---|---|---|---|
| Python 3.14 with mapping libraries | 1,878 | 1,878 | 0 |
| Python 3.13 without them | 1,842 items + 3 skipped modules | 1,826 | 19 |
| Frontend (`npm test`) | 9 | 9 | 0 |

The 19 skips all need the mapping libraries (numpy, pandas, pvlib, rasterio)
and all run in the first environment. E2's 44 tests pass in both.

**Not executed anywhere:** Linux (Lambda's platform); any real network call
(live forecast, official feed); AWS. Terrain rebuild tests need the raw
GLO-30 tiles in `data/raw/`, which exist only on this PC, so a clean clone
skips them even with the mapping libraries.

## 3. E2 corrections

No functional correction is needed. Two low-priority notes:

1. The guard that stops an unassessed trip from passing raises a plain error.
   It is unreachable with real data, but no API layer yet turns unexpected
   errors into a contract error response; that belongs to the Lambda handler
   (M4).
2. `docs/evidence/e2-implementation.diff` was a review copy; it was deleted before
   any commit.

## 4. Every M3 criterion and its blocker

PRD §16.2 M3: "Connect the approved rules, C1, C2 and C3. Check coverage
boundaries, R05 data, tier distances, JRM, R16 and traces. Test at least one
genuine end-to-end trip."

| Criterion | State | Blocker | Kind |
|---|---|---|---|
| Connect the approved rules | Not met | D1: no rules | Owner decision (scope) or scientific evidence |
| C1 connected | Met | | |
| C2 timing | Met | | |
| C3 official access | Met in code | No official source exists to connect | External data |
| Coverage boundaries | Met | | |
| R05 day-outlook data | Not met | Response shape unapproved; under D1 every kilometre is UNKNOWN and E2 forces the outlook off | Owner decision, then engineering |
| Tier distances | Met on fixtures | Real data has no tiers (D1) | Owner decision or evidence |
| JRM (R09) | Met on fixtures | Same; withheld under E2 | Owner decision or evidence |
| R16 stay comparison | Met on fixtures | Same; withheld under E2 | Owner decision or evidence |
| Traces | Met | | |
| Genuine end-to-end trip | Not met | LIVE needs one real forecast (D13); replay needs acceptance, which needs approved rules (PRD §6.4); whether a trip that classifies nothing counts is undecided | Owner decisions, then engineering |
| Stage 11 internal LIVE check | Not met | D13 | Owner decision, then engineering |
| Readings recorded at stages 3, 5–8 | Unconfirmed | | Owner confirmation |
| Linux run | Not done | Python 3.13 in WSL or Docker running | Engineering (environment) |

## 5. What can close it

**Under D1, M3 cannot be closed as the PRD is written**: its first criterion
requires approved rules. There are only two honest routes:

- **Route 1 — new evidence.** Official NH-5 road-status records or road
  temperature data, then calibrated rules (protocol ready). External; weeks.
- **Route 2 — an owner scope decision (would be exception E3).** Define M3
  exit under D1 as: the approved `EXPOSURE_NOT_ASSESSED` release connected,
  one genuine LIVE trip and the internal LIVE check recorded, and R05, R06,
  R09, R16 and real-data tier distances recorded as **not satisfied, deferred
  until exposure rules exist** — not as met. Nothing is invented; M3 would be
  closed with stated gaps.

Without one of these, the correct status stays PARTIAL.

## 6. Minimum remaining work for Route 2

Owner decisions first, then engineering:

| # | Step | Kind | Effort |
|---|---|---|---|
| O1 | Choose Route 1, Route 2 (E3) or keep M3 PARTIAL | Owner | — |
| O2 | Approve the exact `EXPOSURE_NOT_ASSESSED` rules file (its hash goes on the list; the public gate stays closed) | Owner | — |
| O3 | D13: one live forecast fetch from this PC | Owner | — |
| O4 | Confirm the stage 3, 5–8 readings | Owner | — |
| O5 | Outlook: approve the shape for later, or record R05 as deferred in E3 | Owner | — |
| O6 | D7: whether the replay stays out of M3 (it cannot be accepted under D1) | Owner | — |
| S1 | Write the approved release file and its hash | Engineering | small |
| S2 | Stage 11: fetch once, store the raw answer (closes L10), check freshness, coverage and past-departure refusal | Engineering | small |
| S3 | Genuine LIVE trip through the private path with the approved release: run twice for identical IDs, hand-check timing of one segment against the raw data | Engineering | small |
| S4 | M3 exit evidence report with the stated gaps; update the stage table | Engineering | small |
| S5 | Optional: Linux test run | Engineering | small, needs environment |

**External dependencies:** none for Route 2. Route 1 needs official road
records or road-temperature data. A real official access feed (R10 in LIVE)
needs a source that does not exist publicly. M2's AWS run is outside M3.
