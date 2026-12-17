# M3 readiness assessment

| | |
|---|---|
| Baseline assessed | `8155dd1`, branch `feat/m0-m1-foundation` |
| Specification | Master PRD 3.0, read in full, unchanged |
| Date | 18 December 2026 |
| For | Project Owner |
| Scope | Assessment only. No code, test or PRD was changed. |
| Updated | 18 December 2026, with owner decisions D11 and D14 and the exact schema proposal |

## 1. Executive verdict

**READY WITH CONDITIONS.**

| Question | Answer |
|---|---|
| Can M3 work start? | **Yes, for the parts that need no exposure threshold** (stages 1 to 8 in section 6), one stage at a time. You approved this order (D14). Stage 1 waits for your approval of the schema in section 4.2. |
| Can any real road segment be classified? | **No.** There are no approved thresholds, no rule evaluator and no terrain shading. |
| Can M3 be finished? | **Not yet.** It needs your thresholds, an accepted replay and the fixes listed in section 3. |
| Can LIVE results be shown? | **No.** Forecasts record no fetch or model-run time, so none can honestly be called fresh. |

**What is solid.** Journey timing, trip verdicts, delay margins, stay comparison, official-notice rules, the road and the weather reader all work and are tested. They have been tested with made-up exposure only.

**What is missing.** C1 (exposure) does not exist. Nor do the terrain asset, the sun position, the day outlook, or the code that assembles a real context from stored data.

**The longest wait is likely to be your threshold decision.** It can be prepared in parallel with stages 1 to 8, so start it first.

### What M3 must deliver

PRD §16.2: "Connect the approved rules, C1, C2 and C3. Check coverage boundaries, R05 data, tier distances, JRM, R16 and traces. Test at least one genuine end-to-end trip."

### C1, C2 and C3

Only **C1** has exposure thresholds to approve.

| Part | Meaning | Numbers it uses | Status |
|---|---|---|---|
| C1 | Weather and terrain exposure | Exposure cutoffs | **None approved** |
| C2 | Travel timing and comparisons | 28 km/h, 15-minute steps, 120-minute limit, 0 to 240 minute stay | Fixed by PRD §4 and §8 |
| C3 | Official road access | 12-hour notice age | Decided by you and the PRD |

## 2. Traceability matrix

"Verified" means a test was run on this baseline. All tests for timing, verdicts and comparisons use artificial exposure.

### 2.1 Requirements R01 to R16

| ID | Classification | Evidence in the code | Test evidence | Missing |
|---|---|---|---|---|
| R01 Road | **IMPLEMENTED AND VERIFIED** | `backend/io/route_asset.py` `load_route`, `load_mapping`; `data/route/shimla-narkanda-r1-3c42339fa46f/` (60.640 km, 40 segments, 242 samples) | `test_route_asset.py`, `test_route_coordinates.py`, `test_engine.py::test_subroute_uses_only_its_own_segments` | The manifest is unprotected (F15) |
| R02 Terrain | **PARTIALLY IMPLEMENTED** | Offline only: `scripts/terrain.py` `Surface`, `horizon`, `Horizon.towards` | `test_terrain.py`, `test_terrain_reader.py` | Stored horizons, quality flags, sun position, NIGHT/SHADED/SUNLIT, shade fraction and recent shade |
| R03 Weather | **PARTIALLY IMPLEMENTED** | `backend/io/open_meteo.py` `normalise`, `snapshot_id`; `backend/domain/weather.py` `PointWeather` | `test_weather.py` | Fetch and run times (F8), full input checks (F14), an ingestion function |
| R04 Coverage and dates | **PARTIALLY IMPLEMENTED** | `open_meteo.coverage`, `weather.hours_in_local_day`, `boundary.parse_request`, `trip.Evaluator._exposure` | `test_engine.py::test_return_beyond_coverage_keeps_the_known_outbound`, `test_contract_and_isolation.py::test_departures_without_data_are_refused_not_crashed` | Selectable dates, coverage per visited point, past LIVE departures (F17) |
| R05 Day outlook | **NOT IMPLEMENTED** | Request type only: `OutlookRequest` in the contract | None | Data, calculation and response type |
| R06 Exposure rules | **BLOCKED BY OWNER DECISION** | `config/c1_ruleset.draft.yaml` is empty and nothing loads it. `models.Exposure` is ready to carry the result. | `test_engine.py::test_exposure_cannot_hide_missing_input` | Numeric cutoffs are blocked. The evaluator is also **not implemented**, but is not blocked. |
| R07 Map and strips | **PARTIALLY IMPLEMENTED** | `assess._ranges`, `assess._pair`, `trip.pair_segments`, `trip.Leg.tier_mm` | `test_engine.py::test_tier_distances_conserve_leg_length`, `::test_ranges_merge_only_neighbours_of_the_same_tier`, `::test_change_between_legs` | The screens (M4) |
| R08 Journey model | **IMPLEMENTED AND VERIFIED** | `timing.elapsed`, `trip.Evaluator` | `test_engine.py::test_timing_matches_exact_arithmetic`, `test_prd14_fixture.py::test_baseline_times`, `test_route_asset.py::test_real_round_trip_takes_the_same_time_each_way` | A run with real exposure |
| R09 Delays and JRM | **IMPLEMENTED AND VERIFIED** | `comparisons.journey_resilience` | `test_engine.py::test_jrm_matches_naive_sweep`, `::test_delay_windows_share_thirteen_plans` | A run with real exposure |
| R10 Official access | **PARTIALLY IMPLEMENTED** | `backend/domain/access.py` `resolve_access`, `is_stale` | `test_context_isolation.py`, `test_engine.py::test_conflicting_records_are_contested_and_stay_closed` | Superseding records, uncertain location, ingestion time, and loading a checked record set |
| R11 Decision trace | **PARTIALLY IMPLEMENTED** | `assess._trace`, `assess._Ids` | `test_engine.py::test_traces_are_reproducible_and_do_not_collide` | Weather point, tested thresholds, sun and terrain values (F16), content-based identity (F7) |
| R12 AWS deployment | **NOT IMPLEMENTED** | `infra/README.md` only | None | Everything. M4, and deferred by you. |
| R13 Checks and failures | **PARTIALLY IMPLEMENTED** | `boundary.ApiError`, tests | `test_contract_and_isolation.py` | Error codes for missing data, integration and browser tests |
| R14 Replay | **PARTIALLY IMPLEMENTED** | `backend/io/replay.py` `load_replay`, `data/replay/` | `test_weather.py::test_replay_is_complete_and_only_a_candidate`, `::test_corrupt_or_missing_replay_is_an_error` | Accepted trip, fixed clock and expected result. Acceptance is blocked by R06. |
| R15 Ingestion status | **NOT IMPLEMENTED** | Type only: `LivePipelineHealth` in the contract | None | Everything. Deferred by you. |
| R16 Stay comparison | **IMPLEMENTED AND VERIFIED** | `comparisons.compare_stays`, `comparisons.overrun` | `test_prd14_fixture.py` (stay table, minimums, overrun), `test_engine.py::test_stay_search_matches_naive_scan` | A run with real exposure |

### 2.2 M3 work items

| M3 item | Classification | Evidence |
|---|---|---|
| Approved numeric rules | **BLOCKED BY OWNER DECISION** | `thresholds: {}` and `publishable: false` in `config/c1_ruleset.draft.yaml` |
| Rule evaluator (C1) | **NOT IMPLEMENTED** | No code reads the rules. `Context.exposure` accepts any function, and only test stubs exist. |
| C2 timing and comparisons | **IMPLEMENTED AND VERIFIED** | `trip.py`, `comparisons.py`, artificial exposure only |
| C3 access rules | **PARTIALLY IMPLEMENTED** | `access.py:6-7` lists what it does not handle |
| Coverage boundaries | **PARTIALLY IMPLEMENTED** | One window for the whole road, not one per visited point |
| Outlook data (R05) | **NOT IMPLEMENTED** | No `OutlookResponse` in the contract |
| Tier distances, JRM, R16 | **IMPLEMENTED AND VERIFIED** | Artificial exposure only |
| Traces | **PARTIALLY IMPLEMENTED** | 14 fields, none for weather point, thresholds or sun |
| Building a real context | **NOT IMPLEMENTED** | No code joins route, weather, terrain, rules and records. No `GET /v1/context`. |
| Forecast freshness | **PARTIALLY IMPLEMENTED** | `freshness.live_freshness` is tested, but nothing calls it |
| Genuine end-to-end trip | **BLOCKED BY OWNER DECISION** | Needs the rules above and an accepted replay |
| Live snapshot from the scheduled run | **BLOCKED BY EXTERNAL DEPENDENCY** | Needs AWS, deferred by you. Not required for a replay-based M3 trip. |

### 2.3 Acceptance tests T01 to T21

| Tests | State |
|---|---|
| T01, T08, T09, T16 | Covered, with artificial exposure where exposure is involved |
| T02 | Rays, wrap at north and gaps covered. Night, daylight and recent shade not covered. |
| T03 | Covered except malformed answers (F14) |
| T04 | Midnight and half-hour examples covered. Past departure and date selection not covered. |
| T05, T06 | Not covered |
| T07, T15 | Backend part covered. Screen part not covered. |
| T10 | Covered except superseded records |
| T11 | Reproducibility covered. Weather point, sun and threshold content not covered. |
| T17 | Checksum and isolation covered. Reset and repeatable trip not covered. |
| T21 | Contract and bad input covered. Out-of-order responses not covered. |
| T12, T13, T18, T19 | Not covered. M4 and later. |
| T14, T20 | Optional features, not started |

## 3. Unresolved audit findings

Every MEDIUM finding was confirmed again on this baseline, by running the code or measuring the data. **None is resolved.**

| ID | Blocks starting M3? | Blocks M3 exit? | Blocks LIVE? | Stage |
|---|---|---|---|---|
| F7 | No | **Yes** | **Yes** | 1, 8 |
| F8 | No | No, if M3 exits on a replay trip | **Yes** | 3 |
| F9 | No, but blocks threshold approval | **Yes** | **Yes** | 2, 4 |
| F10 | No | **Yes** | **Yes** | 4 |
| F12 | No | **Yes** | **Yes** | 4 |
| F13 | No | **Yes** | No | 1 |
| F14 | No | **Yes** | **Yes** | 1 |
| F15 | No | **Yes** | **Yes** | 1 |
| F16 | Blocks stages that write traces | **Yes** | **Yes** | 2 |
| F17 | No | No | **Yes** | 8 |

### F7: different data can share one result ID

- **Now:** IDs depend on version names that the caller types in. The same record ID with different text, confirmation and end time gave identical trace IDs. Two contexts with different weather gave one `plan_id` for opposite verdicts. A notice dated just after a request can become usable later without changing the trace ID.
- **Why it matters:** PRD §9.2 requires that different inputs never collide. A stored result could be matched to the wrong data.
- **Resolution:** derive the context ID from content hashes of the route, mapping, terrain, weather, rules and record set. In each trace, replace the record ID with a hash of the record and add whether it counted as issued and fresh on entry. The trace part comes in stage 1. The context ID needs the context builder, so **F7 stays open until stage 8**.
- **Regression tests:** change one value in each input and expect a new ID. Repeat the same input and expect the same ID. Cover the future-dated notice.

### F8: forecast freshness is not connected

- **Now:** a snapshot has seven fields and none is a time of fetch or model run. Nothing calls `live_freshness`. A LIVE context is marked `FRESH` simply because the caller says so.
- **Why it matters:** an old forecast could be presented as current.
- **Resolution:** store fetch time and model-run time beside the snapshot, outside its content hash. Work out freshness inside the context builder at request time, and stop callers from setting it.
- **Regression tests:** 7:00:00 and 7:00:01 after the fetch, 18:00:00 and 18:00:01 after the run, missing times, future times, and a context kept between two requests.

### F9: temperature and road height

- **Now:** each segment uses the temperature given for the height of its weather point. The average road height differs from that by −245 to +142 m. Eleven segments (16.3 km) differ by more than 77 m, which is about 0.5 °C at an illustrative 6.5 °C per km. The code neither calculates nor reports this.

| Reported temperature is probably | Segments | Largest difference |
|---|---|---|
| Too **warm** (road is higher) | s003, s004, s005, s024, s034, s035 | 142 m, about 0.9 °C |
| Too cold (road is lower) | s006, s007, s014, s036, s037 | 245 m, about 1.6 °C |

- **Why it matters:** a cutoff near freezing could give the wrong tier. "Too warm" can hide a warning.
- **Resolution:** PRD §6.1 forbids an extra correction, so do not correct it. Store each segment's height difference, show it in the trace, and let you take it into account when you approve thresholds (decision D3).
- **Regression tests:** the stored difference matches a separate calculation, the trace shows it, and the temperature used is exactly the provider's.

### F10: no stored flag for weak terrain

- **Now:** 35 of 242 samples sit on patched ground. They fall in **19 of 40 segments**, and in s022, s023, s031 and s032 they cover more than half the length. This exists only in an evidence report.
- **Why it matters:** treating every weak sample as missing could make 19 segments UNKNOWN in daylight, so no full trip could ever pass. Ignoring the weakness would hide real uncertainty.
- **Resolution:** store a quality code per sample and per horizon direction. Apply the policy you choose in D4.
- **Regression tests:** flags match the source masks, a segment's weak share adds up, and the chosen policy is tested just below, at and above its limit.

### F12: tunnels

- **Now:** the shipped code has no tunnel or shade handling. The map tags 688.8 to 744.0 m (Victory Tunnel) and 6,003.7 to 6,064.3 m (Dhalli Tunnel) as tunnels. The sample at 5,956 m is about 50 m too high. It lies on a stretch named "Dhalli Tunnel" that is not tagged as one, so a rule using tags alone would miss it.
- **Why it matters:** shade calculated there would be meaningless. Road inside a tunnel has no sunlight and no direct snowfall.
- **Resolution:** list the two stretches explicitly in the terrain asset, with source map IDs, and exclude them from shade according to D5.
- **Regression tests:** both stretches are excluded, including the untagged part. The remaining sample weights still describe the segment correctly.

### F13: replay status can be edited

- **Now:** I changed a copy of the replay manifest to `ACCEPTED`, moved its dates to 1999 and deleted its limitations. It loaded without an error. The manifest also has no fixed clock, trip or expected result.
- **Why it matters:** an unapproved replay could be presented as accepted.
- **Resolution:** pin the manifest's own checksum in `data/replay/current.json`, check its dates on loading, and require `ACCEPTED` before publishing. The first two come in stage 1. The publishing check comes with the context builder in stage 8.
- **Regression tests:** any edited field is refused. A candidate cannot be published.

### F14: malformed weather answers

- **Now:** of ten malformed answers tried, seven crashed without a label (missing location, hours, units, longitude or elevation). A longitude or elevation of NaN was **accepted**. An answer dated a year too early was **accepted**.
- **Why it matters:** wrong dates would give confident results for the wrong weather.
- **Resolution:** check structure and finite numbers first, with one labelled error. Compare the returned hours with the requested period.
- **Regression tests:** every case above, plus a short period and a shifted period.

### F15: the road manifest is unprotected

- **Now:** a copy with a moved town and a failed build check loaded normally. `scripts/build_mapping.py` uses those town positions to choose weather points.
- **Why it matters:** a damaged file could assign the wrong weather to a segment.
- **Resolution:** build the mapping from `route.json`, which is already checked. Pin the manifest checksum in `data/route/current.json`. Refuse a manifest with a failed check.
- **Regression tests:** an edited position, an edited check result and a missing checksum are each refused.

### F16: the contract cannot carry M3 results

- **Now:** a trace cannot say which weather point was used, which threshold was tested, or what the sun and terrain values were. There is no outlook response. Error codes do not cover missing or damaged data. An official notice's `stale` flag describes the moment of asking, so it can say "not stale" while a segment entered later is labelled `STALE`.
- **Why it matters:** PRD §9.2 and T11 require this information.
- **Resolution:** the definitions in section 4.2. `stale` keeps its meaning, and each trace states a notice's age both at the request and on entry.
- **Regression tests:** generated types match, the old fixture remains valid apart from the added fields, and the `stale` flag keeps its meaning.

