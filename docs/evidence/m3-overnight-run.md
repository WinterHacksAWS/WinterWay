# M3 autonomous run log

Started 18 December 2026. Instructions: `docs/evidence/M3_AUTONOMOUS_EXECUTION.md`
(owner's file, left untracked). Stage definitions: section 6 of
`docs/evidence/m3-readiness-assessment.md`. The PRD itself has one M3 row
(§16.2); it does not number the stages.

**Resume here:** read "Current checkpoint", then the stage table.

## Current checkpoint

- Last verified commit: the stage 8 commit (`git log --grep "M3 stage 8"`).
- Next: nothing eligible. See `m3-final-handoff.md`; the rest needs owner decisions.

## Stage mapping, reconciled

The owner's instruction "M3 Stage 1" meant the D11 contract and the evidence
order. In the assessment's numbering that is **stage 2** plus the ordering part
of F7. The assessment's stage 1 (F13, F14, F15, L3, L8, trace part of F7) was
not dropped: it keeps its number and is the next stage. No stage is renamed.

## Stage status

| Stage | Title (assessment §6) | Status | Commit |
|---|---|---|---|
| 0 | Decisions | PARTIAL: D11, D14, N1–N3 decided; N4 deferred to D1 | — |
| 1 | Protect inputs and identities | COMPLETE | `m3 stage 1` commit |
| 2 | Contract additions | COMPLETE | `f420efc` |
| 3 | Forecast times and freshness | COMPLETE | `m3 stage 3` commit |
| 4 | Terrain asset | COMPLETE (policies D4, D5 pending) | `m3 stage 4` commit |
| 5 | Sun and shade | COMPLETE | `m3 stage 5` commit |
| 6 | Rule evaluator, without real thresholds | COMPLETE | `m3 stage 6` commit |
| 7 | Complete official access | COMPLETE | `m3 stage 7` commit |
| 8 | Real context, coverage and outlook | PARTIAL | `m3 stage 8` commit |
| 9 | Approved rules | BLOCKED: D1 | — |
| 10 | First genuine trip | BLOCKED: D1, D7, D8 | — |
| 11 | Internal LIVE check and M3 exit | BLOCKED: D1, D13 | — |

## Stage records

### Stage 2: contract additions — COMPLETE

- Commits: `f9fe6d5` (assessment and solar specification tests), `f420efc`.
- Requirements: R10, R11, T21 (contract part). D11.
- Re-verified before committing, from a clean copy: 1,477 passed (Python 3.14);
  1,443 passed, 8 skipped (3.13 without the `gis` extra); package check passed
  on both; `npm test` 6 passed; typecheck and generated-type check passed.
- Fault injection: 14 planted, 14 caught.
- Left for later stages: trace source point, sun and terrain (null,
  `NOT_IMPLEMENTED`), threshold tests (empty).

### Stage 1: protect inputs and identities — COMPLETE

- Requirements: R01, R03, R11, R14. Findings F13, F14, F15, L3, L8, trace part of F7.
- Changes: `backend/io/replay.py`, `open_meteo.py`, `route_asset.py`;
  `backend/domain/assess.py`, `timing.py`, `access.py`; `scripts/`
  (`import_replay`, `build_route`, `build_mapping`, `crosscheck_replay`,
  `common`); both `current.json` files now pin a manifest checksum; road manifest
  rebuilt offline from the stored extract (only `built_utc` and the new
  `build_settings_sha256` differ; road version, weather mapping and replay data
  are byte-identical).
- Tests: new `tests/test_input_integrity.py` (75). `python -m pytest`: 1,552
  passed (3.14); 1,518 passed, 8 skipped (3.13, no `gis`). Package check passed
  on both; `npm test` 6 passed.
- Fault injection: 14 planted, 14 caught on the second run.
- Defects found and corrected during the stage: one new test could not fail (it
  also changed the reference time), so a planted fault survived; fixed. The
  display-only label test varied verification fields, which now also change the
  notice's content identity; it now forces the label itself.
- Note: `load_replay` without a pin accepts a consistent `ACCEPTED` manifest.
  Only `current_replay` refuses edits; the context builder (stage 8) must use it.

### Stage 3: forecast times and freshness — COMPLETE

- Requirements: R03, part of R15. Findings F8; L10 (storage only).
- Changes: new `backend/io/snapshot.py` (stored answer, fetch time, model runs,
  pinned `current.json`); `backend/domain/freshness.py`
  `effective_freshness`; `Context.forecast_fetched` and `model_run_started`;
  the engine and trace use the computed value; `scripts/probe_weather.py` stores
  the raw answer. No network call was made.
- Tests: new `tests/test_forecast_freshness.py`. LIVE contexts in older tests now
  state when their forecast was fetched; no expected result was changed.
  1,601 passed (3.14); package check and `npm test` passed.
- Fault injection: 14 planted; 13 caught, 1 survived (overwrite of a stored
  snapshot). A test was added and all 14 are caught.
- Limit: an edited fetch time within the hour of slack is only detected through
  the checksum in `current.json`.

### Stage 4: terrain asset — COMPLETE (data only)

- Requirements: R02, T02. Findings F10 (flags), F12 (tunnel list), L7, F9 (heights).
- Changes: `scripts/build_terrain.py` (offline, recorded tiles only),
  `backend/io/terrain_asset.py` (no mapping libraries), `data/terrain/terrain-27019163400b/`
  pinned by `data/terrain/current.json`; `scripts/build_route.py` reads all access tags.
- All 242 samples load, with 72 directions each and none missing. 35 samples
  are patched, in 19 segments, matching `m2-terrain.json`.
- Tests: new `tests/test_terrain_asset.py`, including a byte-identical rebuild
  (runs only where the raw tiles are, so skipped in the clean copy). 1,631
  passed, 1 skipped (3.14 clean copy); 1,589 passed, 17 skipped (3.13).
- Fault injection: 10 planted, 10 caught.
- Not applied: no policy for patched ground (D4) or tunnels (D5).
- Not tested: whether a rebuild on Linux gives the same bytes.

### Stage 5: sun and shade — COMPLETE

- Requirements: R02, T02, contract `SolarTerrain`.
- Changes: `backend/domain/solar.py` (Meeus, no library), `backend/domain/shade.py`
  (light state, shade and recent shade, every null explained, `ShadeConfig`);
  `RouteAsset.midpoints`; `terrain_asset.segment_geometry`.
- Tests: new `tests/test_sun_and_shade.py` (36), including NREL's example, a
  winter comparison with `pvlib` (max 0.0042° altitude, 0.0055° azimuth; limits
  0.006° and 0.008°), the bend-between-samples case, and contract checks on
  every real segment. 1,667 passed, 1 skipped (3.14); 1,624 passed, 18 skipped
  (3.13). Package check and `npm test` passed.
- Time: 0.2 ms per segment passage, about 16 ms for a full round trip on this PC.
- Fault injection: 17 planted. First run: 15 caught; one survivor showed the
  accuracy limit was looser than the error (tightened) and one was an
  equivalent change (replaced with a real wrap-around fault). Second run: 17/17.
- Not yet wired into assessments: stages 6 and 8 do that.

### Stage 6: rule evaluator, without real thresholds — COMPLETE

- Requirements: R06, R11, T06.
- Changes: `backend/domain/c1.py`; `config/c1_ruleset.json` (draft, replaces the
  YAML draft) and `config/approved_rulesets.json` (empty), both packaged;
  `Exposure` carries threshold tests, source point and sun/terrain into the trace
  and trace identity.
- Tests: new `tests/test_c1_rules.py` (53), all thresholds labelled test values.
  1,720 passed, 1 skipped (3.14); 1,677 passed, 18 skipped (3.13). Package check
  and `npm test` passed.
- Fault injection: 15 planted, 15 caught.
- No real threshold exists, so no real segment can be classified.

### Stage 7: complete official access — COMPLETE

- Requirements: R10, R11; audit findings L2, L4.
- Changes: replacement and doubtful notices in `backend/domain/access.py` (unused
  `basis` removed); record loader `backend/io/records.py`;
  `scripts/publish_records.py`; the published record set in `data/evidence/`
  is empty. The test fixture's notices are now verified by default, so existing
  opening tests still test what they did.
- Tests: new `tests/test_official_access.py`. 1,769 passed, 1 skipped (3.14) on
  the clean copy; package check and `npm test` passed.
- Fault injection: 18 planted; 16 caught at first, 2 led to stronger tests, then
  18 caught.
- Defect found and fixed while writing tests: a replacement taking effect later
  would have lifted a closure already in force.

### Stage 8: real context, coverage and outlook — PARTIAL

- Requirements: R04, R05, R13, T04, T05; audit findings F7, F16, F17.
- Changes: `backend/api/context.py` (context from stored data, one gate for
  public requests), `backend/domain/outlook.py`, past LIVE departures refused,
  place and sun kept in traces when a tier is withheld.
- Tests: new `tests/test_context_build.py` on the real road and terrain with
  made-up weather and test thresholds; the stored replay only with the empty
  draft rules (every segment `UNKNOWN`). Six older tests asked about departures
  already past; their departures moved later and they check the same notice
  rules. 1,803 passed, 1 skipped (3.14) on the clean copy before the last two
  additions; package check and `npm test` passed.
- Fault injection: 18 planted; 17 caught at first, the other led to a stronger
  test, then 18 caught.
- Not done: the public outlook response, which needs your approval
  (`m3-outlook-response-proposal.md`).

### Final audit

- Rules disabled by missing data are now named in `source_limitations`; each
  response gets its own copy of sun and source-point evidence; the package check
  loads the packaged rules. Commit `2795b10`.
- Faults: 2 planted in those fixes and 7 in journey comparisons, all caught.
- M3 status: PARTIAL. Handoff: `m3-final-handoff.md`.

## Owner decisions still open

| ID | Question | What the run does meanwhile |
|---|---|---|
| D1 | Numeric C1 thresholds | Nothing real is classified. Test-only rules stay in `tests/`. |
| D2 | Which inputs are required | The rule format declares it. PRD §7.1 names temperature, dew point and precipitation as required and snowfall as optional. |
| D4 | Policy for weak terrain | Flags are stored and reported. No policy is applied. |
| D5 | Tunnel treatment | Tunnels are recorded. Affected shade is unavailable until decided (segment `r1.s005`). |
| D7, D8 | Replay acceptance, January uncertainty | The replay stays CANDIDATE. |
| D13 | Live fetch from this PC | No network call. |

D3, D6, D10 and D12 are settled by the PRD itself (§6.1 no correction, §4 rays
from 30 m, §3.1 past departures disabled, §4.1 no feed is supported).
