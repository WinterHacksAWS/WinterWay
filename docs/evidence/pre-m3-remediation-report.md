# WinterWay: pre-M3 remediation and follow-up report

| | |
|---|---|
| For review by | Project Owner |
| Date | 18 December 2026 |
| Remediation commit | `c5cefd5`, 39 files |
| **Follow-up commit** | **`4bf315a`**: 9 files changed, 267 insertions(+), 25 deletions(-) |
| **F2 correction** | The commit that adds this file, on top of `4bf315a` |
| Branch | `feat/m0-m1-foundation`, local only |
| History | `fbd6270`, `eaea40f`, `c5cefd5` and `4bf315a` are unchanged |
| Not done, as instructed | No M3 work, push, deployment, AWS resource or PRD change |

## 1. Summary

Your seven decisions are applied, and F2, the last HIGH finding, is now fixed. The complete suites pass: 348 Python tests and 2 TypeScript tests.

**Correction.** An earlier version of this report said `4bf315a` fixed F2 and recommended accepting it. That was wrong. You found that a notice could still verify access after going stale on the way.

**This does not approve M0–M2.** Ten MEDIUM findings remain open, and M2 still lacks its first scheduled AWS run. See section 7.

### What changed after your review

**F2: age of open notices, fixed in two steps.**

1. `4bf315a` measured age when the request arrives, not from the weather snapshot's time. This was incomplete.
2. The correction also measures it on entry to each segment, out and back separately. This is your decision, and it is stricter than the PRD. A replay uses its fixed reference time.

| Notice confirmed at 06:00, asked about at 17:00 | `4bf315a` | Now |
|---|---|---|
| Segment entered at 17:59:59 | OPEN | OPEN |
| Segment entered at 18:00:00 | **OPEN (wrong)** | UNKNOWN, STALE |
| Segment entered at 19:00, LIVE or replay | **OPEN (wrong)** | UNKNOWN, STALE |
| Fresh on the way out, stale on the way back | **Trip verified (wrong)** | Trip unverified |

Boundaries tested in `4bf315a`, for a journey starting at 09:30:

| Boundary tested | Access verified | Not verified |
|---|---|---|
| Age of a notice confirmed at 07:00 | Asked at 18:59:59 | Asked at 19:00 and later |
| Issue or confirmation time, asked at 09:00 | 09:00 | 09:00:01 |
| Start of validity, road entered at 09:30 | 09:30 | 09:30:01 |
| End of validity, home at 11:42 | 11:42 | 11:41:59 |
| Opening against a restriction confirmed at 07:00 | 07:00:01 | 07:00 |

**Choice 3: vehicle restrictions, done.** When a restriction ends, an older open notice no longer counts, whatever the restriction meant for the vehicle. Tested before, at and after the moment the road is entered.

**Where:** `backend/domain/access.py`, `models.py`, `trip.py`, `assess.py` and `backend/api/boundary.py`.

## 2. The five issues

### 2.1 Historical replay isolation (audit F1, HIGH): fixed

| | |
|---|---|
| Problem | Only LIVE was guarded. A replay accepted current weather and a current official closure. LIVE accepted weather labelled historical. |
| Change | Each mode now accepts only its own kinds of data. An unknown mode cannot be published. A context's version list can no longer be edited after creation. |
| Where | `backend/domain/models.py:237-263`, `backend/io/replay.py:25-35` |
| Proof | LIVE gives an identical result before and after a replay. A request for one mode never reads the other. Relabelled or incomplete replay manifests are refused. |
| Limit | This is proven in the engine. The reset button, mode switch on screen and live health record do not exist yet, so they could not be tested. |

### 2.2 Input validation (F4, L5): fixed

| | |
|---|---|
| Problem | Dates at the ends of the calendar, a trailing line break or non-Latin digits crashed the server code. Error messages repeated the whole input. |
| Change | These now return a structured 400 error. Messages are cut at 200 characters. |
| Where | `backend/api/contract.py:13-21`, `backend/api/boundary.py:50-60, 95-113` |
| Proof | Each crash from the audit is now a test. A further 400 random requests per run must give a valid answer or a structured refusal. |

### 2.3 Test reliability (F5): fixed

| | |
|---|---|
| Cause | Each generated example needs about 1 ms of work, but had a limit of 200 ms of real time. On a busy PC, Windows paused the process and correct code failed. |
| Change | The tests now count how many trips and legs the engine computes, which machine load cannot affect. A separate 600-second limit per test stops real hangs. |
| Where | `tests/conftest.py`, `tests/test_engine.py`, `pyproject.toml:35-36` |