### F17: past LIVE departures

- **Now:** a LIVE trip leaving at 09:30 and requested at 20:00 the same day was assessed normally.
- **Why it matters:** PRD §3.1 and T04 require past departures to be disabled.
- **Resolution:** refuse a LIVE departure earlier than the request time, after applying the selected delay. D10 covers any allowance.
- **Regression tests:** one second before, exactly at and one second after the request time. Replays are unaffected.

### LOW findings

None blocks starting M3. L2 affects the correctness of a label, so fix it before M3 exit.

| ID | Current behaviour | Why it matters | Resolution and test | Stage |
|---|---|---|---|---|
| L2 | Reproduced: a verified OPEN is labelled `STALE` when an older notice also applies | Confusing explanation | Label OPEN by the notice that verified it. Test one fresh and one old notice. | 7 |
| L3 | Reproduced: changing the displayed pace leaves the arithmetic unchanged | The two could drift apart | Derive one from the other, or test that they agree | 1 |
| L4 | Reproduced: `Access.basis` is never read | Unused code | Remove it, or use it in the response | 7 |
| L7 | The road builder reads `access` and `motor_vehicle`, not `vehicle` or `motorcar` | A future road version could include a barred road | Read them too. Test each tag. | 4 |
| L8 | The road manifest does not record its build settings | Harder to reproduce | Add a hash of the settings. Test that it changes. | 1 |
| L10 | The raw answer behind the recorded live probe was not kept | That probe cannot be rechecked | Store the raw answer with each new snapshot (F8) | 3 |
| L12 | Indirect packages are not pinned. pytest is 9.0.2. | Builds can change. The audit reported a known vulnerability in 9.0.2. I did not recheck that today. | Pin them and update pytest. Rerun all tests. | Before deployment |
| L13 | The map download uses one public server | Download may fail. The saved extract still works. | Accept, or add a second server | Any time |
| L14 | The tagline "Know whether you can go" promises more than the PRD allows. The PRD is not in the repository. | Could mislead users | Your decision | Before publishing |
| L15 | No licence file | Needed for a public repository | Your decision | Before publishing |
| L16 | No lint, type check, build script or CI | Errors are found later | Add in M4 | M4 |

### Further gaps found in this assessment

These are not in the audit list.

| Gap | Evidence | Stage |
|---|---|---|
| **No sun calculation can run in the app.** The checked one uses `pvlib`, which is for offline use only and took about 8 ms per call here. | One full trip needs up to 1,040 distinct segment times. With 6 or 7 samples each and 4 times for recent shade, that is about 25,000 sun positions. | 5 |
| **A replay has no recorded clock.** PRD §3.1 requires a fixed reference time. | No such field in the replay manifest | 10, D7 |
| **"Publishable" is only a claim.** Nothing checks the rules behind it. | `Context.ruleset_publishable` is a plain yes/no value set by the caller | 6 |
| **The rules file cannot be read in the package.** There is no YAML reader, and only `weather.json` is packaged. | `pyproject.toml:6, 29` | 6 |
| **Missing hours inside the data are C1's job.** The engine checks only the start and end. | A stub that ignored the weather passed a trip across a missing hour. One that read it gave `INSUFFICIENT_DATA`. | 6 |
| **The first three hours have no temperature trend.** | The trend looks three hours back | 6, D2 |

## 4. Owner decisions required

**I have not proposed any threshold value.** Where I recommend an option, the reason is the PRD or a measured limit of the data.

### 4.1 Decisions

| ID | Decision | Options | My recommendation | Needed before |
|---|---|---|---|---|
| **D1** | **The numeric C1 thresholds** | You provide or approve each cutoff, with units, reason, date and what would prove it wrong (PRD §7.1) | Ask me for a sourced list of published criteria first. You choose the values. | Stage 9 |
| **D2** | **Which inputs are required** | Snowfall, three-hour trend and recent shade can each be required, optional or unused | Snowfall and trend optional, as the PRD allows. Shade may only strengthen a weather rule, never cause HIGH alone. | Stage 6 |
| **D3** | **Temperature where road height differs** | A: use the provider's value and disclose the difference. B: correct it. C: add weather points. | **A.** B and C contradict PRD §4 and §6.1. | Stage 9 |
| **D4** | **Weak terrain** | A: use it and flag it. B: treat it as missing. C: treat it as missing only above a weak share that you set. | **A or C.** B could leave 19 of 40 segments UNKNOWN in daylight. | Stage 4 |
| **D5** | **Tunnels** | A: exclude tunnel road from shade and use the rest of the segment. B: mark the segment UNKNOWN. | **A**, listing both tunnels explicitly | Stage 4 |
| **D6** | **Trees and buildings close to the road** | A: start at 30 m, as the PRD says. B: ignore the first 100 m. | **A.** Disclose that B lowers total shade from about 27% to 21% of daylight on 22 January. | Stage 4 |
| **D7** | **Replay acceptance** | The fixed clock, which trips to run, and what makes a replay acceptable | Write these down before seeing any result. Report the outcome even if nothing changes on the return trip. | Stage 10 |
| **D8** | **Uncertain January precipitation** | A: use ERA5 and show the warning. B: find another period. | **A.** Keep the note that a second source has only 46 to 70% of the amount. | Stage 10 |
| **D9** | **Which model-run time counts** | The provider publishes two run times for this model. Use the older, the newer, or one named product. | **The older**, because it cannot overstate freshness | Stage 3 |
| **D10** | **Past LIVE departures** | Refuse anything before the request time, or allow a few minutes | **Refuse**, with no allowance | Stage 8 |
| **D11** | **Contract additions** | See section 4.2 | **Decided and approved on 18 December 2026.** See section 4.2. | Stage 1 |
| **D12** | **Official road evidence** | A: launch with none and show "unverified". B: name a permitted source. | **A.** PRD §4.1 supports it. Never invent a record. | Stage 7 |
| **D13** | **Fetching live weather from your PC for testing** | Allow or not | **Allow** for internal checks only, labelled as not deployed | Stage 11 |
| **D14** | **Starting M3 while M2 is incomplete** | See section 4.3 | **Decided: approved with conditions** for stages 1 to 8 | Stage 1 |

### 4.2 Final contract proposal (D11). **Approved by the owner on 18 December 2026**

Approved on 18 December 2026 and applied to `contracts/ww.v1.schema.json` in M3. The name stays `ww.v1`.

#### Owner conditions

| Condition | How it is met |
|---|---|
| The quality label is display-only | It never decides access, exposure or whether a notice blocks. Stage 2 adds a test that changes every label and expects the same verdict. |
| An expired opening may be left out of the evidence for a segment, but its record and provenance are kept | The stored, versioned record set keeps every notice. Loading, expiry and replacement never delete or edit one. `evidence_version` identifies the set. Stage 7 adds the test. |
| `stale` keeps its meaning | It still gives the notice's age when the question was asked |
| Missing values are explained | Each null in the new types has exactly one explanation |

#### Absence reasons

Each entry in `absent_values` has three required parts: `field`, `reason` and `detail`.

| Reason | Meaning |
|---|---|
| `PROVIDER_VALUE_MISSING` | The provider answered but left this value out |
| `NOT_PROVIDED_BY_MODEL` | The weather model does not offer it. Already used by the engine. |
| `MISSING_HOUR` | There is a gap at this hour. Already used by the engine. |
| `OUTSIDE_DATA_COVERAGE` | The time is outside the data. Already used by the engine. |
| `TERRAIN_SAMPLES_INVALID` | Road samples exist, but their terrain cannot be used |
| `SOLAR_CALCULATION_UNAVAILABLE` | The sun position could not be calculated |
| `SOURCE_UNAVAILABLE` | A data source or stored file is missing or damaged |
| `NO_DAYLIGHT` | Night, so shade has no meaning. Allowed only when `light` is `NIGHT`. |
| `NO_SAMPLE_IN_DAYLIGHT` | A stored road point is in daylight, but no shade sample is, so shade cannot be measured. Only for `shade_fraction` and `daylight_length_m` together, optionally `recent_shade_fraction`, only in `DAYLIGHT`, and only when the samples are known. |
| `NOT_IMPLEMENTED` | A later M3 stage fills this. It must be gone before M3 exit. |

`ThresholdTest.absence_reason` uses the same list. A missing required input still makes the segment `UNKNOWN`.

**Which reasons fit which value.** An explanation must suit the value it explains:

| Value | Allowed reasons |
|---|---|
| `SourcePoint.weather_point_id` | `SOURCE_UNAVAILABLE`, `NOT_IMPLEMENTED` |
| `SourcePoint.grid_lon_lat`, `SourcePoint.provider_height_m` | `PROVIDER_VALUE_MISSING`, `SOURCE_UNAVAILABLE`, `NOT_IMPLEMENTED` |
| `SourcePoint.road_height_m` | `TERRAIN_SAMPLES_INVALID`, `SOURCE_UNAVAILABLE`, `NOT_IMPLEMENTED` |
| `ThresholdTest` for `temperature_2m`, `dew_point_2m`, `precipitation`, `snowfall`, `dew_point_depression` or `temperature_change_3h` | `PROVIDER_VALUE_MISSING`, `NOT_PROVIDED_BY_MODEL`, `MISSING_HOUR`, `OUTSIDE_DATA_COVERAGE`, `SOURCE_UNAVAILABLE`, `NOT_IMPLEMENTED` |
| `ThresholdTest` for `shade_fraction` or `recent_shade_fraction` | `TERRAIN_SAMPLES_INVALID`, `SOLAR_CALCULATION_UNAVAILABLE`, `NO_DAYLIGHT`, `NO_SAMPLE_IN_DAYLIGHT`, `SOURCE_UNAVAILABLE`, `NOT_IMPLEMENTED` |
| `ThresholdTest` for any other input | `SOURCE_UNAVAILABLE`, `NOT_IMPLEMENTED` |
| `SolarTerrain` values | As set out under "Solar states" and "Missing terrain evidence" below |

`ThresholdTest.input` stays free text. Its names were decided by the owner on 18 December 2026:

| Name | Source | Group |
|---|---|---|
| `temperature_2m`, `dew_point_2m`, `precipitation`, `snowfall` | PRD §6.1 request template and the draft rules file, also `config/weather.json` | Weather from the provider |
| `dew_point_depression` | Owner decision N1. PRD §6.2 "Dewpoint depression" | Weather derived from it |
| `temperature_change_3h` | Owner decision N2. PRD §6.2 "Three-hour trend" and §7.1 "three-hour temperature change" | Weather derived from it |
| `shade_fraction`, `recent_shade_fraction` | Owner decision N3. PRD §5.2, using the `SolarTerrain` field names | Shade |

**Recent daylight support** (PRD §7.1) has no name. Owner decision N4 defers it to D1, the threshold decision. Until then it is a gate only, not a named input, so any test of it can be explained only by `SOURCE_UNAVAILABLE` or `NOT_IMPLEMENTED`. The same applies to any other name a stage 6 rule might use.

#### Solar states

| Field | Meaning |
|---|---|
| `sun_altitude_deg` | Sun altitude at the segment's **midpoint** at its passage time |
| `sun_azimuth_deg` | Sun azimuth at the same midpoint and time |
| `maximum_sun_altitude_deg` | **Highest** sun altitude across **every stored road point** of the segment, both ends included, at that time |

**Only the maximum decides `light`.** The midpoint fields are independent diagnostic measurements. They may take any valid value, or be null with a reason, in every state.

| `light` | Maximum | `daylight_length_m` | `shade_fraction` |
|---|---|---|---|
| `NIGHT` | Known, 0 or below | 0 | Null, `NO_DAYLIGHT` |
| `DAYLIGHT` | Known, above 0 | Above 0, or null with a reason | Known, or null with a reason |
| `UNKNOWN` | Null | Null | Null |

**Why road points and not samples.** The shade samples are about 250 m apart, and the road can bend towards the sun between two of them. So the highest sample is not always the highest place on the road. Checked at all 730 sunrises and sunsets of 2026, on all 40 segments:

| Maximum taken over | Short of the highest place on the road by up to | Events with a false `NIGHT` |
|---|---|---|
| 242 samples (earlier draft) | 0.00117° | **28,506 of 29,200**, each for up to 0.37 s |
| 2,309 stored road points | 0.0000000002° | 0 of 29,200 |

The second row is a finite check, not a proof. The road points are already stored in the route file, at most 125.7 m apart, and both segment ends are among them.

**`light` describes the checked road points only.** A previous version of this section called the road-point check exact for the whole line. That was wrong. Between two stored points the sun can be very slightly higher than at either of them, and a counterexample exists on the real road (below). So `NIGHT` means "at or below the horizon at every stored road point". It says nothing about the places in between, although they can differ by at most the bound below.

**What the geometry does and does not prove.** Let *s* be the sun's direction, *r* a place's local vertical and *k* the sine of the altitude at which night ends. Night is *s* · *r* ≤ *k*.

1. **True for shortest lines when k ≤ 0.** Any point on the short great-circle arc between places *a* and *b* has the vertical (α*a* + β*b*) / |α*a* + β*b*|, with α, β ≥ 0. Since |α*a* + β*b*| ≤ α + β, if both ends are in night its value of *s* · *r* is at most *k*(α + β) / |α*a* + β*b*| ≤ *k*. So the point is in night too. The night side of an exact horizon (k = 0) is a hemisphere, and the claim in your review that it is not geodesically convex does not hold in that case.
2. **Not true when k > 0.** The last step needs *k* ≤ 0. The solar method subtracts up to 0.0024° for the observer standing about 6,370 km from the Earth's centre, so with true altitude, night ends at a geocentric *k* just above 0. Night then covers slightly more than a hemisphere, and the argument fails.
3. **Not true for the stored road.** The route file joins points by straight lines in longitude and latitude, as GeoJSON does. Those are not great circles. At this latitude such a line bows slightly away from the great circle through the same ends.

**Counterexample.** Segment `r1.s012`, between the stored points (77.285407, 31.091438) and (77.285794, 31.090773), 82 m apart. With the sun's declination at −22.5°, a possible winter value, the sun can be 0.00000000029° below the horizon at both points and 0.00000000029° above it halfway between. That is about 0.03 mm of road, or 0.0000001 s of the sun's movement. The same happens with light bending, with night ending at −0.5712° instead of 0°.

**Bound between two stored points.** Write *h*(*t*) = *s* · *r*(*t*) along the line, *t* from 0 to 1. Let *L* and *P* be the changes in longitude and latitude in radians, and *φ* the latitude.

- If *h* has an interior maximum, the nearer end is at most half the line away. So *h*(max) − *h*(end) ≤ ⅛ max(−*h*″).
- For a line straight in longitude and latitude, *r*″ = −ω²*r* + *T*. Here ω² = *L*² cos²*φ* + *P*² is the rate at which the vertical turns, and |*T*| = *L* sin *φ* √(*L*² cos²*φ* + 4*P*²) is the line's bow away from a great circle.
- So −*h*″ ≤ ω² max(*h*, 0) + |*T*|. The observer-distance term adds ω² × 0.000044 at most.

**Excess ≤ (|*T*| + ω² (max(*k*, 0) + 0.000044)) / (8 − ω²)**, applied with the smallest latitude for ω and the largest for sin *φ*:

| Case | Largest excess |
|---|---|
| Real route, all 2,308 intervals, worst sun direction | 0.0000000018° found, bound 0.0000000020° |
| Any interval up to 125.7 m, the longest stored now | 0.0000000020° |
| Any interval up to 2,000 m, the longest segment the builder allows | 0.0000005° |

None of the 2,308 intervals exceeded its bound.

**Light bending.** Our only use of it so far is `scripts/validate_terrain.py`, which calls `pvlib` with its defaults: 1,013.25 hPa, 12 °C and 0.5667° at the horizon. Apparent altitude is then the true altitude plus a correction, applied only when the true altitude is −0.8333° or more. With these settings it never lowers a higher sun:

