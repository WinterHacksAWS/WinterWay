# M3 exit report

**M3 is closed with an approved scope exception (E3, `docs/decisions.md`). It
is not compliant with PRD §16.2.** 18 December 2026. Nothing is committed,
pushed or deployed; the public release gate is closed.

## 1. Basis

- D1: every exposure category stays `UNKNOWN`; no threshold exists.
- E2: a rule-free `EXPOSURE_NOT_ASSESSED` release may serve timing and official
  access with exposure withheld; not public until M4's tested disclosure.
- E3: M3 closes with the gaps below stated, not hidden.

## 2. Closure evidence (E3)

| # | Evidence | Result |
|---|---|---|
| 1 | Release record | `config/c1_ruleset.json` SHA-256 `1fc9406677325baed0b5258da91138c2e81bd557b0a4dbe473cd79d4a3155869`, verified before and after installation; listed with its record in `config/approved_rulesets.json`; loader accepts it as `EXPOSURE_NOT_ASSESSED` with no rule; gate closed. |
| 2 | Stage 11 live check, `m3-stage11-live-check.json` | One live fetch at 08:27:22 UTC (D13: one batch forecast, two run-metadata files), model `gfs_global`, run started 00:00 UTC; raw answer stored under `data/live/` (closes L10). Freshness `FRESH` when checked, `STALE` just after 7 hours. Coverage 18 Dec 08:00 to 20 Dec 08:00 UTC, no gaps. Past departure and a departure after coverage refused (`VALIDATION_ERROR`); a valid departure on the public path refused (`RULES_NOT_PUBLISHABLE`, gate closed). All as expected. |
| 3 | Genuine LIVE trip, `m3-genuine-live-trip.json` and full response | Shimla to Narkanda and back, departure 10:00 UTC, stay 120 min, real route (40 segments), terrain and forecast, private path. Schema-valid. Status `INSUFFICIENT_DATA`, no model pass, every segment `UNKNOWN`, withheld fields null, disclosure present, access `UNKNOWN`. Home arrival 16:19:53 UTC. |
| 4 | Determinism | Identical IDs and identical response on two runs; identical IDs from a clean copy of the repository files (`plan_9586ed80a1c9b1637f848907f190a8b6`). |
| 5 | Hand-check, segment `r1.s010` outbound (Kufri point) | Entry, passage and exit recomputed from chainage at 28 km/h: equal to the microsecond. Temperature, dew point (interpolated 10:00–11:00 UTC), precipitation and snowfall (hour ending 11:00 UTC) recomputed from the raw answer: equal to within 1e-10 (floating-point rounding). |
| 6 | This report | — |

## 3. Requirements

| Requirement | Status |
|---|---|
| C1 connected (returns `UNKNOWN`) | Met |
| C2 timing | Met |
| C3 official access logic | Met in code; no official source exists, so LIVE access is `UNKNOWN` |
| Coverage boundaries, traces (R04, R11) | Met |
| One genuine end-to-end trip | Met (LIVE, exposure not assessed) |
| Stage 11 internal LIVE check | Met |
| "Connect the approved rules" | Met only as redefined by E3 (the approved rule-free release) |
| R05 day outlook | **Not satisfied, deferred** (shape unapproved) |
| R06 exposure rules | **Not satisfied, deferred** (D1) |
| R09 initial delays and JRM | **Not satisfied, deferred** (withheld) |
| R16 stay comparison and overrun | **Not satisfied, deferred** (withheld) |
| Real-data tier distances (§5.3) | **Not satisfied, deferred** |
| R14 replay demo | **Not satisfied**: replay excluded from M3, stays `CANDIDATE` |

## 4. Stages

| Stage | Status |
|---|---|
| 1–7 | Complete |
| 8 Real context, outlook | Complete except the outlook response (R05, deferred) |
| 9 Rules | Closed under E3: approved rule-free release, rule-review tool in place |
| 10 First genuine trip | Closed under E3 with a LIVE trip; replay excluded |
| 11 Internal LIVE check | Complete |

## 5. Not confirmed, not done

- Readings recorded at stages 3 and 5–8 (`docs/decisions.md`): **unconfirmed**
  by the owner (A6).
- Linux run: **not done**. WSL has Python 3.12 only and Docker is not running;
  no software was installed.
- M2 exit (scheduled AWS run, live health) remains outside M3 and open.

## 6. Tests at closure

| Run | Result |
|---|---|
| Python 3.14 with mapping libraries | 1,878 passed |
| Python 3.13 without them | 1,826 passed, 19 skipped (mapping libraries) |
| Package check, both | passed, 37 files, rule-free release packaged, gate closed |
| Frontend | types match, 9 of 9 tests |
| Research audit, rule review | no failures |