| Condition | Old code | New code |
|---|---|---|
| 24 test runs at once on 12 cores, 72 in total | **9 failed** | **0 failed** |
| Complete suite, 5 runs in a row | Not repeated | 5 passed |

The overload runs used the test files with generated examples: the engine file for the old code, and the engine and contract files for the new code. The complete suite was not run under overload.

### 2.4 Missing tests (F6): fixed

- **Road coordinates:** all seven towns are checked against hand-written OpenStreetMap positions. Segment lines, samples and weather points are checked too.
- **Terrain reader:** tested on a small piece cut from the real Copernicus tile around Kufri, and on files with a wrong grid, gaps or damage.
- **Bugs these tests led to fixing:** the route loader accepted a road point with a missing ID. The terrain reader could not see a gap, or notice a swapped file (F11).

### 2.5 Packaging and records (F3 and others): fixed

- **Packaging:** the contract and the weather settings are now in the package. `scripts/check_package.py` installs it in a clean environment, loads all 18 modules, refuses a bad request and assesses a synthetic trip. No web server or Lambda handler exists yet, so "starts" means exactly this.
- **Records:** see section 4.

## 3. Your seven decisions

| # | Decision | Status |
|---|---|---|
| 1 (A) | After a closure ends, only a notice confirmed after it can reopen the road | In place |
| 2 (A) | An ended closure stays visible but does not block | In place |
| 3 (B) | The same rules apply to vehicle restrictions | **Added now** |
| 4 (A) | Missing or future forecast times are INSUFFICIENT | In place |
| 5 (A) | A departure with no weather data is refused | In place |
| 6 (A) | Impossible terrain heights count as missing | In place |
| 7 (A) | Update the status section of `CLAUDE.md` only | **Done now** |

All seven, and the stricter F2 rule, are recorded in `docs/decisions.md`.

## 4. Your decisions and the corrected records

**Your decisions**, recorded in `docs/decisions.md`:

| Rule | Tested at | Result |
|---|---|---|
| Fetch age up to 7 h is FRESH | 6:59, 7:00, 7:00:01, 7:01 | Fresh, fresh, stale, stale |
| Model-run age up to 18 h is FRESH | 17:59, 18:00, 18:00:01, 18:01 | Fresh, fresh, stale, stale |
| Expiry does not mean OPEN | Closure ending before, at and after entry | Unknown, unknown, closed |

The freshness rule is not connected to real forecasts. Snapshots do not record when they were fetched or which model run they hold, so nothing may be called FRESH yet.

**Corrected records:**

| Subject | Before | Now |
|---|---|---|
| Tunnel shading | Suggested shade was handled in tunnels | **Terrain shading is not implemented** |
| Bypass | 12.43 km longer, from two different starts | **13.48 km longer** from one start (20.77 km against 7.29 km) |
| January precipitation | Amount given without a caution | Date supported, **amount uncertain**. NASA's reanalysis shows 46 to 70% of it. |
| January data source | Described as ERA5 | ERA5 **adjusted for height by the provider** |
| Worst terrain points | 38 to 46 m off | 34 to 42 m, once both sources use one height reference |
| Linux | Not mentioned | Stated as untested |

## 5. Verification

For the F2 correction, from a clean copy taken through Git just before committing. Every command ended with exit code 0.

| Command | Result |
|---|---|
| `python -m pytest`, Python 3.14 | 348 passed |
| `python -m pytest`, Python 3.13, without the mapping libraries | 316 passed, 6 skipped |
| `python -m scripts.check_package`, Python 3.13 and 3.14 | Package starts |
| `npm ci` | 0 known vulnerabilities |
| `npm test` | Types match the contract, no type errors, 2 tests passed |

The six skips are the two terrain files and four route-builder tests. They need the mapping libraries and passed on Python 3.14.

**Extra checks**

| Check | Result |
|---|---|
| Faults planted in a temporary copy | 47 of 47 caught, 21 of them aimed at notice age and expiry. Four were missed at first, so I added tests for them. |
| Separate evaluator, updated with choice 3 and the entry rule | Agreed on 4,000 random journeys. On `4bf315a` the same journeys gave 79 disagreements. It does not cover the LIVE request clock, which has its own tests. |
| Secrets or personal data in the changes | None found |

**Tests by file**