- Below −0.8333° nothing is added.
- At −0.8333° the correction jumps up by 0.616°. That is upward.
- Above it, the correction falls more slowly than the altitude rises. Its rate of change is at most 1.02/60 × π/180 × csc²(1.575°) × (1 − 10.3 / 4.28²) ≈ 0.17 per degree, which is less than 1.

So apparent altitude 0 matches one true altitude: −0.5712° here. Then *k* is negative, and point 1 holds on great circles. Point 3 still applies to the stored road, and the counterexample above holds. The crossing moves with the settings, for example to −0.4576° at 760 hPa and −15 °C. This holds only if every point in a segment uses the same pressure and temperature. `pvlib` would otherwise vary them with height.

PRD §5.2 says "astronomical horizon". It does not say whether to bend light. Stage 5 must choose, and record the choice in `shade_config_version`. The rule for `light` is the same either way.

**If you want a guarantee for every place.** One option is to call a segment `NIGHT` only if its highest road-point altitude, plus each interval's bound, is still at or below 0. This proposal does not do that. It would add a derived margin to a classification whose own inputs, the map and the solar method, are far less certain than 0.0000000020°.

**What `light` does not say.** It describes one instant: the passage time at the middle of the segment. A vehicle takes up to 111 s to reach the middle of the longest segment, and near the horizon the sun moves up to 0.21° per minute. So it is not a statement about the whole drive through the segment. It describes the mapped road and a calculated sun, not an observation.

**Shade still uses samples**, as PRD §5.2 says. If a stored road point is in daylight but no sample is, `light` is `DAYLIGHT`. Then `shade_fraction`, `daylight_length_m` and `recent_shade_fraction` are null, and the first two must be explained by `NO_SAMPLE_IN_DAYLIGHT`. Samples in night are left out of the shade fraction.

**The geometric bound.** An earlier draft used 0.0090° per km to compare two places. It covers only the difference in true sun altitude between two places at one instant. It does not cover the solar method, light bending, map accuracy or time. It is not needed for the rule above.

| Use of the bound | Distance | Largest difference |
|---|---|---|
| Midpoint to any sample, longest allowed segment | 1,000 m | 0.0090° |
| Any place on the road to its nearest sample, current route | 135 m | 0.0012° |
| The same, for any segment the route builder allows | 141 m | 0.0013° |

The samples are not exactly 250 m apart. The builder rounds to a whole number of samples, so the longest spacing is 269.9 m now and could reach 281 m. The earlier figure of 0.0011° assumed 250 m and was too small.

One point remains for stage 5: whether altitude includes the bending of light near the horizon. The PRD does not say. The same choice must be used for `light` and for shade.

#### Missing terrain evidence

A zero means "measured, and none found". The schema refuses it when nothing was measured:

| When | These must be null |
|---|---|
| `samples_valid` is 0 | `shade_fraction`, `recent_shade_fraction` and `weak_terrain_fraction`, the last explained by `TERRAIN_SAMPLES_INVALID` |
| `samples_valid` is null | The same three |
| It is `DAYLIGHT`, and `samples_valid` is 0 or null | `daylight_length_m` |
| `samples_total` is null | `samples_valid` |
| `terrain_version` is null | The same three, and `samples_valid`. `excluded_tunnel_length_m` must be left out. |
| `shade_config_version` is null | Both shade fractions |
| `daylight_length_m` is null | `shade_fraction` |
| It is `DAYLIGHT` and `shade_fraction` is null | `recent_shade_fraction`, because the passage is one of its four times |

Also, `samples_total` is at least 1, `daylight_length_m` is never 0 in `DAYLIGHT`, and `NO_DAYLIGHT` can explain only a shade value.

#### Several notices on one segment

A segment can have a closure, a restriction and an opening at once. All of them are listed, whether they support or contradict the result, and a conflict is never reduced to one notice.

| Rule | Definition |
|---|---|
| Which notices | `evidence_freshness` has exactly those in the trace's `evidence_record_ids` |
| When a notice is listed | It covers this segment and direction, and it is either in force during the passage or is a closure or restriction that ended before entry |
| Replacements | From stage 7, a listed notice's replacements are listed too |
| Expired openings | An opening that ended before entry is not evidence for the segment. Its original record stays in the stored set. |
| Duplicates | Never. Record IDs must be unique in the loaded set. |
| None | An empty list means that no notice applies here. It never means open. |

**Order.** Every list below has one fixed order, so loading notices in a different order changes nothing.

| List | Order |
|---|---|
| `evidence_record_ids`, `evidence_freshness`, `official_records`, `superseded_by` | Record ID, ascending, comparing character codes |
| `segment_ids` | Along the road from Shimla |
| `directions` | `INCREASING_CHAINAGE` first |
| `vehicle_applicability` | Vehicle group, ascending, comparing character codes |
| `threshold_tests` | Rule order in the rules file, then input order within the rule |
| `absent_values` | Field order in the type |

**Today:** `official_records` already has a fixed order. `evidence_record_ids` does not: it follows load order, which can also change the trace ID. Stage 1 fixes this.

#### The complete `OfficialRecord`

| Field | Type | Status | Required | Meaning | PRD §9.1 item |
|---|---|---|---|---|---|
| `record_id` | Id | Kept | Yes | Identifier | Identifier |
| `kind` | RecordKind | Kept | Yes | What the notice does | Restriction |
| `authority` | string | Kept | Yes | Who issued it | Authority |
| `reference` | string | Kept | Yes | Link or identifier at the source | Source link or identifier |
| `text` | string | Kept | Yes | The source's own wording | Restriction text |
| `published_utc` | UtcInstant | Kept | Yes | When it was published | Published time |
| `confirmed_utc` | UtcInstant | Kept | Yes | Latest confirmation | Latest confirmation (§4) |
| `start_utc` | UtcInstant | Kept | Yes | When it takes effect | Validity bounds |
| `end_utc` | NullableUtc | Kept | Yes | When it stops applying. Null means the source gives no end. | Validity bounds |
| `provenance` | Provenance | Kept | Yes | Real, historical or simulated | Provenance |
| `stale` | boolean | Kept | Yes | 12 hours old or more **when the question was asked**. Unchanged. | Stale flag |
| `ingested_utc` | UtcInstant | New | Yes | When WinterWay stored it | Ingested time |
| `segment_ids` | list of Id | New | Yes | All road segments it covers, in road order | Aligned segment IDs |
| `directions` | list of Direction | New | Yes | Directions it applies to | Direction |
| `directions_stated` | boolean | New | Yes | Whether the source gave the direction | Direction, without loss |
| `vehicle_applicability` | list of VehicleApplicability | New | Yes | Every vehicle group the source names, with its effect | Vehicle applicability, without loss |
| `vehicle_effect` | `BLOCKS`, `PERMITS`, `UNRESOLVED`, `NOT_APPLICABLE` | New | Yes | Effect on the vehicle in this request | Vehicle applicability |
| `superseded_by` | list of Id | New | Yes | Notices that replace it | Superseding record |
| `spatial_match` | `CERTAIN`, `UNCERTAIN` | New | Yes | Whether the location match is certain | Uncertain spatial matching |
| `verification` | `VERIFIED`, `UNVERIFIED` | New | Yes | Whether the source was checked | Verification |
| `quality` | `FRESH`, `STALE`, `CONTESTED`, `INSUFFICIENT` | New | Yes | Quality of this notice when asked | Quality |
| `time_interpretation` | string | New | Yes | How times and dates were read | Time interpretation |
| `stale_from_utc` | UtcInstant | New | **Optional** | Last confirmation plus 12 hours | None. Diagnostic. |

`OfficialRecord` has 23 fields: 11 kept exactly as they are, 11 new and required, and 1 optional.

**Direction.** `directions` lists one or both ways. If the source gives no direction, the notice is treated as covering both, and `directions_stated` is false. A reader can therefore tell a stated "both ways" from an assumption. The schema refuses to narrow an unstated direction to one way.

**Vehicles.** `vehicle_applicability` keeps every vehicle group the source names, in its own words. `vehicle_effect` is the answer for the vehicle in this request. The app supports only `UNSPECIFIED`, so a notice about "heavy vehicles" gives `UNRESOLVED` and is never assumed to permit. No vehicle categories are invented.

**Quality.** It is judged when the question was asked, using the first rule that fits:

| Quality | When |
|---|---|
| `INSUFFICIENT` | The notice is unverified, or its location is uncertain |
| `CONTESTED` | It is an opening or closure that conflicts with the other kind on the same segment, direction and time |
| `STALE` | `stale` is true |
| `FRESH` | None of the above |

The PRD lists these values but gives no order. You approved this order for display only. Any later rule about unverified or uncertain notices must use `verification` and `spatial_match`, never this label. Simulated notices are unverified, so they show `INSUFFICIENT` as well as `SIMULATED`.

#### Required and optional fields

| Type | Required | Optional diagnostic |
|---|---|---|
| `Trace` | `trace_id`, `context_id`, `leg`, `segment_id`, `direction`, `entry_utc`, `passage_utc`, `exit_utc`, `inputs`, `triggered_rule_ids`, `omitted_rules`, `missing`, `evidence_record_ids`, `effect`, `source_point`, `threshold_tests`, `solar_terrain`, `evidence_freshness` | None |
| `AbsentValue` | `field`, `reason`, `detail` | None |
| `SourcePoint` | `weather_point_id`, `grid_lon_lat`, `provider_height_m`, `road_height_m`, `absent_values` | `height_difference_m` |
| `ThresholdTest` | `rule_id`, `input`, `value`, `operator`, `threshold`, `unit`, `met`, `absence_reason` | None |
| `SolarTerrain` | `light`, `sun_altitude_deg`, `sun_azimuth_deg`, `maximum_sun_altitude_deg`, `shade_fraction`, `recent_shade_fraction`, `daylight_length_m`, `samples_total`, `samples_valid`, `weak_terrain_fraction`, `terrain_version`, `shade_config_version`, `absent_values` | `excluded_tunnel_length_m` |
| `EvidenceFreshness` | `record_id`, `stale_at_request`, `stale_at_entry` | None |
| `VehicleApplicability` | `vehicle_class`, `effect` | None |
| `OfficialRecord` | The 22 fields marked Yes above | `stale_from_utc` |
| `ErrorResponse` | `code`, `message`, `field`, `allowed_values`, `correlation_id` | None |

A diagnostic is left out when there is no evidence for it. It is never null, and it may not change a tier, an access result or a verdict.

**PRD basis:** source point §5.1, §6.1, §9.2, §11.2 and T11. Threshold tests §7.1, §11.2, T06 and T11. Sun and terrain §5.2, §9.2, §11.2, T02 and T11. Notice freshness: your D11 condition. Errors §6.4, §11.3 and T17. Showing `road_height_m` in the trace is my reading of §5.1, which asks only for segment elevation to be recorded.

#### Exact definitions: new types and `OfficialRecord`

These go into `$defs` in `contracts/ww.v1.schema.json`. `OfficialRecord` is complete and replaces the existing definition. The others are new.

```json
{
  "AbsenceReason": {
    "enum": ["PROVIDER_VALUE_MISSING", "NOT_PROVIDED_BY_MODEL", "MISSING_HOUR", "OUTSIDE_DATA_COVERAGE", "TERRAIN_SAMPLES_INVALID", "SOLAR_CALCULATION_UNAVAILABLE", "SOURCE_UNAVAILABLE", "NO_DAYLIGHT", "NO_SAMPLE_IN_DAYLIGHT", "NOT_IMPLEMENTED"]
  },
  "AbsentValue": {
    "type": "object",
    "additionalProperties": false,
    "required": ["field", "reason", "detail"],
    "properties": {"field": {"type": "string", "minLength": 1}, "reason": {"$ref": "#/$defs/AbsenceReason"}, "detail": {"type": "string", "minLength": 1}},
    "description": "Why one value in the same object is null."
  },
  "SourcePoint": {
    "type": "object",
    "additionalProperties": false,
    "required": ["weather_point_id", "grid_lon_lat", "provider_height_m", "road_height_m", "absent_values"],
    "properties": {
      "weather_point_id": {"$ref": "#/$defs/NullableId"},
      "grid_lon_lat": {"type": ["array", "null"], "items": {"type": "number"}, "minItems": 2, "maxItems": 2},
      "provider_height_m": {"type": ["number", "null"]},
      "road_height_m": {"type": ["number", "null"]},
      "absent_values": {"type": "array", "items": {"$ref": "#/$defs/AbsentValue"}},
      "height_difference_m": {"type": "number", "description": "Diagnostic. Road height minus provider height. Left out unless both heights are known. Never used to correct a temperature."}
    },
    "allOf": [
      {
        "if": {"required": ["weather_point_id"], "properties": {"weather_point_id": {"type": "null"}}},
        "then": {"properties": {"absent_values": {"contains": {"required": ["field"], "properties": {"field": {"const": "weather_point_id"}}}, "maxContains": 1}}},
        "else": {"properties": {"absent_values": {"not": {"contains": {"required": ["field"], "properties": {"field": {"const": "weather_point_id"}}}}}}}
      },
      {
        "if": {"required": ["grid_lon_lat"], "properties": {"grid_lon_lat": {"type": "null"}}},
        "then": {"properties": {"absent_values": {"contains": {"required": ["field"], "properties": {"field": {"const": "grid_lon_lat"}}}, "maxContains": 1}}},
        "else": {"properties": {"absent_values": {"not": {"contains": {"required": ["field"], "properties": {"field": {"const": "grid_lon_lat"}}}}}}}
      },
      {
        "if": {"required": ["provider_height_m"], "properties": {"provider_height_m": {"type": "null"}}},
        "then": {"properties": {"absent_values": {"contains": {"required": ["field"], "properties": {"field": {"const": "provider_height_m"}}}, "maxContains": 1}}},
        "else": {"properties": {"absent_values": {"not": {"contains": {"required": ["field"], "properties": {"field": {"const": "provider_height_m"}}}}}}}
      },
      {
        "if": {"required": ["road_height_m"], "properties": {"road_height_m": {"type": "null"}}},
        "then": {"properties": {"absent_values": {"contains": {"required": ["field"], "properties": {"field": {"const": "road_height_m"}}}, "maxContains": 1}}},
        "else": {"properties": {"absent_values": {"not": {"contains": {"required": ["field"], "properties": {"field": {"const": "road_height_m"}}}}}}}
      },
      {"if": {"required": ["absent_values"]}, "then": {"properties": {"absent_values": {"items": {"properties": {"field": {"enum": ["weather_point_id", "grid_lon_lat", "provider_height_m", "road_height_m"]}}}}}}},
      {
        "if": {"required": ["absent_values"]},
        "then": {"properties": {"absent_values": {"not": {"contains": {"required": ["field", "reason"], "properties": {"field": {"const": "weather_point_id"}, "reason": {"not": {"enum": ["SOURCE_UNAVAILABLE", "NOT_IMPLEMENTED"]}}}}}}}}
      },
      {
        "if": {"required": ["absent_values"]},
        "then": {
          "properties": {"absent_values": {"not": {"contains": {"required": ["field", "reason"], "properties": {"field": {"const": "grid_lon_lat"}, "reason": {"not": {"enum": ["PROVIDER_VALUE_MISSING", "SOURCE_UNAVAILABLE", "NOT_IMPLEMENTED"]}}}}}}}
        }
      },
      {
        "if": {"required": ["absent_values"]},
        "then": {
          "properties": {"absent_values": {"not": {"contains": {"required": ["field", "reason"], "properties": {"field": {"const": "provider_height_m"}, "reason": {"not": {"enum": ["PROVIDER_VALUE_MISSING", "SOURCE_UNAVAILABLE", "NOT_IMPLEMENTED"]}}}}}}}
        }
      },
      {
        "if": {"required": ["absent_values"]},
        "then": {
          "properties": {"absent_values": {"not": {"contains": {"required": ["field", "reason"], "properties": {"field": {"const": "road_height_m"}, "reason": {"not": {"enum": ["TERRAIN_SAMPLES_INVALID", "SOURCE_UNAVAILABLE", "NOT_IMPLEMENTED"]}}}}}}}
        }
      },
      {"if": {"required": ["height_difference_m"]}, "then": {"properties": {"provider_height_m": {"type": "number"}, "road_height_m": {"type": "number"}}}}
    ]
  },
  "ThresholdTest": {
    "type": "object",
    "additionalProperties": false,
    "required": ["rule_id", "input", "value", "operator", "threshold", "unit", "met", "absence_reason"],
    "properties": {
      "rule_id": {"$ref": "#/$defs/Id"},
      "input": {"type": "string", "minLength": 1},
      "value": {"type": ["number", "null"]},
      "operator": {"enum": ["<", "<=", ">", ">="]},
      "threshold": {"type": "number"},
      "unit": {"type": "string", "minLength": 1},
      "met": {"type": ["boolean", "null"]},
      "absence_reason": {"anyOf": [{"$ref": "#/$defs/AbsenceReason"}, {"type": "null"}]}
    },
    "if": {"required": ["value"], "properties": {"value": {"type": "null"}}},
    "then": {"properties": {"met": {"type": "null"}, "absence_reason": {"type": "string"}}},
    "else": {"properties": {"met": {"type": "boolean"}, "absence_reason": {"type": "null"}}},
    "allOf": [
      {
        "if": {"required": ["input"], "properties": {"input": {"enum": ["temperature_2m", "dew_point_2m", "precipitation", "snowfall", "dew_point_depression", "temperature_change_3h"]}}},
        "then": {"properties": {"absence_reason": {"anyOf": [{"enum": ["PROVIDER_VALUE_MISSING", "NOT_PROVIDED_BY_MODEL", "MISSING_HOUR", "OUTSIDE_DATA_COVERAGE", "SOURCE_UNAVAILABLE", "NOT_IMPLEMENTED"]}, {"type": "null"}]}}}
      },
      {
        "if": {"required": ["input"], "properties": {"input": {"enum": ["shade_fraction", "recent_shade_fraction"]}}},
        "then": {"properties": {"absence_reason": {"anyOf": [{"enum": ["TERRAIN_SAMPLES_INVALID", "SOLAR_CALCULATION_UNAVAILABLE", "NO_DAYLIGHT", "NO_SAMPLE_IN_DAYLIGHT", "SOURCE_UNAVAILABLE", "NOT_IMPLEMENTED"]}, {"type": "null"}]}}}
      },
      {
        "if": {"required": ["input"], "properties": {"input": {"not": {"enum": ["temperature_2m", "dew_point_2m", "precipitation", "snowfall", "dew_point_depression", "temperature_change_3h", "shade_fraction", "recent_shade_fraction"]}}}},
        "then": {"properties": {"absence_reason": {"anyOf": [{"enum": ["SOURCE_UNAVAILABLE", "NOT_IMPLEMENTED"]}, {"type": "null"}]}}}
      }
    ]
  },
  "SolarTerrain": {
    "type": "object",
    "additionalProperties": false,
    "required": [
      "light",
      "sun_altitude_deg",
      "sun_azimuth_deg",
      "maximum_sun_altitude_deg",
      "shade_fraction",
      "recent_shade_fraction",
      "daylight_length_m",
      "samples_total",
      "samples_valid",
      "weak_terrain_fraction",
      "terrain_version",
      "shade_config_version",
      "absent_values"
    ],
    "properties": {
      "light": {
        "enum": ["NIGHT", "DAYLIGHT", "UNKNOWN"],
        "description": "For the segment's stored road points, both ends included, at one instant, its passage time. Decided by maximum_sun_altitude_deg alone. NIGHT: the sun is at or below the horizon at every stored road point. DAYLIGHT: it is above the horizon at one or more. UNKNOWN: the maximum is not known. Says nothing about places between stored points."
      },
      "sun_altitude_deg": {"type": ["number", "null"], "minimum": -90, "maximum": 90, "description": "Diagnostic measurement. Sun altitude at the segment's midpoint at its passage time. Never decides light."},
      "sun_azimuth_deg": {"type": ["number", "null"], "minimum": 0, "exclusiveMaximum": 360, "description": "Diagnostic measurement. Sun azimuth at the segment's midpoint at its passage time. Never decides light."},
      "maximum_sun_altitude_deg": {"type": ["number", "null"], "minimum": -90, "maximum": 90, "description": "Highest sun altitude across every stored road point of the segment, both ends included, at its passage time. Not limited to the shade samples."},
      "shade_fraction": {"type": ["number", "null"], "minimum": 0, "maximum": 1},
      "recent_shade_fraction": {"type": ["number", "null"], "minimum": 0, "maximum": 1},
      "daylight_length_m": {"anyOf": [{"$ref": "#/$defs/Metres"}, {"type": "null"}]},
      "samples_total": {"type": ["integer", "null"], "minimum": 1},
      "samples_valid": {"type": ["integer", "null"], "minimum": 0},
      "weak_terrain_fraction": {"type": ["number", "null"], "minimum": 0, "maximum": 1, "description": "Share of the usable samples' road length that rests on patched terrain. 0 means measured and none found."},
      "terrain_version": {"type": ["string", "null"], "minLength": 1},
      "shade_config_version": {"type": ["string", "null"], "minLength": 1},
      "absent_values": {"type": "array", "items": {"$ref": "#/$defs/AbsentValue"}},
      "excluded_tunnel_length_m": {"$ref": "#/$defs/Metres", "description": "Diagnostic. Road left out of the shade calculation because it is in a tunnel. Left out unless tunnels were checked; 0 means checked and none found."}
    },
    "allOf": [
      {
        "if": {"required": ["sun_altitude_deg"], "properties": {"sun_altitude_deg": {"type": "null"}}},
        "then": {"properties": {"absent_values": {"contains": {"required": ["field"], "properties": {"field": {"const": "sun_altitude_deg"}}}, "maxContains": 1}}},
        "else": {"properties": {"absent_values": {"not": {"contains": {"required": ["field"], "properties": {"field": {"const": "sun_altitude_deg"}}}}}}}
      },
      {
        "if": {"required": ["sun_azimuth_deg"], "properties": {"sun_azimuth_deg": {"type": "null"}}},
        "then": {"properties": {"absent_values": {"contains": {"required": ["field"], "properties": {"field": {"const": "sun_azimuth_deg"}}}, "maxContains": 1}}},
        "else": {"properties": {"absent_values": {"not": {"contains": {"required": ["field"], "properties": {"field": {"const": "sun_azimuth_deg"}}}}}}}
      },
      {
        "if": {"required": ["maximum_sun_altitude_deg"], "properties": {"maximum_sun_altitude_deg": {"type": "null"}}},
        "then": {"properties": {"absent_values": {"contains": {"required": ["field"], "properties": {"field": {"const": "maximum_sun_altitude_deg"}}}, "maxContains": 1}}},
        "else": {"properties": {"absent_values": {"not": {"contains": {"required": ["field"], "properties": {"field": {"const": "maximum_sun_altitude_deg"}}}}}}}
      },
      {
        "if": {"required": ["shade_fraction"], "properties": {"shade_fraction": {"type": "null"}}},
        "then": {"properties": {"absent_values": {"contains": {"required": ["field"], "properties": {"field": {"const": "shade_fraction"}}}, "maxContains": 1}}},
        "else": {"properties": {"absent_values": {"not": {"contains": {"required": ["field"], "properties": {"field": {"const": "shade_fraction"}}}}}}}
      },
      {
        "if": {"required": ["recent_shade_fraction"], "properties": {"recent_shade_fraction": {"type": "null"}}},
        "then": {"properties": {"absent_values": {"contains": {"required": ["field"], "properties": {"field": {"const": "recent_shade_fraction"}}}, "maxContains": 1}}},
        "else": {"properties": {"absent_values": {"not": {"contains": {"required": ["field"], "properties": {"field": {"const": "recent_shade_fraction"}}}}}}}
      },
      {
        "if": {"required": ["daylight_length_m"], "properties": {"daylight_length_m": {"type": "null"}}},
        "then": {"properties": {"absent_values": {"contains": {"required": ["field"], "properties": {"field": {"const": "daylight_length_m"}}}, "maxContains": 1}}},
        "else": {"properties": {"absent_values": {"not": {"contains": {"required": ["field"], "properties": {"field": {"const": "daylight_length_m"}}}}}}}
      },
      {
        "if": {"required": ["samples_total"], "properties": {"samples_total": {"type": "null"}}},
        "then": {"properties": {"absent_values": {"contains": {"required": ["field"], "properties": {"field": {"const": "samples_total"}}}, "maxContains": 1}}},
        "else": {"properties": {"absent_values": {"not": {"contains": {"required": ["field"], "properties": {"field": {"const": "samples_total"}}}}}}}
      },
      {
        "if": {"required": ["samples_valid"], "properties": {"samples_valid": {"type": "null"}}},
        "then": {"properties": {"absent_values": {"contains": {"required": ["field"], "properties": {"field": {"const": "samples_valid"}}}, "maxContains": 1}}},
        "else": {"properties": {"absent_values": {"not": {"contains": {"required": ["field"], "properties": {"field": {"const": "samples_valid"}}}}}}}
      },
      {
        "if": {"required": ["weak_terrain_fraction"], "properties": {"weak_terrain_fraction": {"type": "null"}}},
        "then": {"properties": {"absent_values": {"contains": {"required": ["field"], "properties": {"field": {"const": "weak_terrain_fraction"}}}, "maxContains": 1}}},
        "else": {"properties": {"absent_values": {"not": {"contains": {"required": ["field"], "properties": {"field": {"const": "weak_terrain_fraction"}}}}}}}
      },
      {
        "if": {"required": ["terrain_version"], "properties": {"terrain_version": {"type": "null"}}},
        "then": {"properties": {"absent_values": {"contains": {"required": ["field"], "properties": {"field": {"const": "terrain_version"}}}, "maxContains": 1}}},
        "else": {"properties": {"absent_values": {"not": {"contains": {"required": ["field"], "properties": {"field": {"const": "terrain_version"}}}}}}}
      },
      {
        "if": {"required": ["shade_config_version"], "properties": {"shade_config_version": {"type": "null"}}},
        "then": {"properties": {"absent_values": {"contains": {"required": ["field"], "properties": {"field": {"const": "shade_config_version"}}}, "maxContains": 1}}},
        "else": {"properties": {"absent_values": {"not": {"contains": {"required": ["field"], "properties": {"field": {"const": "shade_config_version"}}}}}}}
      },
      {
        "if": {"required": ["absent_values"]},
        "then": {
          "properties": {
            "absent_values": {
              "items": {
                "properties": {
                  "field": {
                    "enum": [
                      "sun_altitude_deg",
                      "sun_azimuth_deg",
                      "maximum_sun_altitude_deg",
                      "shade_fraction",
                      "recent_shade_fraction",
                      "daylight_length_m",
                      "samples_total",
                      "samples_valid",
                      "weak_terrain_fraction",
                      "terrain_version",
                      "shade_config_version"
                    ]
                  }
                }
              }
            }
          }
        }
      },
      {
        "if": {"required": ["light"], "properties": {"light": {"const": "NIGHT"}}},
        "then": {
          "properties": {
            "maximum_sun_altitude_deg": {"type": "number", "maximum": 0},
            "daylight_length_m": {"const": 0},
            "shade_fraction": {"type": "null"},
            "absent_values": {"contains": {"required": ["field", "reason"], "properties": {"field": {"const": "shade_fraction"}, "reason": {"const": "NO_DAYLIGHT"}}}}
          }
        }
      },
      {"if": {"required": ["light"], "properties": {"light": {"const": "DAYLIGHT"}}}, "then": {"properties": {"maximum_sun_altitude_deg": {"type": "number", "exclusiveMinimum": 0}, "daylight_length_m": {"not": {"const": 0}}}}},
      {
        "if": {"required": ["light"], "properties": {"light": {"const": "UNKNOWN"}}},
        "then": {"properties": {"maximum_sun_altitude_deg": {"type": "null"}, "daylight_length_m": {"type": "null"}, "shade_fraction": {"type": "null"}, "recent_shade_fraction": {"type": "null"}}}
      },
      {
        "if": {"required": ["samples_valid"], "properties": {"samples_valid": {"const": 0}}},
        "then": {
          "properties": {
            "shade_fraction": {"type": "null"},
            "recent_shade_fraction": {"type": "null"},
            "weak_terrain_fraction": {"type": "null"},
            "absent_values": {"contains": {"required": ["field", "reason"], "properties": {"field": {"const": "weak_terrain_fraction"}, "reason": {"const": "TERRAIN_SAMPLES_INVALID"}}}}
          }
        }
      },
      {
        "if": {"required": ["samples_valid"], "properties": {"samples_valid": {"type": "null"}}},
        "then": {"properties": {"shade_fraction": {"type": "null"}, "recent_shade_fraction": {"type": "null"}, "weak_terrain_fraction": {"type": "null"}}}
      },
      {"if": {"required": ["light", "samples_valid"], "properties": {"light": {"const": "DAYLIGHT"}, "samples_valid": {"enum": [0, null]}}}, "then": {"properties": {"daylight_length_m": {"type": "null"}}}},
      {"if": {"required": ["samples_total"], "properties": {"samples_total": {"type": "null"}}}, "then": {"properties": {"samples_valid": {"type": "null"}}}},
      {
        "if": {"required": ["terrain_version"], "properties": {"terrain_version": {"type": "null"}}},
        "then": {"properties": {"samples_valid": {"type": "null"}, "shade_fraction": {"type": "null"}, "recent_shade_fraction": {"type": "null"}, "weak_terrain_fraction": {"type": "null"}}, "not": {"required": ["excluded_tunnel_length_m"]}}
      },
      {"if": {"required": ["shade_config_version"], "properties": {"shade_config_version": {"type": "null"}}}, "then": {"properties": {"shade_fraction": {"type": "null"}, "recent_shade_fraction": {"type": "null"}}}},
      {"if": {"required": ["daylight_length_m"], "properties": {"daylight_length_m": {"type": "null"}}}, "then": {"properties": {"shade_fraction": {"type": "null"}}}},
      {"if": {"required": ["light", "shade_fraction"], "properties": {"light": {"const": "DAYLIGHT"}, "shade_fraction": {"type": "null"}}}, "then": {"properties": {"recent_shade_fraction": {"type": "null"}}}},
      {
        "if": {"required": ["light"], "properties": {"light": {"enum": ["NIGHT", "UNKNOWN"]}}},
        "then": {"properties": {"absent_values": {"not": {"contains": {"required": ["reason"], "properties": {"reason": {"const": "NO_SAMPLE_IN_DAYLIGHT"}}}}}}}
      },
      {
        "if": {"required": ["absent_values"]},
        "then": {
          "properties": {
            "absent_values": {"not": {"contains": {"required": ["field", "reason"], "properties": {"field": {"not": {"enum": ["shade_fraction", "recent_shade_fraction", "daylight_length_m"]}}, "reason": {"const": "NO_SAMPLE_IN_DAYLIGHT"}}}}}
          }
        }
      },
      {
        "if": {"required": ["absent_values"], "properties": {"absent_values": {"contains": {"required": ["field", "reason"], "properties": {"field": {"const": "shade_fraction"}, "reason": {"const": "NO_SAMPLE_IN_DAYLIGHT"}}}}}},
        "then": {"properties": {"absent_values": {"contains": {"required": ["field", "reason"], "properties": {"field": {"const": "daylight_length_m"}, "reason": {"const": "NO_SAMPLE_IN_DAYLIGHT"}}}}}}
      },
      {
        "if": {"required": ["absent_values"], "properties": {"absent_values": {"contains": {"required": ["field", "reason"], "properties": {"field": {"const": "daylight_length_m"}, "reason": {"const": "NO_SAMPLE_IN_DAYLIGHT"}}}}}},
        "then": {"properties": {"absent_values": {"contains": {"required": ["field", "reason"], "properties": {"field": {"const": "shade_fraction"}, "reason": {"const": "NO_SAMPLE_IN_DAYLIGHT"}}}}}}
      },
      {
        "if": {"required": ["absent_values"], "properties": {"absent_values": {"contains": {"required": ["field", "reason"], "properties": {"field": {"const": "recent_shade_fraction"}, "reason": {"const": "NO_SAMPLE_IN_DAYLIGHT"}}}}}},
        "then": {"properties": {"absent_values": {"contains": {"required": ["field", "reason"], "properties": {"field": {"const": "shade_fraction"}, "reason": {"const": "NO_SAMPLE_IN_DAYLIGHT"}}}}}}
      },
      {
        "if": {"required": ["samples_total"], "properties": {"samples_total": {"type": "null"}}},
        "then": {"properties": {"absent_values": {"not": {"contains": {"required": ["reason"], "properties": {"reason": {"const": "NO_SAMPLE_IN_DAYLIGHT"}}}}}}}
      },
      {
        "if": {"required": ["light"], "properties": {"light": {"enum": ["DAYLIGHT", "UNKNOWN"]}}},
        "then": {"properties": {"absent_values": {"not": {"contains": {"required": ["reason"], "properties": {"reason": {"const": "NO_DAYLIGHT"}}}}}}}
      },
      {
        "if": {"required": ["absent_values"]},
        "then": {"properties": {"absent_values": {"not": {"contains": {"required": ["field", "reason"], "properties": {"field": {"not": {"enum": ["shade_fraction", "recent_shade_fraction"]}}, "reason": {"const": "NO_DAYLIGHT"}}}}}}}
      }
    ]
  },
  "EvidenceFreshness": {
    "type": "object",
    "additionalProperties": false,
    "required": ["record_id", "stale_at_request", "stale_at_entry"],
    "properties": {
      "record_id": {"$ref": "#/$defs/Id"},
      "stale_at_request": {"type": "boolean", "description": "12 hours old or more when the question was asked."},
      "stale_at_entry": {"type": "boolean", "description": "12 hours old or more when asked, or on entry to this segment. A stale closure or restriction still applies."}
    },
    "if": {"required": ["stale_at_request"], "properties": {"stale_at_request": {"const": true}}},
    "then": {"properties": {"stale_at_entry": {"const": true}}}
  },
  "VehicleApplicability": {"type": "object", "additionalProperties": false, "required": ["vehicle_class", "effect"], "properties": {"vehicle_class": {"type": "string", "minLength": 1}, "effect": {"enum": ["BLOCKS", "PERMITS", "UNRESOLVED"]}}},
  "OfficialRecord": {
    "type": "object",
    "additionalProperties": false,
    "required": [
      "record_id",
      "kind",
      "authority",
      "reference",
      "text",
      "published_utc",
      "confirmed_utc",
      "start_utc",
      "end_utc",
      "provenance",
      "stale",
      "ingested_utc",
      "segment_ids",
      "directions",
      "directions_stated",
      "vehicle_applicability",
      "vehicle_effect",
      "superseded_by",
      "spatial_match",
      "verification",
      "quality",
      "time_interpretation"
    ],
    "properties": {
      "record_id": {"$ref": "#/$defs/Id"},
      "kind": {"$ref": "#/$defs/RecordKind"},
      "authority": {"type": "string"},
      "reference": {"type": "string"},
      "text": {"type": "string"},
      "published_utc": {"$ref": "#/$defs/UtcInstant"},
      "confirmed_utc": {"$ref": "#/$defs/UtcInstant"},
      "start_utc": {"$ref": "#/$defs/UtcInstant"},
      "end_utc": {"$ref": "#/$defs/NullableUtc"},
      "provenance": {"$ref": "#/$defs/Provenance"},
      "stale": {"type": "boolean"},
      "ingested_utc": {"$ref": "#/$defs/UtcInstant"},
      "segment_ids": {"type": "array", "items": {"$ref": "#/$defs/Id"}, "minItems": 1, "uniqueItems": true},
      "directions": {"type": "array", "items": {"$ref": "#/$defs/Direction"}, "minItems": 1, "uniqueItems": true},
      "directions_stated": {"type": "boolean", "description": "True if the source states the direction. False if it does not, and the notice is treated as covering both."},
      "vehicle_applicability": {"type": "array", "items": {"$ref": "#/$defs/VehicleApplicability"}, "description": "Every vehicle group the source names, in its own words. Empty means it names none."},
      "vehicle_effect": {"enum": ["BLOCKS", "PERMITS", "UNRESOLVED", "NOT_APPLICABLE"], "description": "Effect on the requested vehicle class. NOT_APPLICABLE unless kind is RESTRICTED."},
      "superseded_by": {"type": "array", "items": {"$ref": "#/$defs/Id"}, "uniqueItems": true, "description": "Empty means no replacement is recorded."},
      "spatial_match": {"enum": ["CERTAIN", "UNCERTAIN"]},
      "verification": {"enum": ["VERIFIED", "UNVERIFIED"]},
      "quality": {"enum": ["FRESH", "STALE", "CONTESTED", "INSUFFICIENT"], "description": "Display only. Quality of this one notice when the question was asked. Never decides access, exposure or blocking."},
      "time_interpretation": {"type": "string", "minLength": 1},
      "stale_from_utc": {"$ref": "#/$defs/UtcInstant", "description": "Diagnostic. Last confirmation plus 12 hours."}
    },
    "allOf": [
      {
        "if": {"required": ["kind"], "properties": {"kind": {"const": "RESTRICTED"}}},
        "then": {"properties": {"vehicle_effect": {"enum": ["BLOCKS", "PERMITS", "UNRESOLVED"]}}},
        "else": {"properties": {"vehicle_effect": {"const": "NOT_APPLICABLE"}}}
      },
      {"if": {"required": ["kind", "vehicle_applicability"], "properties": {"kind": {"const": "RESTRICTED"}, "vehicle_applicability": {"maxItems": 0}}}, "then": {"properties": {"vehicle_effect": {"const": "UNRESOLVED"}}}},
      {"if": {"required": ["directions_stated"], "properties": {"directions_stated": {"const": false}}}, "then": {"properties": {"directions": {"minItems": 2}}}},
      {
        "if": {"anyOf": [{"required": ["verification"], "properties": {"verification": {"const": "UNVERIFIED"}}}, {"required": ["spatial_match"], "properties": {"spatial_match": {"const": "UNCERTAIN"}}}]},
        "then": {"properties": {"quality": {"const": "INSUFFICIENT"}}},
        "else": {"properties": {"quality": {"enum": ["FRESH", "STALE", "CONTESTED"]}}}
      },
      {"if": {"required": ["quality"], "properties": {"quality": {"const": "FRESH"}}}, "then": {"properties": {"stale": {"const": false}}}},
      {"if": {"required": ["quality"], "properties": {"quality": {"const": "STALE"}}}, "then": {"properties": {"stale": {"const": true}}}}
    ]
  }
}
```