| File | Before | After |
|---|---|---|
| `test_context_isolation.py` | New | 91 |
| `test_route_coordinates.py` | New | 32 |
| `test_terrain_reader.py` | New | 20 |
| `test_contract_and_isolation.py` | 40 | 55 |
| `test_weather.py` | 41 | 49 |
| `test_engine.py` | 26 | 32 |
| `test_prd14_fixture.py` | 30 | 35 |
| `test_route_asset.py` | 26 | 26 |
| `test_terrain.py` | 8 | 8 |
| **Total** | **171** | **348** |

## 6. Files changed

**F2 correction:** `backend/domain/access.py`, `tests/test_context_isolation.py`, `docs/decisions.md`, `docs/evidence/audit-findings.md`, `report.md` (now this file, `docs/evidence/pre-m3-remediation-report.md`) and `review-4bf315a.md`.

**Follow-up commit `4bf315a`:** `backend/api/boundary.py`, `backend/domain/access.py`, `assess.py`, `models.py`, `trip.py`, `tests/test_context_isolation.py`, `docs/decisions.md`, `docs/evidence/audit-findings.md` (new) and `CLAUDE.md`.

**Remediation commit `c5cefd5`:**

| Area | Files |
|---|---|
| Backend, changed | `api/boundary.py`, `api/contract.py`, `domain/access.py`, `domain/assess.py`, `domain/models.py`, `io/open_meteo.py`, `io/replay.py`, `io/route_asset.py` |
| Backend, new | `domain/freshness.py`, `resources.py` |
| Scripts, changed | `build_route.py`, `import_replay.py`, `terrain.py`, `validate_terrain.py` |
| Scripts, new | `check_package.py`, `compare_bypass.py`, `crosscheck_replay.py` |
| Tests, changed | `test_contract_and_isolation.py`, `test_engine.py`, `test_prd14_fixture.py`, `test_weather.py` |
| Tests, new | `conftest.py`, `test_context_isolation.py`, `test_route_coordinates.py`, `test_terrain_reader.py`, `fixtures/kufri_glo30.tif` |
| Data | Notes in the replay and route manifests, and a check time in the terrain manifest. No road or weather values changed. |
| Documents | `docs/decisions.md`, `docs/route-versioning.md`, four files in `docs/evidence/`, `README.md`, `scripts/README.md` |
| Settings | `pyproject.toml`, `.gitattributes` |

## 7. What remains

### Audit findings still open

None of these is fixed, including F13, F14 and F15. The full list is in `docs/evidence/audit-findings.md`.

| ID | Severity | Issue | When |
|---|---|---|---|
| F7 | MEDIUM | Different data can share one result ID. Trace IDs now react only to a notice going stale. | M3 |
| F8 | MEDIUM | The freshness rule exists, but snapshots carry no times | M3 |
| F9 | MEDIUM | Temperature is off where the road is higher or lower than its weather point. Documented, not calculated. | M3, before approving thresholds |
| F10 | MEDIUM | No stored flag for weak terrain | M3 |
| F12 | MEDIUM | No tunnel handling. The record is corrected. | M3, with shading |
| F13 | MEDIUM | A replay's status can still be edited to ACCEPTED unnoticed. The origin note and overwriting are fixed. | M3 |
| F14 | MEDIUM | Some malformed weather answers crash, and the returned dates are not checked | M3 |
| F15 | MEDIUM | The road manifest has no checksum | M3 |
| F16 | MEDIUM | The contract lacks fields M3 needs | M3 |
| F17 | MEDIUM | Past LIVE departures are accepted. Dates without data are now refused. | M3 |

The open LOW findings are in the same file.

### Milestone exit criteria

| Milestone | PRD exit criteria | Outstanding |
|---|---|---|
| **M0** | Mostly met | Proof that AWS resources can be created |
| **M1** | Met | None. F7, F16 and F17 also affect this code. |
| **M2** | Partly met | First scheduled AWS run and live health data, deferred by you. The replay is still a candidate. |

### Not verified

- Linux, which Lambda uses. This work is not evidence of deployment readiness.
- Legal road access and local traffic rules.
- Any exposure result, because no thresholds are approved.

## 8. How to review it yourself

From the project folder, see what changed:

```powershell
git show --stat HEAD
```

Read the changes to the engine:

```powershell
git diff c5cefd5 HEAD -- backend
```

To run the tests, follow "Run the tests" in `README.md`, then check the package:

```powershell
python -m scripts.check_package
```

## 9. Recommendation

Review the F2 correction first, because my previous recommendation was wrong. If it matches your rule, accept it as the pre-M3 baseline instead of `4bf315a`. M3 starts only when you say so, and no real road segment should be classified until you approve the exposure thresholds.