#### Exact definitions: `Trace` and `ErrorResponse`

Both are complete and replace the existing definitions. `Trace` gains its last four fields. `ErrorResponse` gains `correlation_id` and the last four codes.

```json
{
  "Trace": {
    "type": "object",
    "additionalProperties": false,
    "required": [
      "trace_id",
      "context_id",
      "leg",
      "segment_id",
      "direction",
      "entry_utc",
      "passage_utc",
      "exit_utc",
      "inputs",
      "triggered_rule_ids",
      "omitted_rules",
      "missing",
      "evidence_record_ids",
      "effect",
      "source_point",
      "threshold_tests",
      "solar_terrain",
      "evidence_freshness"
    ],
    "properties": {
      "trace_id": {"$ref": "#/$defs/Id"},
      "context_id": {"$ref": "#/$defs/Id"},
      "leg": {"$ref": "#/$defs/LegName"},
      "segment_id": {"$ref": "#/$defs/Id"},
      "direction": {"$ref": "#/$defs/Direction"},
      "entry_utc": {"$ref": "#/$defs/UtcInstant"},
      "passage_utc": {"$ref": "#/$defs/UtcInstant"},
      "exit_utc": {"$ref": "#/$defs/UtcInstant"},
      "inputs": {"type": "array", "items": {"$ref": "#/$defs/TraceInput"}},
      "triggered_rule_ids": {"type": "array", "items": {"type": "string"}},
      "omitted_rules": {"type": "array", "items": {"type": "string"}},
      "missing": {"type": "array", "items": {"type": "string"}},
      "evidence_record_ids": {"type": "array", "items": {"$ref": "#/$defs/Id"}},
      "effect": {"$ref": "#/$defs/ExposureTier"},
      "source_point": {"$ref": "#/$defs/SourcePoint"},
      "threshold_tests": {"type": "array", "items": {"$ref": "#/$defs/ThresholdTest"}},
      "solar_terrain": {"$ref": "#/$defs/SolarTerrain"},
      "evidence_freshness": {"type": "array", "items": {"$ref": "#/$defs/EvidenceFreshness"}, "uniqueItems": true, "description": "One entry per notice in evidence_record_ids, sorted by record_id. Empty means no notice applies here."}
    }
  },
  "ErrorResponse": {
    "type": "object",
    "additionalProperties": false,
    "required": ["code", "message", "field", "allowed_values", "correlation_id"],
    "properties": {
      "code": {"enum": ["VALIDATION_ERROR", "SIMULATION_NOT_ALLOWED", "CONTEXT_CHANGED", "RULES_NOT_PUBLISHABLE", "ROUTE_UNAVAILABLE", "TERRAIN_UNAVAILABLE", "WEATHER_UNAVAILABLE", "REPLAY_UNAVAILABLE"]},
      "message": {"type": "string"},
      "field": {"type": ["string", "null"]},
      "allowed_values": {"type": ["array", "null"], "items": {}},
      "correlation_id": {"$ref": "#/$defs/Id"}
    }
  }
}
```

#### Valid examples

These values are invented. They are not observations or proposed thresholds.

```json
[
  {"case": "Source point, complete", "type": "SourcePoint", "value": {"weather_point_id": "KUFRI", "grid_lon_lat": [77.2, 31.1], "provider_height_m": 2500.0, "road_height_m": 2400.0, "absent_values": [], "height_difference_m": -100.0}},
  {
    "case": "Provider did not supply a height",
    "type": "SourcePoint",
    "value": {
      "weather_point_id": "KUFRI",
      "grid_lon_lat": [77.2, 31.1],
      "provider_height_m": null,
      "road_height_m": 2400.0,
      "absent_values": [{"field": "provider_height_m", "reason": "PROVIDER_VALUE_MISSING", "detail": "The provider's answer had no height for this point."}]
    }
  },
  {
    "case": "Terrain source unavailable for road height",
    "type": "SourcePoint",
    "value": {
      "weather_point_id": "KUFRI",
      "grid_lon_lat": [77.2, 31.1],
      "provider_height_m": 2500.0,
      "road_height_m": null,
      "absent_values": [{"field": "road_height_m", "reason": "SOURCE_UNAVAILABLE", "detail": "The terrain file could not be loaded."}]
    }
  },
  {
    "case": "Road height from unusable terrain",
    "type": "SourcePoint",
    "value": {
      "weather_point_id": "KUFRI",
      "grid_lon_lat": [77.2, 31.1],
      "provider_height_m": 2500.0,
      "road_height_m": null,
      "absent_values": [{"field": "road_height_m", "reason": "TERRAIN_SAMPLES_INVALID", "detail": "The terrain under this segment has no usable height."}]
    }
  },
  {
    "case": "Daylight, complete",
    "type": "SolarTerrain",
    "value": {
      "light": "DAYLIGHT",
      "sun_altitude_deg": 30.0,
      "sun_azimuth_deg": 180.0,
      "maximum_sun_altitude_deg": 30.002,
      "shade_fraction": 0.5,
      "recent_shade_fraction": 0.4,
      "daylight_length_m": 1400.0,
      "samples_total": 6,
      "samples_valid": 6,
      "weak_terrain_fraction": 0.0,
      "terrain_version": "example-terrain-1",
      "shade_config_version": "example-shade-1",
      "absent_values": [],
      "excluded_tunnel_length_m": 0
    }
  },
  {
    "case": "Terrain samples were invalid",
    "type": "SolarTerrain",
    "value": {
      "light": "DAYLIGHT",
      "sun_altitude_deg": 30.0,
      "sun_azimuth_deg": 180.0,
      "maximum_sun_altitude_deg": 30.002,
      "shade_fraction": null,
      "recent_shade_fraction": null,
      "daylight_length_m": null,
      "samples_total": 6,
      "samples_valid": 0,
      "weak_terrain_fraction": null,
      "terrain_version": "example-terrain-1",
      "shade_config_version": "example-shade-1",
      "absent_values": [
        {"field": "shade_fraction", "reason": "TERRAIN_SAMPLES_INVALID", "detail": "None of the 6 road samples has a complete horizon."},
        {"field": "recent_shade_fraction", "reason": "TERRAIN_SAMPLES_INVALID", "detail": "None of the 6 road samples has a complete horizon."},
        {"field": "daylight_length_m", "reason": "TERRAIN_SAMPLES_INVALID", "detail": "None of the 6 road samples has a complete horizon."},
        {"field": "weak_terrain_fraction", "reason": "TERRAIN_SAMPLES_INVALID", "detail": "None of the 6 road samples has a complete horizon."}
      ]
    }
  },
  {
    "case": "Solar calculation was unavailable",
    "type": "SolarTerrain",
    "value": {
      "light": "UNKNOWN",
      "sun_altitude_deg": null,
      "sun_azimuth_deg": null,
      "maximum_sun_altitude_deg": null,
      "shade_fraction": null,
      "recent_shade_fraction": null,
      "daylight_length_m": null,
      "samples_total": 6,
      "samples_valid": 6,
      "weak_terrain_fraction": 0.0,
      "terrain_version": "example-terrain-1",
      "shade_config_version": "example-shade-1",
      "absent_values": [
        {"field": "sun_altitude_deg", "reason": "SOLAR_CALCULATION_UNAVAILABLE", "detail": "The sun position could not be calculated for this time."},
        {"field": "sun_azimuth_deg", "reason": "SOLAR_CALCULATION_UNAVAILABLE", "detail": "The sun position could not be calculated for this time."},
        {"field": "maximum_sun_altitude_deg", "reason": "SOLAR_CALCULATION_UNAVAILABLE", "detail": "The sun position could not be calculated for this time."},
        {"field": "shade_fraction", "reason": "SOLAR_CALCULATION_UNAVAILABLE", "detail": "The sun position could not be calculated for this time."},
        {"field": "recent_shade_fraction", "reason": "SOLAR_CALCULATION_UNAVAILABLE", "detail": "The sun position could not be calculated for this time."},
        {"field": "daylight_length_m", "reason": "SOLAR_CALCULATION_UNAVAILABLE", "detail": "The sun position could not be calculated for this time."}
      ]
    }
  },
  {
    "case": "Terrain asset was unavailable",
    "type": "SolarTerrain",
    "value": {
      "light": "DAYLIGHT",
      "sun_altitude_deg": 30.0,
      "sun_azimuth_deg": 180.0,
      "maximum_sun_altitude_deg": 30.002,
      "shade_fraction": null,
      "recent_shade_fraction": null,
      "daylight_length_m": null,
      "samples_total": 6,
      "samples_valid": null,
      "weak_terrain_fraction": null,
      "terrain_version": null,
      "shade_config_version": "example-shade-1",
      "absent_values": [
        {"field": "shade_fraction", "reason": "SOURCE_UNAVAILABLE", "detail": "The terrain file could not be loaded."},
        {"field": "recent_shade_fraction", "reason": "SOURCE_UNAVAILABLE", "detail": "The terrain file could not be loaded."},
        {"field": "daylight_length_m", "reason": "SOURCE_UNAVAILABLE", "detail": "The terrain file could not be loaded."},
        {"field": "samples_valid", "reason": "SOURCE_UNAVAILABLE", "detail": "The terrain file could not be loaded."},
        {"field": "weak_terrain_fraction", "reason": "SOURCE_UNAVAILABLE", "detail": "The terrain file could not be loaded."},
        {"field": "terrain_version", "reason": "SOURCE_UNAVAILABLE", "detail": "The terrain file could not be loaded."}
      ]
    }
  },
  {
    "case": "Night",
    "type": "SolarTerrain",
    "value": {
      "light": "NIGHT",
      "sun_altitude_deg": -20.0,
      "sun_azimuth_deg": 260.0,
      "maximum_sun_altitude_deg": -19.998,
      "shade_fraction": null,
      "recent_shade_fraction": null,
      "daylight_length_m": 0,
      "samples_total": 6,
      "samples_valid": 6,
      "weak_terrain_fraction": 0.0,
      "terrain_version": "example-terrain-1",
      "shade_config_version": "example-shade-1",
      "absent_values": [
        {"field": "shade_fraction", "reason": "NO_DAYLIGHT", "detail": "The sun was down at this passage and for the 45 minutes before it."},
        {"field": "recent_shade_fraction", "reason": "NO_DAYLIGHT", "detail": "The sun was down at this passage and for the 45 minutes before it."}
      ]
    }
  },
  {
    "case": "Night, sun exactly on the horizon",
    "type": "SolarTerrain",
    "value": {
      "light": "NIGHT",
      "sun_altitude_deg": -0.004,
      "sun_azimuth_deg": 245.0,
      "maximum_sun_altitude_deg": 0.0,
      "shade_fraction": null,
      "recent_shade_fraction": 1.0,
      "daylight_length_m": 0,
      "samples_total": 6,
      "samples_valid": 6,
      "weak_terrain_fraction": 0.0,
      "terrain_version": "example-terrain-1",
      "shade_config_version": "example-shade-1",
      "absent_values": [{"field": "shade_fraction", "reason": "NO_DAYLIGHT", "detail": "The sun is at or below the horizon at every stored road point."}]
    }
  },
  {
    "case": "Sunset part-way: midpoint in night, segment still in daylight",
    "type": "SolarTerrain",
    "value": {
      "light": "DAYLIGHT",
      "sun_altitude_deg": -0.003,
      "sun_azimuth_deg": 245.0,
      "maximum_sun_altitude_deg": 0.002,
      "shade_fraction": 1.0,
      "recent_shade_fraction": 1.0,
      "daylight_length_m": 700.0,
      "samples_total": 6,
      "samples_valid": 6,
      "weak_terrain_fraction": 0.0,
      "terrain_version": "example-terrain-1",
      "shade_config_version": "example-shade-1",
      "absent_values": []
    }
  },
  {
    "case": "Night, although the midpoint is just above the horizon",
    "type": "SolarTerrain",
    "value": {
      "light": "NIGHT",
      "sun_altitude_deg": 0.0003,
      "sun_azimuth_deg": 245.0,
      "maximum_sun_altitude_deg": -0.0003,
      "shade_fraction": null,
      "recent_shade_fraction": 1.0,
      "daylight_length_m": 0,
      "samples_total": 6,
      "samples_valid": 6,
      "weak_terrain_fraction": 0.0,
      "terrain_version": "example-terrain-1",
      "shade_config_version": "example-shade-1",
      "absent_values": [{"field": "shade_fraction", "reason": "NO_DAYLIGHT", "detail": "The sun is at or below the horizon at every stored road point."}]
    }
  },
  {
    "case": "Daylight, midpoint not calculated",
    "type": "SolarTerrain",
    "value": {
      "light": "DAYLIGHT",
      "sun_altitude_deg": null,
      "sun_azimuth_deg": null,
      "maximum_sun_altitude_deg": 30.002,
      "shade_fraction": 0.5,
      "recent_shade_fraction": 0.4,
      "daylight_length_m": 1400.0,
      "samples_total": 6,
      "samples_valid": 6,
      "weak_terrain_fraction": 0.0,
      "terrain_version": "example-terrain-1",
      "shade_config_version": "example-shade-1",
      "absent_values": [
        {"field": "sun_altitude_deg", "reason": "SOLAR_CALCULATION_UNAVAILABLE", "detail": "The sun position could not be calculated at the midpoint."},
        {"field": "sun_azimuth_deg", "reason": "SOLAR_CALCULATION_UNAVAILABLE", "detail": "The sun position could not be calculated at the midpoint."}
      ]
    }
  },
  {
    "case": "Unknown, although the midpoint is in daylight",
    "type": "SolarTerrain",
    "value": {
      "light": "UNKNOWN",
      "sun_altitude_deg": 30.0,
      "sun_azimuth_deg": 180.0,
      "maximum_sun_altitude_deg": null,
      "shade_fraction": null,
      "recent_shade_fraction": null,
      "daylight_length_m": null,
      "samples_total": 6,
      "samples_valid": 6,
      "weak_terrain_fraction": 0.0,
      "terrain_version": "example-terrain-1",
      "shade_config_version": "example-shade-1",
      "absent_values": [
        {"field": "maximum_sun_altitude_deg", "reason": "SOLAR_CALCULATION_UNAVAILABLE", "detail": "The sun position could not be calculated at one of the segment's road points."},
        {"field": "shade_fraction", "reason": "SOLAR_CALCULATION_UNAVAILABLE", "detail": "The sun position could not be calculated at one of the segment's road points."},
        {"field": "recent_shade_fraction", "reason": "SOLAR_CALCULATION_UNAVAILABLE", "detail": "The sun position could not be calculated at one of the segment's road points."},
        {"field": "daylight_length_m", "reason": "SOLAR_CALCULATION_UNAVAILABLE", "detail": "The sun position could not be calculated at one of the segment's road points."}
      ]
    }
  },
  {
    "case": "Daylight only between two samples",
    "type": "SolarTerrain",
    "value": {
      "light": "DAYLIGHT",
      "sun_altitude_deg": -0.002,
      "sun_azimuth_deg": 245.0,
      "maximum_sun_altitude_deg": 0.0004,
      "shade_fraction": null,
      "recent_shade_fraction": null,
      "daylight_length_m": null,
      "samples_total": 6,
      "samples_valid": 6,
      "weak_terrain_fraction": 0.0,
      "terrain_version": "example-terrain-1",
      "shade_config_version": "example-shade-1",
      "absent_values": [
        {"field": "shade_fraction", "reason": "NO_SAMPLE_IN_DAYLIGHT", "detail": "Part of the road is still in daylight, but none of the 6 samples is."},
        {"field": "recent_shade_fraction", "reason": "NO_SAMPLE_IN_DAYLIGHT", "detail": "Part of the road is still in daylight, but none of the 6 samples is."},
        {"field": "daylight_length_m", "reason": "NO_SAMPLE_IN_DAYLIGHT", "detail": "Part of the road is still in daylight, but none of the 6 samples is."}
      ]
    }
  },
  {
    "case": "Shade test at night",
    "type": "ThresholdTest",
    "value": {"rule_id": "example-rule", "input": "shade_fraction", "value": null, "operator": ">=", "threshold": 0.5, "unit": "share of daylight road", "met": null, "absence_reason": "NO_DAYLIGHT"}
  },
  {
    "case": "Test of an input this contract does not name",
    "type": "ThresholdTest",
    "value": {"rule_id": "example-rule", "input": "future_input", "value": null, "operator": "<", "threshold": 1.0, "unit": "example unit", "met": null, "absence_reason": "NOT_IMPLEMENTED"}
  },
  {
    "case": "Night with unusable terrain",
    "type": "SolarTerrain",
    "value": {
      "light": "NIGHT",
      "sun_altitude_deg": -20.0,
      "sun_azimuth_deg": 260.0,
      "maximum_sun_altitude_deg": -19.998,
      "shade_fraction": null,
      "recent_shade_fraction": null,
      "daylight_length_m": 0,
      "samples_total": 6,
      "samples_valid": 0,
      "weak_terrain_fraction": null,
      "terrain_version": "example-terrain-1",
      "shade_config_version": "example-shade-1",
      "absent_values": [
        {"field": "shade_fraction", "reason": "NO_DAYLIGHT", "detail": "The sun was down at this passage and for the 45 minutes before it."},
        {"field": "recent_shade_fraction", "reason": "NO_DAYLIGHT", "detail": "The sun was down at this passage and for the 45 minutes before it."},
        {"field": "weak_terrain_fraction", "reason": "TERRAIN_SAMPLES_INVALID", "detail": "None of the 6 road samples has a complete horizon."}
      ]
    }
  },
  {
    "case": "Three notices on one segment",
    "type": "Trace.evidence_freshness",
    "value": [
      {"record_id": "b-open", "stale_at_request": false, "stale_at_entry": true},
      {"record_id": "c-restriction", "stale_at_request": false, "stale_at_entry": false},
      {"record_id": "d-closure", "stale_at_request": true, "stale_at_entry": true}
    ]
  },
  {
    "case": "Restriction that names other vehicles",
    "type": "OfficialRecord",
    "value": {
      "record_id": "example-1",
      "kind": "RESTRICTED",
      "authority": "Example authority",
      "reference": "example://notice/1",
      "text": "Example only: heavy vehicles not permitted.",
      "published_utc": "2026-01-01T01:00:00Z",
      "confirmed_utc": "2026-01-01T01:30:00Z",
      "start_utc": "2026-01-01T02:00:00Z",
      "end_utc": "2026-01-01T06:00:00Z",
      "provenance": "SIMULATED",
      "stale": false,
      "ingested_utc": "2026-01-01T01:35:00Z",
      "segment_ids": ["A", "B"],
      "directions": ["INCREASING_CHAINAGE", "DECREASING_CHAINAGE"],
      "directions_stated": false,
      "vehicle_applicability": [{"vehicle_class": "heavy vehicles", "effect": "BLOCKS"}],
      "vehicle_effect": "UNRESOLVED",
      "superseded_by": ["example-2"],
      "spatial_match": "CERTAIN",
      "verification": "UNVERIFIED",
      "quality": "INSUFFICIENT",
      "time_interpretation": "Source gives times without a date. Read as the day of publication, IST.",
      "stale_from_utc": "2026-01-01T13:30:00Z"
    }
  },
  {
    "case": "Threshold test with a missing hour",
    "type": "ThresholdTest",
    "value": {"rule_id": "example-rule", "input": "temperature_2m", "value": null, "operator": "<=", "threshold": 1.0, "unit": "example unit", "met": null, "absence_reason": "MISSING_HOUR"}
  }
]
```

#### Invalid examples

Each takes a valid example and replaces only the parts shown. All are refused.

```json
[
  {"case": "Null with no explanation", "start_from": "Provider did not supply a height", "change": {"absent_values": []}},
  {"case": "Reason outside the list", "start_from": "Provider did not supply a height", "change": {"absent_values": [{"field": "provider_height_m", "reason": "UNKNOWN", "detail": "No idea."}]}},
  {"case": "Explanation without detail", "start_from": "Provider did not supply a height", "change": {"absent_values": [{"field": "provider_height_m", "reason": "PROVIDER_VALUE_MISSING"}]}},
  {
    "case": "Two explanations for one value",
    "start_from": "Provider did not supply a height",
    "change": {"absent_values": [{"field": "provider_height_m", "reason": "PROVIDER_VALUE_MISSING", "detail": "One."}, {"field": "provider_height_m", "reason": "SOURCE_UNAVAILABLE", "detail": "Two."}]}
  },
  {"case": "Explains a value that is present", "start_from": "Source point, complete", "change": {"absent_values": [{"field": "road_height_m", "reason": "SOURCE_UNAVAILABLE", "detail": "Not true."}]}},
  {"case": "Explains a field that does not exist", "start_from": "Source point, complete", "change": {"absent_values": [{"field": "other", "reason": "SOURCE_UNAVAILABLE", "detail": "Not a field."}]}},
  {"case": "NIGHT with a maximum of +20 degrees, midpoint in night", "start_from": "Night", "change": {"maximum_sun_altitude_deg": 20.0}},
  {
    "case": "NIGHT without a maximum, midpoint in night",
    "start_from": "Night",
    "change": {
      "maximum_sun_altitude_deg": null,
      "absent_values": [
        {"field": "maximum_sun_altitude_deg", "reason": "SOLAR_CALCULATION_UNAVAILABLE", "detail": "Example."},
        {"field": "shade_fraction", "reason": "NO_DAYLIGHT", "detail": "Example."},
        {"field": "recent_shade_fraction", "reason": "NO_DAYLIGHT", "detail": "Example."}
      ]
    }
  },
  {"case": "NIGHT with a daylight length", "start_from": "Night", "change": {"daylight_length_m": 1400.0}},
  {"case": "NIGHT with zero shade", "start_from": "Night", "change": {"shade_fraction": 0.0, "absent_values": [{"field": "recent_shade_fraction", "reason": "NO_DAYLIGHT", "detail": "Example."}]}},
  {"case": "DAYLIGHT with a maximum of -20 degrees, midpoint in daylight", "start_from": "Daylight, complete", "change": {"maximum_sun_altitude_deg": -20.0}},
  {"case": "DAYLIGHT without a maximum, midpoint in daylight", "start_from": "Unknown, although the midpoint is in daylight", "change": {"light": "DAYLIGHT"}},
  {"case": "DAYLIGHT with a maximum exactly on the horizon", "start_from": "Sunset part-way: midpoint in night, segment still in daylight", "change": {"maximum_sun_altitude_deg": 0.0}},
  {"case": "DAYLIGHT without any sun position", "start_from": "Solar calculation was unavailable", "change": {"light": "DAYLIGHT"}},
  {
    "case": "UNKNOWN with a maximum of +30 degrees",
    "start_from": "Solar calculation was unavailable",
    "change": {
      "maximum_sun_altitude_deg": 30.0,
      "absent_values": [
        {"field": "sun_altitude_deg", "reason": "SOLAR_CALCULATION_UNAVAILABLE", "detail": "Example."},
        {"field": "sun_azimuth_deg", "reason": "SOLAR_CALCULATION_UNAVAILABLE", "detail": "Example."},
        {"field": "shade_fraction", "reason": "SOLAR_CALCULATION_UNAVAILABLE", "detail": "Example."},
        {"field": "recent_shade_fraction", "reason": "SOLAR_CALCULATION_UNAVAILABLE", "detail": "Example."},
        {"field": "daylight_length_m", "reason": "SOLAR_CALCULATION_UNAVAILABLE", "detail": "Example."}
      ]
    }
  },
  {
    "case": "UNKNOWN with a daylight length",
    "start_from": "Solar calculation was unavailable",
    "change": {
      "daylight_length_m": 1400.0,
      "absent_values": [
        {"field": "sun_altitude_deg", "reason": "SOLAR_CALCULATION_UNAVAILABLE", "detail": "Example."},
        {"field": "sun_azimuth_deg", "reason": "SOLAR_CALCULATION_UNAVAILABLE", "detail": "Example."},
        {"field": "maximum_sun_altitude_deg", "reason": "SOLAR_CALCULATION_UNAVAILABLE", "detail": "Example."},
        {"field": "shade_fraction", "reason": "SOLAR_CALCULATION_UNAVAILABLE", "detail": "Example."},
        {"field": "recent_shade_fraction", "reason": "SOLAR_CALCULATION_UNAVAILABLE", "detail": "Example."}
      ]
    }
  },
  {
    "case": "UNKNOWN with zero recent shade",
    "start_from": "Solar calculation was unavailable",
    "change": {
      "recent_shade_fraction": 0.0,
      "absent_values": [
        {"field": "sun_altitude_deg", "reason": "SOLAR_CALCULATION_UNAVAILABLE", "detail": "Example."},
        {"field": "sun_azimuth_deg", "reason": "SOLAR_CALCULATION_UNAVAILABLE", "detail": "Example."},
        {"field": "maximum_sun_altitude_deg", "reason": "SOLAR_CALCULATION_UNAVAILABLE", "detail": "Example."},
        {"field": "shade_fraction", "reason": "SOLAR_CALCULATION_UNAVAILABLE", "detail": "Example."},
        {"field": "daylight_length_m", "reason": "SOLAR_CALCULATION_UNAVAILABLE", "detail": "Example."}
      ]
    }
  },
  {
    "case": "No sample in daylight, but a daylight length",
    "start_from": "Daylight only between two samples",
    "change": {"daylight_length_m": 700.0, "absent_values": [{"field": "shade_fraction", "reason": "NO_SAMPLE_IN_DAYLIGHT", "detail": "Example."}, {"field": "recent_shade_fraction", "reason": "NO_SAMPLE_IN_DAYLIGHT", "detail": "Example."}]}
  },
  {
    "case": "Shade and daylight length disagree on why",
    "start_from": "Daylight only between two samples",
    "change": {
      "absent_values": [
        {"field": "shade_fraction", "reason": "NO_SAMPLE_IN_DAYLIGHT", "detail": "Example."},
        {"field": "recent_shade_fraction", "reason": "NO_SAMPLE_IN_DAYLIGHT", "detail": "Example."},
        {"field": "daylight_length_m", "reason": "TERRAIN_SAMPLES_INVALID", "detail": "Example."}
      ]
    }
  },
  {
    "case": "Shade measured, but recent shade says no sample is in daylight",
    "start_from": "Daylight, complete",
    "change": {"recent_shade_fraction": null, "absent_values": [{"field": "recent_shade_fraction", "reason": "NO_SAMPLE_IN_DAYLIGHT", "detail": "Example."}]}
  },
  {
    "case": "No sample in daylight, but the samples are unknown",
    "start_from": "Daylight only between two samples",
    "change": {
      "samples_total": null,
      "samples_valid": null,
      "weak_terrain_fraction": null,
      "absent_values": [
        {"field": "shade_fraction", "reason": "NO_SAMPLE_IN_DAYLIGHT", "detail": "Example."},
        {"field": "recent_shade_fraction", "reason": "NO_SAMPLE_IN_DAYLIGHT", "detail": "Example."},
        {"field": "daylight_length_m", "reason": "NO_SAMPLE_IN_DAYLIGHT", "detail": "Example."},
        {"field": "samples_total", "reason": "SOURCE_UNAVAILABLE", "detail": "Example."},
        {"field": "samples_valid", "reason": "SOURCE_UNAVAILABLE", "detail": "Example."},
        {"field": "weak_terrain_fraction", "reason": "SOURCE_UNAVAILABLE", "detail": "Example."}
      ]
    }
  },
  {
    "case": "NIGHT although a road point between samples is in daylight",
    "start_from": "Daylight only between two samples",
    "change": {"light": "NIGHT", "daylight_length_m": 0, "absent_values": [{"field": "shade_fraction", "reason": "NO_DAYLIGHT", "detail": "Example."}, {"field": "recent_shade_fraction", "reason": "NO_DAYLIGHT", "detail": "Example."}]}
  },
  {
    "case": "Daylight between samples reported as zero daylight length",
    "start_from": "Daylight only between two samples",
    "change": {"daylight_length_m": 0, "absent_values": [{"field": "shade_fraction", "reason": "NO_SAMPLE_IN_DAYLIGHT", "detail": "Example."}, {"field": "recent_shade_fraction", "reason": "NO_SAMPLE_IN_DAYLIGHT", "detail": "Example."}]}
  },
  {
    "case": "UNKNOWN explained by samples missing daylight",
    "start_from": "Solar calculation was unavailable",
    "change": {
      "absent_values": [
        {"field": "sun_altitude_deg", "reason": "SOLAR_CALCULATION_UNAVAILABLE", "detail": "Example."},
        {"field": "sun_azimuth_deg", "reason": "SOLAR_CALCULATION_UNAVAILABLE", "detail": "Example."},
        {"field": "maximum_sun_altitude_deg", "reason": "SOLAR_CALCULATION_UNAVAILABLE", "detail": "Example."},
        {"field": "recent_shade_fraction", "reason": "SOLAR_CALCULATION_UNAVAILABLE", "detail": "Example."},
        {"field": "daylight_length_m", "reason": "SOLAR_CALCULATION_UNAVAILABLE", "detail": "Example."},
        {"field": "shade_fraction", "reason": "NO_SAMPLE_IN_DAYLIGHT", "detail": "Example."}
      ]
    }
  },
  {
    "case": "No valid samples, zero weak terrain",
    "start_from": "Terrain samples were invalid",
    "change": {
      "weak_terrain_fraction": 0.0,
      "absent_values": [
        {"field": "shade_fraction", "reason": "TERRAIN_SAMPLES_INVALID", "detail": "Example."},
        {"field": "recent_shade_fraction", "reason": "TERRAIN_SAMPLES_INVALID", "detail": "Example."},
        {"field": "daylight_length_m", "reason": "TERRAIN_SAMPLES_INVALID", "detail": "Example."}
      ]
    }
  },
  {
    "case": "No valid samples at night, zero weak terrain",
    "start_from": "Night with unusable terrain",
    "change": {"weak_terrain_fraction": 0.0, "absent_values": [{"field": "shade_fraction", "reason": "NO_DAYLIGHT", "detail": "Example."}, {"field": "recent_shade_fraction", "reason": "NO_DAYLIGHT", "detail": "Example."}]}
  },
  {
    "case": "No valid samples, zero shade",
    "start_from": "Terrain samples were invalid",
    "change": {
      "shade_fraction": 0.0,
      "absent_values": [
        {"field": "recent_shade_fraction", "reason": "TERRAIN_SAMPLES_INVALID", "detail": "Example."},
        {"field": "daylight_length_m", "reason": "TERRAIN_SAMPLES_INVALID", "detail": "Example."},
        {"field": "weak_terrain_fraction", "reason": "TERRAIN_SAMPLES_INVALID", "detail": "Example."}
      ]
    }
  },
  {
    "case": "No valid samples, zero recent shade",
    "start_from": "Terrain samples were invalid",
    "change": {
      "recent_shade_fraction": 0.0,
      "absent_values": [
        {"field": "shade_fraction", "reason": "TERRAIN_SAMPLES_INVALID", "detail": "Example."},
        {"field": "daylight_length_m", "reason": "TERRAIN_SAMPLES_INVALID", "detail": "Example."},
        {"field": "weak_terrain_fraction", "reason": "TERRAIN_SAMPLES_INVALID", "detail": "Example."}
      ]
    }
  },
  {
    "case": "No valid samples in daylight, zero daylight length",
    "start_from": "Terrain samples were invalid",
    "change": {
      "daylight_length_m": 0,
      "absent_values": [
        {"field": "shade_fraction", "reason": "TERRAIN_SAMPLES_INVALID", "detail": "Example."},
        {"field": "recent_shade_fraction", "reason": "TERRAIN_SAMPLES_INVALID", "detail": "Example."},
        {"field": "weak_terrain_fraction", "reason": "TERRAIN_SAMPLES_INVALID", "detail": "Example."}
      ]
    }
  },
  {
    "case": "No valid samples, 700 m daylight length",
    "start_from": "Terrain samples were invalid",
    "change": {
      "daylight_length_m": 700.0,
      "absent_values": [
        {"field": "shade_fraction", "reason": "TERRAIN_SAMPLES_INVALID", "detail": "Example."},
        {"field": "recent_shade_fraction", "reason": "TERRAIN_SAMPLES_INVALID", "detail": "Example."},
        {"field": "weak_terrain_fraction", "reason": "TERRAIN_SAMPLES_INVALID", "detail": "Example."}
      ]
    }
  },
  {
    "case": "No valid samples, weak terrain explained by the wrong reason",
    "start_from": "Terrain samples were invalid",
    "change": {
      "absent_values": [
        {"field": "shade_fraction", "reason": "TERRAIN_SAMPLES_INVALID", "detail": "Example."},
        {"field": "recent_shade_fraction", "reason": "TERRAIN_SAMPLES_INVALID", "detail": "Example."},
        {"field": "daylight_length_m", "reason": "TERRAIN_SAMPLES_INVALID", "detail": "Example."},
        {"field": "weak_terrain_fraction", "reason": "SOURCE_UNAVAILABLE", "detail": "Example."}
      ]
    }
  },
  {
    "case": "Weak terrain explained by night",
    "start_from": "Night with unusable terrain",
    "change": {
      "absent_values": [
        {"field": "shade_fraction", "reason": "NO_DAYLIGHT", "detail": "Example."},
        {"field": "recent_shade_fraction", "reason": "NO_DAYLIGHT", "detail": "Example."},
        {"field": "weak_terrain_fraction", "reason": "NO_DAYLIGHT", "detail": "Example."}
      ]
    }
  },
  {
    "case": "Daylight gap described as night",
    "start_from": "Terrain samples were invalid",
    "change": {
      "absent_values": [
        {"field": "shade_fraction", "reason": "NO_DAYLIGHT", "detail": "Example."},
        {"field": "recent_shade_fraction", "reason": "NO_DAYLIGHT", "detail": "Example."},
        {"field": "daylight_length_m", "reason": "TERRAIN_SAMPLES_INVALID", "detail": "Example."},
        {"field": "weak_terrain_fraction", "reason": "TERRAIN_SAMPLES_INVALID", "detail": "Example."}
      ]
    }
  },
  {
    "case": "Valid samples unknown, zero weak terrain",
    "start_from": "Daylight, complete",
    "change": {
      "samples_valid": null,
      "shade_fraction": null,
      "recent_shade_fraction": null,
      "absent_values": [
        {"field": "samples_valid", "reason": "SOURCE_UNAVAILABLE", "detail": "Example."},
        {"field": "shade_fraction", "reason": "SOURCE_UNAVAILABLE", "detail": "Example."},
        {"field": "recent_shade_fraction", "reason": "SOURCE_UNAVAILABLE", "detail": "Example."}
      ]
    }
  },
  {
    "case": "No terrain file, zero weak terrain",
    "start_from": "Terrain asset was unavailable",
    "change": {
      "weak_terrain_fraction": 0.0,
      "absent_values": [
        {"field": "shade_fraction", "reason": "SOURCE_UNAVAILABLE", "detail": "Example."},
        {"field": "recent_shade_fraction", "reason": "SOURCE_UNAVAILABLE", "detail": "Example."},
        {"field": "daylight_length_m", "reason": "SOURCE_UNAVAILABLE", "detail": "Example."},
        {"field": "samples_valid", "reason": "SOURCE_UNAVAILABLE", "detail": "Example."},
        {"field": "terrain_version", "reason": "SOURCE_UNAVAILABLE", "detail": "Example."}
      ]
    }
  },
  {
    "case": "No terrain file, zero shade",
    "start_from": "Terrain asset was unavailable",
    "change": {
      "shade_fraction": 0.0,
      "absent_values": [
        {"field": "recent_shade_fraction", "reason": "SOURCE_UNAVAILABLE", "detail": "Example."},
        {"field": "daylight_length_m", "reason": "SOURCE_UNAVAILABLE", "detail": "Example."},
        {"field": "samples_valid", "reason": "SOURCE_UNAVAILABLE", "detail": "Example."},
        {"field": "weak_terrain_fraction", "reason": "SOURCE_UNAVAILABLE", "detail": "Example."},
        {"field": "terrain_version", "reason": "SOURCE_UNAVAILABLE", "detail": "Example."}
      ]
    }
  },
  {
    "case": "No terrain file, six valid samples",
    "start_from": "Terrain asset was unavailable",
    "change": {
      "samples_valid": 6,
      "absent_values": [
        {"field": "shade_fraction", "reason": "SOURCE_UNAVAILABLE", "detail": "Example."},
        {"field": "recent_shade_fraction", "reason": "SOURCE_UNAVAILABLE", "detail": "Example."},
        {"field": "daylight_length_m", "reason": "SOURCE_UNAVAILABLE", "detail": "Example."},
        {"field": "weak_terrain_fraction", "reason": "SOURCE_UNAVAILABLE", "detail": "Example."},
        {"field": "terrain_version", "reason": "SOURCE_UNAVAILABLE", "detail": "Example."}
      ]
    }
  },
  {"case": "No terrain file, zero tunnel length", "start_from": "Terrain asset was unavailable", "change": {"excluded_tunnel_length_m": 0}},
  {"case": "Segment with zero samples", "start_from": "Daylight, complete", "change": {"samples_total": 0}},
  {"case": "Shade without its settings version", "start_from": "Daylight, complete", "change": {"shade_config_version": null, "absent_values": [{"field": "shade_config_version", "reason": "SOURCE_UNAVAILABLE", "detail": "Example."}]}},
  {
    "case": "Shade missing now, but zero recent shade",
    "start_from": "Daylight, complete",
    "change": {"shade_fraction": null, "recent_shade_fraction": 0.0, "samples_valid": 3, "absent_values": [{"field": "shade_fraction", "reason": "TERRAIN_SAMPLES_INVALID", "detail": "Example."}]}
  },
  {"case": "Null diagnostic", "start_from": "Daylight, complete", "change": {"excluded_tunnel_length_m": null}},
  {"case": "Notice gets younger by entry", "start_from": "Three notices on one segment", "change": [{"record_id": "b-open", "stale_at_request": true, "stale_at_entry": false}]},
  {"case": "Unverified notice called fresh", "start_from": "Restriction that names other vehicles", "change": {"quality": "FRESH"}},
  {"case": "Unstated direction narrowed to one way", "start_from": "Restriction that names other vehicles", "change": {"directions": ["INCREASING_CHAINAGE"]}},
  {"case": "No vehicles named, but said to permit", "start_from": "Restriction that names other vehicles", "change": {"vehicle_applicability": [], "vehicle_effect": "PERMITS"}},
  {"case": "Opening with a vehicle effect", "start_from": "Restriction that names other vehicles", "change": {"kind": "OPEN", "vehicle_effect": "PERMITS"}},
  {"case": "Provider height explained by night", "start_from": "Provider did not supply a height", "change": {"absent_values": [{"field": "provider_height_m", "reason": "NO_DAYLIGHT", "detail": "Example."}]}},
  {
    "case": "Provider height explained by a missing sample in daylight",
    "start_from": "Provider did not supply a height",
    "change": {"absent_values": [{"field": "provider_height_m", "reason": "NO_SAMPLE_IN_DAYLIGHT", "detail": "Example."}]}
  },
  {"case": "Provider height explained by the sun calculation", "start_from": "Provider did not supply a height", "change": {"absent_values": [{"field": "provider_height_m", "reason": "SOLAR_CALCULATION_UNAVAILABLE", "detail": "Example."}]}},
  {"case": "Provider height explained by a missing hour", "start_from": "Provider did not supply a height", "change": {"absent_values": [{"field": "provider_height_m", "reason": "MISSING_HOUR", "detail": "Example."}]}},
  {"case": "Road height explained by the provider", "start_from": "Road height from unusable terrain", "change": {"absent_values": [{"field": "road_height_m", "reason": "PROVIDER_VALUE_MISSING", "detail": "Example."}]}},
  {"case": "Air temperature explained by a missing sample in daylight", "start_from": "Threshold test with a missing hour", "change": {"absence_reason": "NO_SAMPLE_IN_DAYLIGHT"}},
  {"case": "Air temperature explained by unusable terrain", "start_from": "Threshold test with a missing hour", "change": {"absence_reason": "TERRAIN_SAMPLES_INVALID"}},
  {"case": "Shade explained by a missing hour", "start_from": "Shade test at night", "change": {"absence_reason": "MISSING_HOUR"}},
  {"case": "Unnamed input explained by a missing hour", "start_from": "Test of an input this contract does not name", "change": {"absence_reason": "MISSING_HOUR"}},
  {"case": "Missing value treated as a pass", "start_from": "Threshold test with a missing hour", "change": {"met": true}}
]
```

#### Rules the schema cannot express

Python tests will check these in stage 2, except where marked:

- `evidence_freshness` has exactly the notices in `evidence_record_ids`, with no repeated ID.
- Every list follows the order above, whatever order the notices were loaded in.
- Changing any `quality` label changes no verdict, tier or block.
- Every loaded notice, including an expired opening, is still in the stored set with its provenance (stage 7).
- `stale_at_request` equals the notice's existing `stale` flag.
- `maximum_sun_altitude_deg` covers every stored road point, including both ends, and `sun_altitude_deg` and `sun_azimuth_deg` are the midpoint's. Cases include a bend towards the sun between two samples, the highest place at a segment end, the sun exactly on the horizon, and one missing position (stage 5).
- `samples_valid` is never more than `samples_total`.
- `height_difference_m` and `stale_from_utc` equal the values they come from.
- `vehicle_effect` agrees with `vehicle_applicability`, and `quality` follows the order above.
- If `end_utc` is null, `time_interpretation` says that the source gives no end.
- `NOT_IMPLEMENTED` no longer appears in a real result (M3 exit).
- Every ID in `superseded_by` is in the response, and no notice replaces itself (stage 7).

#### Compatibility and files

Every type refuses unknown fields, so old readers refuse new responses, and old responses fail the new contract. All parts must change in one commit. Nothing is deployed, and I know of no other reader.

- **Contract:** `contracts/ww.v1.schema.json`, `frontend/src/contract/ww.v1.ts` (generated)
- **Backend:** `backend/domain/models.py`, `backend/domain/access.py` (age check reused, behaviour unchanged), `backend/domain/assess.py`, `backend/api/boundary.py`
- **Tests:** `tests/fixtures/two_segment.py`, `tests/fixtures/two_segment.response.json`, `tests/test_contract_and_isolation.py`, `frontend/test/contract.test.ts`
- **Records:** `docs/decisions.md`, `docs/evidence/audit-findings.md`

#### Validation results

The JSON blocks above were read from this page and applied to a throwaway copy of the project. The repository's own contract, code, tests and generated types were not changed.

| Check | Python | TypeScript |
|---|---|---|
| 21 valid examples above | All accepted | All accepted |
| 57 invalid examples above | All refused | All refused |
| 13 further valid cases, including a complete `Trace` and `ErrorResponse` | All accepted | All accepted |
| 165 further invalid cases: each required field left out, unexplained nulls, unknown fields | All refused | All refused |
| Every combination of solar state and missing terrain evidence: 3,456 | 92 accepted, 3,364 refused, as expected | Same result for every one |
| Midpoint independence: 18 pairs of state and maximum, each with 16 midpoints: 288 | No midpoint changed any result | Same result for every one |
| Project suite: `tests/test_solar_line.py`, `tests/test_solar_proposal.py` and `frontend/test/solar-proposal.test.ts` | 17 geometry tests and 1,071 schema tests passed, including 1,058 cases shared with TypeScript that cover every proposed type | The same 1,058 cases give the same answers |
| Stored example with the new trace fields, every null explained | Accepted | Accepted |
| Generated types | Not applicable | Build cleanly. Eight deliberate misuses were refused. |

The expected results for the combinations came from rules written separately from the schema.

`OfficialRecord` and `Trace` keep every existing field unchanged and required. `ErrorResponse` changes only `code`, by adding four values. No other existing type changes. These checks cover the schema only: the backend does not produce the new fields yet.

### 4.3 D14 as approved

Approved on 18 December 2026. M3 stages 1 to 8 may proceed while M2 is incomplete. This changes the order of work only. **The PRD and the M2 exit criteria are unchanged, and M2 stays formally incomplete.** PRD §16.2 describes a sequential order for a solo builder, so this is an owner decision under PRD §0.1.

| Condition | Applies to |
|---|---|
| One stage at a time. Stop after each for review and explicit approval. | Every stage |
| Each stage has its own tests and acceptance evidence | Every stage |
| No real exposure classification before D1 | Every stage |
| No replay acceptance without verified integrity | Stages 1 and 10 |
| No LIVE freshness or health claim without evidence | Stages 3, 8 and 11 |
| Health is reported as `UNAVAILABLE` until real health data exists | Stage 8 |
| No AWS resources, deployment or push | Every stage |

M2 exit criteria still unmet: the first real scheduled run and live health data. The live probe's raw answer was also not kept (L10).

### 4.4 A caution about thresholds

PRD §7.1 and §6.4 say the rules must be frozen **before** comparing them with the January data. The January totals have already been seen during data checks, by me and in reports to you. So each cutoff needs a reason from outside this dataset, and it must not change because of how January looks.

## 5. External dependencies

| Dependency | State | Effect |
|---|---|---|
| Road, terrain and January weather files | Stored, with checksums. The four terrain tiles are only on this PC, not in Git. | None for M3 on this PC |
| Open-Meteo live forecast | Worked on 17 December. Not called today. | Needed for LIVE only |
| Open-Meteo model-run times | Published separately from the forecast, so the two could disagree | Needed for F8 |
| Sources for thresholds | None collected | Needed for D1 |
| Official road notices | No source found or connected | Access stays unverified |
| AWS deployment rights | Unproven, deferred | M2 exit and public LIVE, not M3's replay trip |
| Linux | Never tested | Deployment, not M3 |
| Map tile provider | Not chosen | M4 |

## 6. Implementation plan

Work in order. Each stage ends with passing tests, its own evidence and a local commit. **Work then stops until you approve the next stage.** No stage changes the PRD, pushes or deploys.

### Stage 0: decisions

| | |
|---|---|
| Objective | D11 and D14 are decided. Approve the exact schema in section 4.2. Begin D1 in parallel. |
| Covers | PRD §0.1, §7.1 |
| Changes | `docs/decisions.md` |
| Needs | You |
| Tests | None |
| Accepted when | Each decision has a date and an owner |
| Risk | D1 arrives late and delays stages 9 to 11 |

### Stage 1: protect inputs and identities

| | |
|---|---|
| Objective | Fix F13, F14, F15, L3 and L8, and the trace part of F7 |
| Covers | R01, R03, R11, R14 |
| Changes | `backend/io/open_meteo.py`, `replay.py`, `route_asset.py`, `backend/domain/assess.py`, `timing.py`, `scripts/build_mapping.py`, `build_route.py`, `data/*/current.json`, manifests |
| Needs | D14, and your approval of the schema in section 4.2 |
| Not included | Replay clock (needs D7), contract fields, thresholds, terrain, AWS or network calls |
| Tests | Those listed under each finding |
| Accepted when | Edited or malformed files are refused, and a changed notice gives a new trace ID. Road version, weather values, verdicts and notice rules are unchanged. |
| Risk | All result IDs change, so the stored example response must be regenerated and its differences reviewed |

### Stage 2: contract additions

| | |
|---|---|
| Objective | Add the approved definitions in section 4.2 in one coordinated commit |
| Covers | R10, R11, T21 |
| Changes | The files listed in section 4.2 |
| Needs | Your approval of the exact schema, stage 1 |
| Tests | Python and TypeScript agree. Missing values need a reason. The PRD §14 results are unchanged. |
| Accepted when | Both test suites pass and you approve the contract change |
| Risk | Empty fields being read as evidence. Every null carries a reason until stages 3 to 8 fill it. |

### Stage 3: forecast times and freshness

| | |
|---|---|
| Objective | Fix F8 and L10. Record fetch and run times and use them. |
| Covers | R03, part of R15 |
| Changes | `open_meteo.py`, a snapshot loader in `backend/io/`, `freshness.py`, `scripts/probe_weather.py` |
| Needs | D9 |
| Tests | Both limits to the second, missing times, future times, reused context |
| Accepted when | No caller can set `FRESH` directly |
| Risk | The forecast and its run time are fetched separately and may not match. If they cannot be matched, the result is `INSUFFICIENT`. |

### Stage 4: terrain asset

| | |
|---|---|
| Objective | Store 72 horizon angles per sample with quality codes, tunnel list and height differences. Fix F10, F12, L7 and the data part of F9. |
| Covers | R02, T02 |
| Changes | A new build script, a loader in `backend/io/`, `data/terrain/<version>/` |
| Needs | D4, D5, D6 |
| Tests | Rebuilding gives identical bytes. Checksum, missing data, quality flags, tunnels and sample weights. |
| Accepted when | All 242 samples load without mapping libraries, and the flags match the evidence report |
| Risk | Rounding or platform differences could change the file hash. Store whole-number units. |

### Stage 5: sun and shade

| | |
|---|---|
| Objective | NIGHT, SHADED or SUNLIT for each sample, plus segment and recent-shade fractions |
| Covers | R02, T02 |
| Changes | A new `backend/domain/` module with no new runtime library |
| Needs | Stage 4 |
| Tests | Comparison with `pvlib` over the winter, NREL's published example, sunrise and sunset, wrap at north, all-night window, missing directions |
| Accepted when | The agreed error limit against `pvlib` is met, and time per assessment is measured |
| Risk | About 25,000 sun positions per trip may be slow. Measure before optimising. |

### Stage 6: rule evaluator, without real thresholds

| | |
|---|---|
| Objective | Read, check and run a rules file. Produce C1 results with full traces. |
| Covers | R06, R11, T06 |
| Changes | A new C1 module, `config/` rules format, packaging. I suggest JSON, which the package already reads. |
| Needs | D2, stages 2 and 5 |
| Tests | Made-up rules in `tests/` only: below, at and above each cutoff, missing required and optional inputs, no double counting of snow, shade never causing HIGH alone, missing hours, invalid files refused |
| Accepted when | The draft file is refused as not publishable, and "publishable" comes from the checked file |
| Risk | Test values being mistaken for real ones. They must never leave `tests/`. |

### Stage 7: complete official access

| | |
|---|---|
| Objective | Superseding records, uncertain location and a checked record set. Fix L2 and L4. |
| Covers | R10, T10 |
| Changes | `access.py`, `models.py`, a loader in `backend/io/`, an empty versioned record set |
| Needs | D12, stage 2 |
| Tests | Superseded closure and opening, uncertain match, conflict, empty set. All current notice tests still pass. |
| Accepted when | An empty set gives "unverified" and never OPEN |
| Risk | Weakening your notice rules. Existing tests must not be changed to pass. |

### Stage 8: real context, coverage and outlook

| | |
|---|---|
| Objective | Build LIVE and replay contexts from stored data. Add dates, coverage for visited points, the day outlook, and F17. |
| Covers | R04, R05, R13, T04, T05 |
| Changes | A context builder, `boundary.py`, a new outlook module |
| Needs | D10, stages 1 to 7, and separate approval of the outlook response |
| Tests | Midnight, partial days, gaps per point, past departures, no shared data between modes, outlook equal to direct C1, hourly distances adding up |
| Accepted when | Test rules run through the full private path, and public requests are refused with `RULES_NOT_PUBLISHABLE` |
| Health | Reported as `UNAVAILABLE` until real health data exists |
| Risk | A fallback to test data. There must be none. |

### Stage 9: your approved rules. **Owner gate**

| | |
|---|---|
| Objective | Enter, test and freeze the approved cutoffs |
| Covers | R06, T06 |
| Changes | The rules file, `docs/decisions.md`, rule tests |
| Needs | **D1**, D2, D3, stage 6 |
| Tests | For every HIGH rule: one case that fires, one just outside, one with missing input, one without shade |
| Accepted when | You approve the dated file. Its hash is recorded **before** any real trip is run. |
| Risk | Choosing cutoffs to get an attractive demo. PRD §6.4 forbids it. |

### Stage 10: first genuine trip. **Owner gate**

| | |
|---|---|
| Objective | Run the trips fixed in D7 on the January data and decide on the replay |
| Covers | R08, R09, R11, R14, R16, T17 |
| Changes | Replay manifest, evidence report, an end-to-end test |
| Needs | D7, D8, stages 8 and 9 |
| Tests | Same result and IDs twice, offline and on a clean copy. Hand-check at least one segment against the raw data. |
| Accepted when | You accept the recorded result, whatever it shows |
| Risk | No change on the return trip, or many UNKNOWN segments. Report it. Do not adjust the rules. |

### Stage 11: internal LIVE check and M3 exit. **Owner gate**

| | |
|---|---|
| Objective | Assess one genuine current forecast on this PC and complete section 7 |
| Covers | R03, R04, R06 |
| Changes | Evidence only |
| Needs | D13, stages 3, 8 and 9 |
| Tests | Freshness, coverage, past departure, stale result refused |
| Accepted when | You approve M3 exit |
| Risk | Calling this a deployment. It is not one. |

### Critical path

```text
schema approval → 1 → 2 → ┐
D4–D6 → 4 → 5 → 6 → 8 → 9 → 10 → M3 exit
D1 (start now) ────────→ 9
3, 7 ─────────────→ 8        3 and D13 → 11
```

Stages run one at a time. Stages 3 and 7 do not depend on terrain, so they can be moved if a terrain decision is late.

### Earliest legitimate LIVE classification

**After stage 9, in stage 11, on this PC and for internal use.** By then the rules are approved and frozen, the forecast's age is known, the terrain is stored and past departures are refused.

**Public LIVE results come later.** They also need the deployed system and a real scheduled run, which belong to M4 and the deferred part of M2.

### Schedule risk

PRD §16.3 planned a complete real trip and deployed ingestion for 18 December, a feature freeze on 19 December at 18:00 IST, and internal submission on 20 December at 20:30 IST. Neither of the items planned for 18 December exists yet. If time runs short, PRD §2.3 says to drop extras first and report missing required parts openly.

## 7. M3 exit checklist

| Exit check | Now |
|---|---|
| Approved rules, with reasons and a recorded hash | ☐ Blocked by D1 |
| C1 runs those rules and explains every result | ☐ |
| C2 uses C1 on the real road | ☐ |
| C3 handles superseded and uncertain records | ☐ |
| Coverage limits, gaps and partial days checked | ☐ Partly |
| Outlook data matches direct C1 | ☐ |
| Tier distances add up on a real trip | ☐ Artificial exposure only |
| JRM checked on a real trip | ☐ Artificial exposure only |
| Stay comparison checked on a real trip | ☐ Artificial exposure only |
| Traces show weather point, interval, threshold, sun, quality and omissions | ☐ |
| At least one genuine end-to-end trip, reproducible offline | ☐ |
| F7, F9, F10, F12, F13, F14, F15 and F16 closed with tests | ☐ |
| F8 and F17 closed before any LIVE result | ☐ |
| All Python and TypeScript tests pass from a clean copy | ☑ On this baseline. Repeat at exit. |
| Owner approval | ☐ |

## 8. Risks and prohibited items

### Main risks

| Risk | Response |
|---|---|
| Thresholds arrive late | Start D1 now. Stages 1 to 8 do not need them. |
| Thresholds fitted to January | Reasons from outside the data, and a recorded hash before any run |
| Too many UNKNOWN segments. One is enough to stop a full trip passing. | Decide D4 and D5 knowing that 19 segments are affected |
| Five weather points fall in three forecast cells, or two for the replay | Say so in every trace. Never imply five separate forecasts. |
| Temperature error near freezing | D3, and show the height difference |
| Slow shade calculation | Measure in stage 5 |

### Prohibited until evidence exists

- Classifying any real segment, even internally, before D1 is approved.
- Putting a suggested or placeholder threshold in the code or rules file.
- Calling a forecast `FRESH` before stage 3.
- Calling the January replay accepted before stage 10.
- Treating missing, night or weak terrain data as LOW.
- Saying a road is open because of weather, or because a notice expired.
- Claiming ice, wetness, snow on the road, grip or safety.
- Using test data in LIVE or replay.
- Claiming accuracy, deployment, AWS operation or Linux support.
- Changing a rule after seeing a trip result, unless it gets a new version, a reason and your approval.

## 9. How this was checked

| Item | Detail |
|---|---|
| Specification | All 905 lines of the PRD. SHA-256 begins `95dd977171466aac`. |
| Code | Every file in `backend/`. In `scripts/`, all of `terrain.py`, `import_replay.py` and `common.py`, and parts of the others. |
| Contract and settings | All types in `contracts/ww.v1.schema.json`, all of `config/`, `pyproject.toml` |
| Data | Road, mapping, replay and terrain manifests, and the M2 evidence files. Heights were recalculated from the terrain tile after checking its checksum. |
| Tests | All test names, and the tests cited above |
| Commands | `python -m pytest`: 348 passed on Python 3.14, and 316 passed with 6 skipped on 3.13 without mapping libraries. `python -m scripts.check_package`: package starts (3.14). `npm test`: types match, 2 passed. |
| Findings | F7 to F10, F12 to F17, L2, L3 and L4 were reproduced by running or measuring. The other LOW findings were checked by reading, except where stated. |

**Limitations**

- Findings were reproduced with temporary scripts outside the repository. They are not stored as tests.
- The schema in section 4.2 was tested with made-up examples only.
- The malformed weather cases are examples, not a complete list.
- The 6.5 °C per km figure only illustrates the size of F9. It is not a proposed correction.
- No website, weather service or AWS account was contacted.
- Everything ran on Windows. The speed figures are from this PC and not from AWS.
- The audit's informational notes I1 to I5 were not reassessed.
