# WinterWay | Master PRD and construction guide

**Revision 3.0 · 17 December 2026 · Winter Hacks India · WeMakeDevs × AWS Builder Center**  
**Status** Construction baseline. This document supersedes Master PRD 2.0 and incorporates product specifications 2.0 and 2.1. It specifies a build. The team has yet to establish the actual data, deployed results and user evaluation.

> **The question the product answers**  
> “If I go to Narkanda today, what changes on the same road when I come back? Would a shorter visit make a difference?”

WinterWay helps a traveller plan a round trip on the Shimla–Narkanda mountain road. The traveller sees where winter weather and terrain indicators change, how many kilometres are affected, when they would reach those stretches in each direction and which part of their plan they could change. A separate line always tells them whether road access has been officially verified.

**The signature interaction** is to tap the same stretch on two aligned journey strips, see why its return assessment changed, compare the smallest tested reduction in the stay that removes the HIGH trigger across the whole trip, and test a 15-minute late return. Every displayed difference comes from the same data and evaluator. An improvement may be fragile, impossible, or impossible to assess. Show each outcome honestly.

## 0. How to use this file

Read §§0–3 before any assignment, the relevant contracts in §§4–13, and the tests in §§14–15. The complete document is self-contained. A new team member should start with §16. An AI agent should use §18. In a short context, preserve the scope table, shared data contract, decision rules and relevant tests together. Do not truncate the uncertainty rules.

| Need | Read |
|---|---|
| Product goal, scope, changes and user flow | §§1–3 |
| Data preparation, weather, terrain and exposure | §§4–7 |
| Travel solver, comparisons, access and explanations | §§8–9 |
| AWS, request boundaries, contracts and cache rules | §§10–11 |
| Existing proposals, screens and copy | §§12–13 |
| Reproducible fixture, acceptance tests and release criteria | §§14–15 |
| First build tasks, deadlines, demo, handoff and source notes | §§16–20 |

### 0.1 Decision authority

1. Follow the project owner's latest explicit direction, event rules and applicable safety and security requirements. Record an approved change in the shared decision log with the impacted IDs and tests.
2. Use this file for product decisions. Earlier PRDs and PDFs are provenance only. An AI suggestion, old mockup, fixture or generated README cannot silently supersede it.
3. **P0** is required. **P1** is a planned enhancement if the core works and time permits. **P2** is expendable. **Future** is outside this build. **Verify** means an external fact or material parameter still needs measurement, documented rationale or approval. Record missing facts, keep independent work moving and withhold the affected claim.
4. This revision chooses concrete implementation defaults where the previous PRD left teams free to diverge. Retain a working, compatible repository convention through a documented mapping. Never create parallel engines or endpoints to match a filename preference.
5. Keep one owner for changes to the domain contract and one reviewed commit for each cross-cutting change. A human review is needed for substantive product or model changes. Routine tests, small fixes and work already delegated can continue without repeated permission.

### 0.2 What changed in this revision

| Earlier risk | Construction decision | Test or proof |
|---|---|---|
| The traveller had to interpret many charts before finding an alternative | Compare the same stretch out and back, then present one bounded stay adjustment with an overrun check. Keep the original plan visible. | T16, §14 |
| Separate tools could produce incompatible verdicts | One evaluator, a fixed data context, one set of warnings and two direction-specific timestamp sequences. | T08–T11 |
| Every matrix cell could call the full solver with its own delay sweep | Compute each distinct leg once per request. Compute resilience and traces for the selected trip only. | T14, §8.7 |
| Live status, historical replay and weather clocks could leak into each other | Separate live and replay contexts. Use current cloud health only for the labelled live pipeline. | T17–T18 |
| UTC hourly samples could be labelled as whole IST hours | Keep real instants, including local half-hours. Define point and interval lookups separately. | T03–T05 |
| The old API split one data context across several reads | Bootstrap once and use three bounded computations. Return the selected trace inline. | T21 |
| Terrain preparation and replay discovery might block the whole build | Prove a small genuine route sample first. In parallel, test the solver with an isolated two-segment fixture. | §§14–16 |

**Retained scope.** The original idea included real snowplough service history, snow reaccumulation, daily commuters, alternative routes and destination selection. The hackathon can address the timing problem without fleet hardware. Its pilot covers one road. Only independent official evidence may verify access. The app cannot measure actual road snow, detect black ice, certify travel safety, guarantee an opening, predict a closure or tell a driver to speed up. No score or selection probability belongs in product code.

---

## 1. Product, users and success

A mountain trip can look manageable at the origin while a particular road stretch has different forecast conditions several hours later. A tourist controls when to leave and how long to stay. A resident can also compare supported out-and-back journeys between corridor waypoints. Weather providers describe the atmosphere. Terrain geometry estimates daylight obstruction. Neither establishes the condition of the pavement. The product helps the user understand the consequences of **their timing choice**.

| User | Decision | What a successful first use looks like |
|---|---|---|
| Tourist staying in Shimla | Can I keep my planned visit length, and what would I give up if I change it? | Can identify the changed stretch, difference in expected passage and effect of a shorter stay. |
| Resident making an out-and-back trip | Does delaying departure change the journey assessment? | Can compare +0, +30 and +60 minutes, see incomplete coverage and locate a relevant segment. |
| Judge or reviewer | Can I reproduce this result and see where AWS helped? | Can use one-click historical replay, inspect an exact rule and match a real ingestion record to the app. |

**Product success means the traveller can answer five questions.** Which stretch changed? What time would I be there in each direction? How much of my trip is affected? What adjustment did the model actually evaluate? What remains unverified?

A prototype usability target is for at least four of five first-time testers, if recruited, to identify the return warning, locate the stretch and describe an alternative without coaching within one minute. Ask all testers whether the result means the road is officially open. Treat any mistaken “yes” on a model-only result as a copy or layout problem. Record observed outcomes, participant count and changes. This is a proposed test, with no results claimed.

**Competitive framing.** Route weather at estimated arrival and elevation profiles already exist [3]. Demonstrate the complete round trip, the same road under two passage times, the smallest tested change to a stay and how easily that improvement disappears. Avoid “first in the world” claims.

---

## 2. User journey and scope

### 2.1 Main flow

1. Open LIVE. Show source, model, usable coverage, last successful refresh, health and road evidence separately. Show a prominent action to replay a documented winter example.
2. Start with Shimla → Narkanda on the validated corridor. Allow other supported named endpoints in either order. Pick a covered departure in IST, planned stay and, when comparing adjustments, minimum acceptable stay. Ask for vehicle class only where it can affect a real restriction or labelled demonstration. Show the 28 km/h modelling assumption.
3. Assess once. Render full-trip headline and all relevant warnings, separate road-access line, departure and estimated return, two aligned strips and a map with a single selected segment. Include both time stamps at the selected stretch.
4. Offer “Compare a shorter stay” when eligible. Compute the nearest qualifying earlier return within the user's minimum and show exactly what changed. Keep the current plan if no adjustment is needed. If blocked or incomplete, explain why a comparison cannot be supported.
5. Preview the candidate alongside the baseline. Show the result of leaving the destination 15 minutes later. Only “Use this plan” changes the selected stay. Provide “Restore original”. Re-evaluate the resulting selected plan once and check that the displayed result matches the preview.
6. Allow initial-departure delays, optional matrix and day outlook exploration within the same data context. A new live forecast requires an explicit refresh of the comparison as a unit. Show the model inputs and evidence behind each selected result.
7. Historical mode repeats this flow with its own period, declared model, evidence and clock. Reset removes all historical/simulated input and reloads the true LIVE state.

### 2.2 Core register

| ID | P0 outcome | Acceptance |
|---|---|---|
| R01 | Validated ordered NH-5 road geometry, waypoint positions and measured distance | T01 |
| R02 | Versioned GLO-30 elevation and daylight terrain-shadow estimates | T02 |
| R03 | One declared hourly weather model, five control points, validated ingestion | T03 |
| R04 | Real coverage, IST date/time selection, partial days and date rollover | T04 |
| R05 | Corridor Day Outlook data/API, kilometres per tier per available hour | T05 |
| R06 | Reproducible qualitative exposure rules with input and uncertainty records | T06 |
| R07 | MapLibre map, geographic distance spans, two aligned journey strips and linked details | T07 |
| R08 | Outbound, stay and reversed return model with a defined segment passage time | T08 |
| R09 | Initial departure delays and Journey Resilience Margin (JRM) | T09 |
| R10 | Independent official access, restrictions, evidence quality and provenance | T10 |
| R11 | Backend Decision Trace with reproducible inputs and explanations | T11 |
| R12 | Actual AWS deployment with scheduled ingestion and callable hosted UI | T12 |
| R13 | Automated checks, truthful failure states and integrated demonstration | T13, T19, T21 |
| R14 | One-click reproducible Historical Reanalysis Judge Demo Mode and reset | T17 |
| R15 | Real cloud ingestion status and evidence from the same successful run | T18 |
| R16 | Bounded stay comparison, full-trip recheck and 15-minute overrun test | T15–T16 |

R16 is the only new P0 outcome. The paired strips extend R07 using its existing distance data. It combines the existing return-departure search and comparison into a single small interaction. It reuses the selected outbound assessment and the return evaluator. It does not require a matrix or a general optimiser.

### 2.3 Build order and cuts

| ID or group | Decision |
|---|---|
| A01 · P1 | Departure × Stay Matrix. Build first among advanced visual analyses. One 6 × 4 grid. |
| A02 | The paired outbound and return comparison is absorbed into R07/R08. The extra origin-only snapshot card is expendable. |
| A03 | The backward return search is absorbed into R16. No second clock or conflicting “latest” calculator. |
| A04, A05 | Retired aliases for R14 and R15. Both remain P0. |
| A06 · P1 | One shared analytics panel, Matrix first and Corridor Day Outlook second. Hide unfinished tabs. Full Outlook heatmap polish can be deferred, R05 data/API remains. |
| O01–O03 · P2 | Optional named-waypoint turnaround what-if with documented 15-minute dwell, printable summary, cosmetic refinements. Avoid implying there is a physical place to turn. |
| E01–E09 | See §12 for the exact disposition of each earlier proposal. |

**If time slips**, drop P2, unassigned extras, elaborate charts, the origin-only card and then P1 visualisations. Preserve one functional end-to-end trip, measured distance, terrain, delay comparisons, R16, replay, real cloud evidence, errors and a readable recording. A missing mandatory capability is an explicit release gap. Never fill it with a preselected favourable result.

**Excluded for this event** are a second corridor, dynamic alternative-road navigation, traffic estimation, snowplough hardware or IoT simulation, MQTT, crowdsourced public reports or reputation, user accounts/admin dashboards, SNS, random synthetic live feeds, offline map syncing, AWS Location Service, LLM chat, Bedrock/Strands, ML training, 3D terrain animation and physical traction, wetness or snow-depth-on-pavement claims. Stateless replay evidence presets remain permitted.

---

## 3. One calculation path

Build a single shared Python domain package with two Lambda entry points, a React + TypeScript frontend using MapLibre, and one AWS SAM stack for backend resources. This is the default for a new repository. Keep existing compatible choices if already integrated. Pin dependency and runtime versions in the repository after checking support. No earlier implementation is assumed. For the first build, give each team member the same schema, fixture and accepted rule version.

~~~text
Build once per route version
  OSM centreline + Copernicus DSM
    → validate, measure, split at named waypoints, precompute horizons
    → route and terrain objects + manifest in S3

Refresh once per scheduled run
  EventBridge Scheduler → ForecastIngestionFn → one five-location weather request
    → normalise, validate, write immutable snapshot to S3
    → conditional publication in DynamoDB → actual app health

Compute once per distinct input in a request
  Amplify app → API Gateway HTTP API → CoreApiFn
    → resolve and validate one versioned context
    → schedule segment passage times for each journey leg
    → C1 environmental exposure + C3 official evidence at each traversal
    → C2 aggregate, compare, explain → response → aligned UI

Replay
  Verified historical S3 manifest → same domain package and route
    → separate historical clock, evidence and persistent labels
~~~

C2 orchestrates timing and aggregation. C1 never decides access. C3 never changes the weather tier. The frontend sends inputs and displays derived outputs. The same rule function drives the day outlook, trip, delay tests, matrix and return search. One code path handles both weather modes after their input adapters.

| Concern | Compute at | Never repeat |
|---|---|---|
| Distance, segment boundaries, weather-point mapping, terrain horizons | Route build | No raw DEM or OSM retrieval inside a trip Lambda. |
| Point arrays, units, interval validity, coverage and gaps | Ingestion or replay import | No weather call on map clicks, matrix cells or delay runs. |
| Solar position, shade and forecast at a passage | Exact requested passage instant | No rounding to the nearest heatmap cell or interpolating ordinal tiers. |
| Full segment detail and decision trace | Selected trip, selected comparison or requested Outlook cell | No trace documents for every alternative in the matrix. |
| Warnings, tier distances, official blocks and clock results | Backend | No reclassification, recommendation or veto logic in React. |

### 3.1 Shared calculation context

A context binds mode, weather snapshot ID, model, route and terrain versions, mapping/config version, ruleset, evidence version, engine version and the freshness evaluation reference. Use one context for all views in a comparison. The app can display the latest live cloud health independently of the selected historical data. Use the published manifest timestamp for the stable LIVE reference. Compute freshness and future-departure eligibility against the current server time once per request, and invalidate comparisons if either changes. Check the final effective departure separately when a plan is applied. Do not hash wall-clock seconds into trace IDs.

- **LIVE** has a server-issued reference time. Recheck coverage, freshness and the current evidence revision on each request, even on a warm function. If the pinned context becomes stale, superseded or invalid, return a refresh reason. Mark visible prior values as prior results, disable adopting a plan, and reload all dependent views together. Do not silently compare a new snapshot with an old one.
- **HISTORICAL_REPLAY** has a fixed manifest, clock and rules, plus a separate optional simulation preset. Do not expire a historical dataset by comparing its age to the live forecast policy. Validate checksum, recorded reference time and analysis bounds instead. The same replay input should yield the same trace after reset.
- **Tests** use a private fixture adapter, outside both public modes. A test never writes a live pointer or appears in a recording as observed weather.
- Use stable version IDs in response data and a separate request ID for logs. Stable trace hashes exclude deployment timing, volatile invocation IDs and display strings. A digest identifies content and does not confer authority to submit arbitrary facts.

---

## 4. Fixed decisions and checks before coding

| Property | Baseline |
|---|---|
| Pilot | Shimla → Dhalli → Kufri → Fagu → Theog → Matiana → Narkanda, NH-5, Himachal Pradesh. Named subroutes supported. |
| Original and return distance | Kilometres along the validated road measured from Shimla. Keep this coordinate even on subroutes or in reverse. |
| Geometry | OpenStreetMap centreline, roughly 250 m road samples and 1–2 km analysis segments. Respect endpoint boundaries and actual residual lengths. |
| Terrain | Copernicus DEM GLO-30 DSM. Horizon rays at 72 azimuths spaced 5°, beginning about 30 m away and extending up to 8 km. |
| Five weather control points | Shimla, Kufri, Theog, Matiana and Narkanda. Verify exact coordinates for each. |
| Weather horizon | Target rolling 48 hours, with actual temporal coverage authoritative. Request lookback and a bracketing endpoint where supported. |
| Time | UTC internally, Asia/Kolkata for user inputs and display, ISO timestamps with offset. Use local date on every midnight crossing. |
| Travel | Fixed 28 km/h, no speed or vehicle adjustments. Entry, midpoint passage and exit from cumulative length. |
| Stay | Whole minutes, 0–240 inclusive for this prototype. Default planned stay 120 min. Minimum for comparison must be provided or explicitly accepted, between 0 and planned duration. |
| Delay sensitivity | +0/+30/+60 min at origin, JRM at 0 to 120 min inclusive in 15-minute steps relative to each case. |
| Shorter stay | Search backward from planned return departure in 15-minute steps, never before arrival or agreed minimum. Overrun changes return departure only. |
| Matrix | 08:00 through 13:00 IST inclusive in hourly steps, crossed with 1, 2, 3 and 4 hour stays, baseline delay zero. |
| Official closure ageing | Mark stale at 12 hours from official publication or latest confirmation. Retain conservative closure until official clearance. |
| Access | UNKNOWN by default. No automatic OPEN from weather. |
| Release clock | Internal schedule in §16. The owner can update scope through §18. |

**New engineering defaults in v3** include the stay range, midpoint convention, 15-minute overrun, comparison criteria, four endpoint shapes and cache policy. These are product choices made for a small first build. They carry no scientific calibration.

### 4.1 Preflight register

| Verify | Evidence required | When missing |
|---|---|---|
| Road asset, licence and exact waypoints | Source IDs, date, checksum, coordinate reference system, snapped endpoints and ordered-length report | Block route calculation. Do not insert an illustrative length. |
| DEM coverage and solar routine | Tile references, date, datum, coverage including horizon buffer, no-data report and solar sanity cases | Preserve unavailable terrain and withhold affected required classifications. |
| Live model and queries | One named model tested at all five points. Save returned coordinates/elevation, variable and time units, coverage, gaps, model selection and source terms. | Do not infer capability from the docs. Keep LIVE unavailable until validated. |
| Numeric C1 rules and input policy | Versioned table with cutoffs, rationale, units, feature dependencies, equality tests and reviewer. | Exercise fixtures only. No live classification with unapproved substitutes. |
| Update cadence and stale threshold | Record chosen polling interval, maximum allowed age, available source issue/run time, successful retrieval age and status transitions. | Never show fresh from an unspecified policy. |
| Historical asset | Explicit single reanalysis model, period, five points, retrieval time, coverage, units and checksum. Record trip input and actual outputs. | Replay unavailable and release gate open. |
| Access evidence | Authority, link, scope, timestamp, validity and vehicle taxonomy if a record exists | No feed is a supported condition. Show unverified access. |
| Cloud and tiles | Region, permitted credentials, tested SAM runtime, licensed tile provider, restrictions, attribution, cost controls | Report provisioning gaps. A legible list/strip still works if the basemap fails. |

Keep a small versioned manifest for each dataset and one rules configuration. A stage can use fixtures to test a contract without claiming the corresponding preflight passed. The fixture in §14 verifies only the stated examples. Source files, deployed services and user trials require their own checks.

---

## 5. Geometry, terrain and exposure distance

### 5.1 Route asset

Build the actual road shape from ordered OSM ways or a validated route relation. Inspect continuity, directional consistency, waypoint order, duplicate/backtracking fragments and reasonable endpoint snaps. Never connect towns with straight chords. Retain source attribution [8]. Store GeoJSON coordinates in longitude, latitude order. Use geodesic or an appropriate documented metric projection for lengths. Preserve full internal precision.

Split at the seven verified waypoints before grouping samples. Use stable segment IDs scoped to the route version. Record measured start/end chainage, length, geometry reference, weighted sample positions, weather-point ID, elevation and quality flags. Split or clip precisely at any selectable endpoint so no trip counts an unwanted segment. Use one canonical geometry direction. Return traversal reverses order and entry/exit while geographic ranges stay unchanged.

Compute the nearest weather control point from the segment's road-distance midpoint by documented geodesic distance. Break exact ties by stable point ID. Log the provider's returned coordinates separately from requested locations. Nearby points may resolve to the same underlying grid. Report that overlap in the data audit. Five configured locations do not guarantee five independent forecasts.

### 5.2 Terrain model

GLO-30 represents surfaces, including vegetation and structures [7]. Project rays consistently with true north and the solar azimuth convention. Sample the terrain profile offline. For each road sample and each azimuth bin, store the largest obstruction angle from the elevation difference and horizontal distance along that ray, plus validity. Verify metric units, vertical references, missing rasters and the area beyond the road. Retain limitations for canopy, DSM resolution, interpolation and any omitted curvature or refraction correction. Keep elevation/grade descriptive. Never alter the 28 km/h travel model through grade.

**Default implementation.** Check sun altitude and azimuth with a tested solar library for each timestamp and sample. At or below the astronomical horizon, label NIGHT. During daylight, interpolate valid bounding azimuth bins with circular wrap around north. A solar altitude at or below the estimated obstruction angle means SHADED, otherwise SUNLIT. Missing required bins produce UNKNOWN. These labels describe geometric potential for direct sunlight. Clouds, road treatment, ground heat and ice are unobserved.

Represent the segment by the fraction of valid daylight road length in estimated terrain shadow. Weight each sample by the length it represents, so short end spans cannot dominate. For a recent-shade indicator use the mean of the valid fractions at passage and 15, 30 and 45 minutes earlier, omitting night positions. All-night windows have no daylight fraction. Preserve NIGHT separately. Missing required daylight observations prevent using that feature as known. Show the sample count, daylight denominator and configuration version. This one-hour design is an engineering convention to test, with no implied physical ice model.

### 5.3 Distances, ranges and paired stretches

Sum actual segment lengths by LOW, MODERATE, ELEVATED, HIGH and UNKNOWN per leg. Counts must conserve analysed length. Keep unrounded metres internally and round for display only. Merge consecutive same-tier flagged segments only within the same leg. Do not join across unknowns, other tiers or a geographic gap. State start, end, length and expected passage for each range.

For the two-strip view, align segment IDs at identical horizontal chainage, use arrows for travel direction and show “from Shimla” on the axis. Hover or tap once to show both passage times for the same segment, both rules and any evidence changes. The map highlights only the selected geography and switches its colour context by leg. A round trip may count a physical stretch twice. Label those totals as distance travelled. For “new on return”, count each segment once when outbound is known below HIGH and return is HIGH. Report unknown pairs separately. Preserve warnings beyond the selected segment.

---

## 6. Weather and replay

### 6.1 One batch per refresh

Use the Open-Meteo forecast endpoint [4]. Submit the five verified coordinates as ordered comma-separated latitude and longitude lists in one request with an explicit single model. First candidate to probe is GFS Global, subject to the actual supported identifier, coverage and variable checks [5]. Do not use automatic combined model selection. Verify the array has exactly five expected location records in the documented order and inspect any unexpected grid displacement. Compare a small probe to individual locations once during preflight. Only split the batch if a verified provider constraint requires it. Bound retries and log reasons.

~~~text
GET https://api.open-meteo.com/v1/forecast
latitude=<verified ordered list of five>
longitude=<paired ordered list of five>
models=<one verified model identifier>
hourly=temperature_2m,dew_point_2m,precipitation,snowfall
timezone=GMT
timeformat=unixtime
temperature_unit=celsius
precipitation_unit=mm
past_hours=4
forecast_hours=50
~~~

This is a request template to test. Restrict the prototype to five configured points per live batch and a declared maximum accepted horizon. Use the provider’s default location downscaling consistently and retain the returned elevation metadata. Do not apply an additional lapse-rate correction in C1. Lookback and the extra forecast hours are for a three-hour trend and time bracketing. Expose at most the intended rolling 48 hours from valid data. Use snowfall only if verified for the selected model. If unsupported, record its absence, remove it from the model-specific request and disable dependent optional rules. Never request unsupported snow depth or borrow another model. Validate monotonic UTC timestamps, unique indices, units, nulls, gaps, array lengths and source availability. Reject wrong shape/model or a missing required column. For an isolated missing value keep its gap, mark impacted evaluations UNKNOWN and label availability partial. Reject a batch with no usable common coverage. Save the normalized manifest with the raw payload for a reproducible snapshot.

### 6.2 Time alignment rules that all callers share

| Field | Lookup at expected passage t |
|---|---|
| Air temperature and dewpoint, °C | Use exact sample or interpolate between adjacent valid hourly samples from the same point/model. Never bridge a missing hour. |
| Precipitation in mm and supported snowfall in cm | With verified preceding-hour sums, use the interval ending at the first timestamp at or after t. For an exact boundary use the interval ending at t. Record the start and end. Never interpolate hourly totals. |
| Dewpoint depression | Air temperature minus dewpoint in °C. An atmospheric moisture indicator. |
| Three-hour trend | Air temperature at t minus air temperature three hours earlier. Missing lookback means unavailable. |
| Solar obstruction | Evaluate at the exact representative timestamp with corresponding static terrain. |
| Time bounds | Require the whole journey through its final return within declared time coverage, plus the exact supporting samples for each required feature. Missing lookups never wrap to another date. |

The time rule for precipitation means the **forecast total during the hour containing passage**. Part of that hour may fall after passage. Do not interpret it as snow already accumulated on the road, split the total linearly or add snowfall to total precipitation a second time [4]. If a provider marks a different interval convention, update the adapter and tests before use.

**IST edge case.** An hourly UTC sample at 05:00 corresponds to 10:30 IST. A 10:45 IST passage is at 05:15 UTC. Interpolate temperature one quarter from 05:00 to 06:00 UTC. For a preceding-hour sum, use the total ending 06:00 UTC, which is 11:30 IST. A passage exactly at 10:30 IST uses the sum ending 05:00 UTC. Show the true local hour labels, including :30. Do not label the underlying values as 10:00 or 11:00 IST.

### 6.3 Coverage and Outlook

Select actual source timestamps in the chosen IST calendar day. For the full corridor, use the union of known actual timestamps and mark gaps per point. Check trip eligibility using only the points visited. Compute the dashboard’s shared coverage bound from the required point and variable intersections, flagging any interior holes separately. The provider retrieval buffer is never a user-selectable extension of the live horizon. Display available local hours and identify gaps, partial days and coverage end. Earliest or latest supported departure is derived from the real time bounds. Reject a wholly unsupported departure. If a valid starting time leads outside coverage on return, preserve the known outbound result and show incomplete return and trip. Never relabel an unsupported cell as LOW. Do not silently select a different date.

R05 evaluates full-corridor C1 for every actual available hour and segment, with hourly totals, contiguous flagged ranges and trace references. This is independent of any traveller's itinerary. The selected trip evaluates exact non-hourly passage times. A neighbouring hourly cell can differ from the trip. Explain that distinction at selection. If displaying the tab, horizontal axis is chainage and vertical axis is local hour. Display gaps as missing and mark a partial day explicitly.

### 6.4 Historical replay that cannot drift

Probe one explicit ERA5 reanalysis dataset as a candidate [6]. A useful search period is 22–24 January 2026 IST because regional snowfall was reported on 23 January [9]. This is a lead for retrieving data. It establishes neither a particular road closure nor any expected WinterWay output. No model, period or scenario is accepted until the full five-point request and actual evaluation are verified.

1. Import the candidate with an appropriate time buffer and exact source, model, point, unit and interval checks. Store only the selected demonstrable replay with an immutable manifest and checksum. Log period, timezone, retrieval time, availability, configuration versions and preset. Use the route and same rules/solver as LIVE. The weather source for replay is explicitly separate. Historical mode uses the same solar algorithm and historical timestamps, never the current day’s sun position.
2. Run the real solver across eligible itineraries. Prefer a fully covered example where a stretch worsens on return and the user can compare a smaller stay. Save the chosen inputs and expected trace digest. State why it was selected. Do not adjust thresholds to obtain a desired demonstration. If the contrast is absent, show what happened or find a separately documented candidate and repeat.
3. Display **HISTORICAL REANALYSIS** with dates and model throughout replay. It reconstructs past weather. It does not show forecast skill, current road conditions or verified historical access.
4. Optional stateless SIMULATED restriction/conflict presets run inside the replay namespace only. The service rejects them in LIVE. Reset clears selected alternatives, results, visual selections, stale requests and simulated evidence before loading current LIVE.
5. The deployable replay must work on a cold start without calling the weather provider. Corrupt or missing history returns a labelled error. The live pipeline panel is kept separate even while playing a historical trip.


## 7. C1 environmental exposure

C1 receives a segment, exact UTC passage and resolved context. It returns a qualitative modelled tier, feature availability, contributing and omitted rule IDs, raw and normalized input references, geometry and forecast provenance. It never emits an access decision.

| Tier | User interpretation | Consequence |
|---|---|---|
| LOW | Required indicators were assessed and no configured warning fired | Show the baseline rule and source limitations. |
| MODERATE | A configured winter indicator merits attention | Retain a visible warning even if the model check passes. |
| ELEVATED | A stronger combination of indicators applies | Highlight range and expected passage prominently. |
| HIGH | At least one configured HIGH condition is satisfied | Block a whole-trip model pass and explain the rule. |
| UNKNOWN | Required input, coverage or evaluation is unavailable | Explain the gap, retain other known warnings and withhold a pass. |

### 7.1 Deterministic rule design

Maintain a reviewable decision table in one rules file. Store thresholds with units and exact comparison operators, version, required inputs, feature dependencies, valid time policy, priority, effect and plain-language explanation. Freeze the table before comparing historical output. Publish it with tests. The project has no measured pavement target or trained risk probability.

| Rule family | Inputs | Implementation boundary |
|---|---|---|
| Availability | Required temperature, dewpoint, precipitation, valid time, required terrain features and freshness | Return UNKNOWN for missing required inputs. Night is a valid astronomical state. Missing elevation or a required daylight horizon is a data gap. |
| Cold and moisture | Temperature, precipitation and dewpoint depression | Use explicit named predicates. Distinguish precipitation from an atmospheric moisture proxy. |
| Forecast snowfall | Supported snowfall with known interval and unit | Precipitation already includes snow. Use a configured alternative or modifier rather than two votes for the same event. |
| Recent atmospheric change | Three-hour temperature change with genuine support | Skip only if explicitly optional. Never manufacture earlier temperatures. |
| Persistent terrain shade | Valid daylight fraction, recent daylight support, temperature and relevant weather predicate | A terrain modifier must have atmospheric context. Shade or night alone cannot establish a HIGH road hazard. |
| Default | All required gates satisfied and no qualifying warnings | Explicit baseline rule for LOW with trace. |

For a valid record evaluate every eligible rule and keep the strongest applicable tier in the order LOW, MODERATE, ELEVATED, HIGH. Do not add numeric risk points. Missing required data takes precedence at that segment. Preserve independently supported warning evidence in the trace. A known HIGH elsewhere is still material. For missing optional snowfall or trend, list the disabled rule and the resulting limitation near the summary. If an input essential to every meaningful configured rule is absent, fail the rule configuration or assessment instead of falling through to LOW.

**Build rule for a new team.** Implement the rule evaluator and fixtures immediately. A designated model owner must enter and document the actual numeric prototype cutoffs, boundary cases and approval in the versioned configuration before enabling real-data tiers. There are no verified numerical exposure cutoffs in the source materials. AI agents must never scatter unreviewed constants through code.

~~~yaml
ruleset_id: winterway-c1-draft
publishable: false
required_weather: [temperature_2m, dew_point_2m, precipitation]
optional_weather: [snowfall]
evaluation: strongest_eligible_tier
missing_required: UNKNOWN
terrain_window_offsets_min: [0, -15, -30, -45]
thresholds: {}
rules: []
~~~

This intentionally fails the production readiness check. A release rule file must define complete eligible conditions, units, IDs, explanations, tested numeric thresholds and a default. Validate it once at startup. Changing a threshold changes the ruleset identity, invalidates dependent summaries and requires rerunning the fixed test suite.

**Rule review evidence.** For every HIGH rule, include one example that fires, a near-identical example just outside the boundary, a missing-input example, and which outcome changes if shade is removed. Keep a dated explanation of why that prototype cutoff was chosen and which actual observation could falsify it. Select scenarios only after this review. If varying an input by a small amount or crossing an hourly interval changes the leading verdict, show both time intervals in the comparison. Never present a 15-minute search resolution as 15-minute weather precision. Never treat a reanalysis replay as independent verification of the rules.

---

## 8. C2 travel timing, decisions and comparisons

### 8.1 One pure evaluator for a single leg

Use ordered segments for the requested direction. For each segment use its actual length in metres. Evaluate C1 at its **midpoint in time**. Evaluate official restrictions against the **whole traversal interval**, including restrictions that begin after the midpoint. The timing convention is a transparent estimate. No live congestion, grade penalty, plough speed, tyre or traction adjustment enters the duration.

~~~text
elapsed_seconds(metres) = metres × 3600 / 28000
entry_i     = leg_start + elapsed_seconds(all previous metres)
passage_i   = leg_start + elapsed_seconds(previous metres + length_i / 2)
exit_i      = leg_start + elapsed_seconds(previous metres + length_i)
arrival     = leg_start + elapsed_seconds(total leg metres)
departure   = chosen departure + initial departure delay
return_start = outbound arrival + stay minutes
return_leg  = evaluate_leg(reverse(selected_segments), return_start, context)
~~~

Compute with cumulative unrounded distance. Derive each boundary once using a consistent precision, such as integer millimetres and microseconds with a documented rounding rule. Never accumulate rounded displayed minutes. The same total length in reverse must yield the same duration. Store entry, passage and exit with unambiguous names. If an existing client expects estimated_arrival_ist for a segment, make it an alias of midpoint passage and label it “estimated passage”. Destination arrival means leg exit.

Model the stay as elapsed time shifting the return, with no claim about conditions at an attraction during the visit. Use half-open traversal and evidence intervals for restrictions. A closure starting exactly at a segment exit does not overlap that completed segment. Check the following segment separately. Keep closure-retention semantics from §9.

### 8.2 Resolve verdicts once

Carry separate fields for coverage completeness, supported HIGH triggers, official restrictions, applicable conditions, access certainty and simulation provenance. Generate a single leading status in this order while retaining every material warning, gap and condition.

| Precedence | Exact API value | Condition |
|---|---|---|
| 1 | NOT_ADVISABLE_OFFICIAL | Verified applicable block or replay-only simulated equivalent clearly marked as simulated. |
| 2 | HIGH_EXPOSURE | At least one assessed segment is HIGH, including when another is UNKNOWN. |
| 3 | INSUFFICIENT_DATA | Required coverage or features incomplete, or an applicable restriction cannot be resolved for the requested vehicle. |
| 4 | MODEL_CHECKS_PASS_ACCESS_VERIFIED | Model checks pass and timely official OPEN evidence covers every required segment and traversal time. |
| 5 | MODEL_CHECKS_PASS_ACCESS_UNVERIFIED | Model checks pass, but complete official OPEN evidence is absent. Show any nonblocking restriction separately. |

A model pass requires complete required inputs, no HIGH and no blocking or unresolved applicable restriction. Lack of any official feed by itself is a supported **unverified** state. An actual restriction with unresolved vehicle applicability requires caution and prevents a favourable recommendation. A confirmed restriction that permits the selected class remains visible as RESTRICTED, never as unqualified OPEN. No form of model pass authorizes travel.

Use the same logic for single legs and the complete trip. HIGH plus UNKNOWN gives a HIGH headline, an incomplete flag, missing-distance totals and no recommendation. An official block plus HIGH retains both. For the most relevant segment, order by applicable official block, known HIGH, required missing data, ELEVATED and MODERATE. Break ties by earliest passage, then stable segment ID. Select the first newly HIGH return span for the comparison story when one exists, without displacing a more serious trip warning.

### 8.3 Three distinct timing questions

| Control | What moves | What stays fixed |
|---|---|---|
| “Leave home later” and JRM | Initial departure, every passage, destination arrival and return | Route, pace and stay duration |
| “Shorten my visit” | End of stay and the return leg | Outbound trip, date, pace, destination and minimum stay |
| “What if I leave the destination 15 minutes late?” | Return start and return passage times only | Original outward trip and arrival at destination |

Never label initial-departure tolerance as tolerance for overstaying. Show one active delay offset in the UI. Normalise it once when creating the calculation request. Do not add it again to an absolute candidate time. Use the same forecast and evidence context for all comparisons.

### 8.4 R09 initial delays and Journey Resilience Margin

Compare original departures shifted by 0, 30 and 60 minutes. For each of the three cases run the model on additional offsets 0, 15, …, 120 minutes relative to that case. Return the longest contiguous passing prefix starting at the case baseline. As soon as a step fails or is unknown, terminate that sweep. A later pass cannot bridge an earlier failed step. No binary search or assumption that weather gets steadily worse.

| First limiting result | margin_min | state |
|---|---|---|
| Known failure at baseline | null | INFEASIBLE_AT_BASELINE |
| Incomplete baseline or earlier unknown before a decisive failure | null | INSUFFICIENT_DATA |
| Pass at 0 and first known fail at +15 | 0 | ZERO_SLACK |
| Pass at 0, +15, +30 and fail at +45 | 30 | LIMITED |
| All through +120 pass | 120 | CAPPED |

If HIGH or a verified block and missing data coexist, the known failure is decisive. Preserve the missing-data flag. Otherwise never count unknown as passing. Include the tested offsets, first limiting cause and optionally the lower bound already observed, clearly separate from the definitive margin. This is a discrete test on the assumed pace. It cannot predict a measured driving buffer.

For a fully covered synthetic delay case, a pass at 0, failure at +15 and pass at +30 means a JRM of zero at the original time. Report the +30 case independently.

The three windows overlap. The union of possible initial offsets is 0, 15, …, 180 minutes. Evaluate at most **13 distinct complete plans** for this set. Three independent nine-point sweeps would evaluate 27 plans. Read each prefix independently. A failed baseline in one window must not suppress evaluation of another case. If an entire offset is outside the source range, emit the incomplete case without looking up other hours.

### 8.5 R16 smallest tested change to a stay

**User promise.** Keep the intended departure, route and at least the minimum acceptable visit. Find the longest stay on the tested 15-minute grid that meets the whole-trip model check. The user controls the trade-off. This refines the previous return clock.

1. Apply the intended initial departure delay once and evaluate the outbound leg. A blocked, HIGH or incomplete outbound cannot be repaired by shortening a visit. Show its cause and no suggested stay.
2. Require a complete baseline for a suggested improvement. A known official block must remain prominent. Do not try to work around an official prohibition. If a condition is unresolved, report that limit. If the original plan passes, return KEEP_PLAN with its remaining warnings. Enable manual comparisons even when an ELEVATED warning remains.
3. For a complete, unblocked, failed return assessment driven by HIGH exposure, ask for or use the explicitly accepted minimum stay. Enumerate planned stay minus 15, 30, 45, … minutes, stopping before the minimum. At most 16 reductions are possible. If the minimum lies between steps, stop at the last allowed grid point. Explain the tested range. Never silently shorten past a user's minimum.
4. Reuse the original outbound. Evaluate each new return and aggregate the full journey under the pinned version. Never suppress an official restriction. For the first candidate with complete required model inputs, a passing model check and no unresolved or blocking restriction, return the tested stay, return departure, estimated home arrival, warning distances by tier and statement of access.
5. If a closer candidate is unknown before a pass can be established, stop with INSUFFICIENT_DATA and identify the gap. No “smallest change” claim is justified. If every tested option fails, return NO_PASSING_TIME_FOUND and the binding minimum or failure. Distinguish no grid point within the constraint.
6. For a qualifying improvement also recalculate what happens if the visitor actually leaves the destination 15 minutes later. Keep the rest of the original trip unchanged. If the extra delay reintroduces HIGH, show that limitation alongside the proposal. Offer the immediately shorter grid point if it meets the minimum and both its planned and overrun trips pass. Label it “Also passed the 15-minute overrun test”. Never call it the safest or claim it works for every delay.
7. Display any remaining ELEVATED/MODERATE distances and whether the change increases another warning tier. Use “removes the modelled HIGH trigger” only where true. A pass may still include warnings and unknown road access. Users can preview and restore. Never auto-apply or recommend making up time on the road.

**Important logical property.** With 15-minute search steps the nearest passing change, when the original fails for modelled exposure, will usually fail a +15-minute overrun because that revisits the preceding failed candidate. Reuse that already known result. The genuinely informative second option is one step earlier when feasible. If the visit is already at the minimum, explain the limitation. These are bounded comparisons. No global optimum, route change or latest time across the rest of the day is implied.

Return adjustment states are KEEP_PLAN, CHANGE_FOUND, OUTBOUND_UNRESOLVED, OFFICIAL_BLOCK, MINIMUM_REQUIRED, NO_GRID_POINT, NO_PASSING_TIME_FOUND or INSUFFICIENT_DATA. These are separate from the five actual trip statuses. Resolve adjustment states in this exact order. A verified baseline veto yields OFFICIAL_BLOCK. A failed or incomplete outbound yields OUTBOUND_UNRESOLVED. Other incomplete baseline inputs yield INSUFFICIENT_DATA. A baseline pass yields KEEP_PLAN. A remaining return-only HIGH may lead to MINIMUM_REQUIRED, NO_GRID_POINT or the bounded search outcome. An earlier candidate with an applicable official block is ineligible. If the immediately preceding failed candidate was blocked, the overrun must explain that block and cannot be described as a weather warning. Preserve all secondary reasons. Do not use a failing original plan as an active recommendation.

### 8.6 Pure evaluation and bounded reuse

~~~text
evaluate_leg(context, directed_span, start_utc, vehicle)
    build the exact entry, midpoint and exit sequence
    for each traversal
        exposure = C1(context, segment, midpoint)
        evidence = C3(context, segment, direction, entry, exit, vehicle)
        retain both independently
    aggregate and return a compact leg with trace inputs

evaluate_trip_once(context, inputs)
    out = get_or_compute_leg(outbound, effective_departure)
    back = get_or_compute_leg(return, out.arrival + stay)
    return aggregate(out, back, inputs, context)

assess(context, inputs)
    selected = evaluate_trip_once(context, inputs)
    delays = evaluate_unique_offsets_and_read_prefixes(context, inputs)
    adjustment = compare_stays(context, selected, minimum_stay)
    return selected, delays, adjustment, comparison, trace
~~~

Only the top-level assessment requests delay sweeps and a stay comparison. A candidate cannot recursively trigger another adjustment, matrix or JRM. A new context invalidates the entire comparison. The frontend may filter returned rows or change which segment is selected.

### 8.7 Matrix without repeated computation

For a supported future date, origin, destination and vehicle, the 24 cells are six fixed departures times four stays. All use zero initial delay. For a fixed direction and pace, the return starts at departure + fixed one-way duration + stay. Across this exact grid, departure hour plus stay ranges from 9 through 17. Thus there are **six outward and nine return starts**, or at most 15 distinct legs for 24 itineraries, compared with 48 leg traversals if computed independently. This count describes the algorithm. Measure actual latency and cost separately. If pace, route, context or conditions of evaluation differ, compute actual distinct keys again.

- Use a request-local cache keyed by context including evidence and simulation, ordered endpoint IDs, direction, exact leg start, pace and vehicle class. Only share a leg if it depends exclusively on these inputs. Keep stay preference and itinerary IDs out of a reusable leg summary. Aggregate the individual trip separately.
- Return compact results only. Include cell inputs, verdict, completeness, warnings, access, tier distances per leg, critical return span/time, context and a deterministic result reference. Unsupported or past LIVE departures are disabled with a reason. Do not let unknown cells look favourable.
- A cell click sends that exact trip to the main assessment with the same context. Reproduce its summary, then compute selected JRM, alternative and trace. Do not perform 24 resilience sweeps or forecast fetches. The matrix is optional and supplementary.
- Show at most one advanced panel at a time. An optional highlight of the current cell is valid only if the user's effective departure and stay match that cell and context.

---

## 9. C3 official evidence and Decision Trace

### 9.1 Independent fields

| Field | Values |
|---|---|
| exposure_tier | LOW, MODERATE, ELEVATED, HIGH, UNKNOWN |
| accessibility | OPEN, RESTRICTED, CLOSED, UNKNOWN |
| evidence_quality | FRESH, STALE, CONTESTED, INSUFFICIENT |
| source_basis | OFFICIAL, COMMUNITY, MODEL, MIXED |
| provenance | REAL, HISTORICAL, SIMULATED |
| weather_freshness | FRESH, STALE, INSUFFICIENT, HISTORICAL |

In the absence of an official record set access UNKNOWN, evidence quality INSUFFICIENT, weather/model basis MODEL, keep any valid C1 tier. That absence alone does not make the weather stale. COMMUNITY exists for isolated conflict demonstrations. There is no public reporting feature. Official-looking simulation records are always visually and structurally labelled SIMULATED. A replay may show the logic of a closure, never report a current closure.

Each real record needs an authority, link or identifier, published and ingested timestamps, effective bounds, direction, aligned segment IDs, restriction text, vehicle applicability, quality, verification and any superseding official record. Record the interpretation of times and dates. Mark unsupported spatial matching as uncertain. Retain a stale closure at and after 12 hours pending authoritative clearance. Never turn an old OPEN notice into perpetual access. Require current route/time coverage before presenting verified opening. Show conflict, supporting and contradicting records and stale flag together if needed.

Summarize actual access with a known applicable closure first, then applicable restrictions, then uncovered/unverified passages, then fully evidenced OPEN. Retain separate fields for unresolved coverage or class when a restriction is shown. A restriction permitting a vehicle does not remove its conditions. A driver with four-wheel drive receives no special environmental score. Distinguish timing of the current evidence from validity at the future passage. The app can operate with unverified road access throughout the corridor.

### 9.2 Explain the difference

For the same segment on two legs, show the passage times, source interval labels, actual feature values/units, changed rule IDs, shade state and evidence changes. Explain only what the rule trace supports. If several inputs changed, show them together. Never attribute a change to shade merely because the road is in shadow. If the same feature fires on both legs, preserve that fact. Include missing factors and omitted rules and why. User text comes from deterministic templates. A missing trace produces “Decision details unavailable” and an error log.

Trace identity derives from the canonical input, route/terrain version, normalized data hash, ruleset, engine, evidence, mode, freshness reference and relevant scenario. Use a stable canonical encoding, fixed units, ordered arrays, explicit nulls and UTC timestamps. Store separate IDs for source snapshot, API invocation, plan and trace. Identical replay inputs must produce identical results and trace IDs. Different leg, passage or model versions must not collide. Raw data for replay and tested manifests must be retained. Do not expose secrets through trace data.

---

## 10. AWS deployment and failure recovery

| Component | Single responsibility | Evidence to collect |
|---|---|---|
| S3 | Private immutable route/terrain, single-model forecast bundles and separate replay assets | Object references, checksums, versioned manifest |
| EventBridge Scheduler with SAM ScheduleV2 | Trigger ingestion on the approved cadence [10] | Configured schedule and actual target invocation |
| ForecastIngestionFn | Fetch, normalize, validate, write and publish | Structured run log with model, points, variables, coverage and snapshot |
| DynamoDB WinterWayMeta | Track last attempt and last valid published context independently | Real consistent read and status API response |
| API Gateway HTTP API + CoreApiFn | Resolve context, evaluate pure domain code, serve four public operations | Actual calls from the deployed browser and correlated response log |
| Amplify | Serve React and MapLibre with attribution | Signed-out URL and working network requests |
| AWS SAM + CloudWatch | Repeatable backend deployment and proof of actual execution | Stack outputs and legible logs with no secrets |

No mandatory database of journeys. Store the small verified evidence set, if any, as an immutable versioned manifest referenced by the active context. A pre-existing WinterWayAdvisories adapter can be retained for supported records. Skip a new empty table. Never use a simulated record to populate LIVE.

### 10.1 Safe publication in two steps

1. Create a deterministic scheduled-slot ID and a separate invocation ID. Record attempt status with its original schedule time. Validate source shape and any holes before publishing. Write the payload and manifest in an immutable S3 path with checksum. A failed write or invalid manifest cannot become active.
2. Conditionally update the active metadata in DynamoDB only for a newer eligible slot and non-regressing source issue/version if available. Use a condition on the current pointer or order key [11]. Duplicate retries for a published slot are no-ops. If the update loses a race, leave the newer valid pointer intact. Never delete the last good bundle before the new manifest becomes readable. Never rely on a cross-service transaction.

Track attempt state separately from successful context. A failed newer run displays a degraded status even if the previous snapshot is still valid. Show its original timestamp. If that snapshot is stale or source age exceeds the policy, suppress current recommendations. A later successful retrieval of identical source content may update fetch metadata but must not masquerade as a newer model issue. If issue time is unavailable, say so. Out-of-order failures cannot overwrite more recent success. Log and bound retries. A retry of an unsuccessful slot can succeed if it remains eligible.

### 10.2 Status and proof

Return only safe operational metadata through the context endpoint. Keep last_attempt_utc, last_attempt_status, last_successful_ingestion_utc, source_issue_utc if available, model_id, coverage_start_utc, coverage_end_utc, snapshot_id, status, updated_at and a safe correlation ID. Show current weather freshness separately from partial coverage, ingestion health and absent official access. Status text can say “Last refresh failed · showing the earlier forecast” when still usable. Never display a hardcoded AWS health badge.

For the video, match a real scheduled invocation to its CloudWatch record, published snapshot and frontend time/model. A SAM stack or schedule alone does not prove successful data ingestion. Include the live hosted assessment request and the same safe snapshot ID. If the scheduler is sending a different run, recapture the whole sequence from one execution.

### 10.3 Engineering guardrails

Grant scoped resource permissions, keep credentials in approved server-side configuration, use private S3 access, restrict deployment parameters, validate input ranges and use bounded request sizes and throttles. Whitelist origin, route and mode values. Do not accept arbitrary source URLs, S3 keys, official evidence, thresholds, file paths or compute counts from clients. Treat CORS as a browser control. Expose no admin writes. No location history or account collection is required.

Reuse immutable public assets or SDK clients across warm invocations where appropriate [12]. Use request-local memoization for trip inputs and simulation. Avoid shared mutable user state. Measure cold and warm latency, payload size, provider calls, error rates and any cost claims using actual runs. If latency is poor, profile serialization and repeated calculations before provisioning more services. Disable test schedules and remove unused resources after evaluation in accordance with the owner's deployment plan.


## 11. Shared implementation contract

### 11.1 Four HTTP operations

Version the wire schema as ww.v1 independently from the document version. Generate TypeScript types from a single JSON Schema or OpenAPI source committed in the repository. Python validates the same contract. These paths are the default for construction. If a compatible implementation already exists, use an explicit migration map and the same domain service.

| Method and path | Request | Response |
|---|---|---|
| GET /v1/context?mode=LIVE or HISTORICAL_REPLAY | Optional allowlisted replay preset ID in historical mode | Server-issued context ID and version manifest, route GeoJSON or versioned reference served by this operation, endpoints, usable dates, point availability, safe live health, replay details, default trip and capabilities |
| POST /v1/assess | Context, selected trip, optional minimum stay and selected initial delay | Full selected plan, paired segments, distances, per-leg summaries, verdict, delay/JRM results, R16 preview, independent evidence and inline trace data |
| POST /v1/outlook | Context and local calendar date, optional focused segment ID and exact source timestamp | Compact hourly cells, distances and flagged spans. Include one expanded trace on focus. |
| POST /v1/matrix | Context, local date, origin, destination, vehicle | Only if A01 enabled. Compact 24-cell response with exact input echoes, data context, warnings and summary IDs. |

Bootstrap combines earlier route, coverage, replay and status reads. The selected assessment carries trace data directly. Avoid a trace database. Context can be a server-created deterministic ID derived from the active version manifest, mode, approved preset and a pinned evaluation reference. The API resolves it against server-controlled records. Do not accept client-supplied content as official. LIVE values are rechecked against the server clock. A historical record is tied only to its versioned historical evidence. No per-user server session is required. Resolve the context from an allowlisted mode and the current published manifest. For a stateless client, have every POST echo the mode, context ID and, if used, the allowed replay preset. The server recomputes the ID from its own manifest and checks it before reading data. A historical preset is part of the context digest.

When a newer context is available, respond with CONTEXT_CHANGED. The UI replaces selections and dependent results together on refresh. A slow older response cannot overwrite a later choice. Guard with both request sequence and context ID. Do not confuse a lost connection with the absence of evidence. If weather dependencies fail, the server should still expose truthful status and permit a valid replay.

### 11.2 Essential data shapes

~~~text
Context
  context_id, schema_version, engine_version, mode, reference_time_utc
  route_version, terrain_version, mapping_version, ruleset_version, evidence_version
  snapshot_id, provider, model_id, data_time_bounds, local_dates, gap_flags
  waypoint_ids, route_length_m, segments, weather_point_metadata
  live_pipeline_health, historical_manifest_summary?, simulation_preset_id?, capabilities

Segment
  segment_id, geometry_coordinates_lon_lat, start_chainage_m, end_chainage_m
  length_m, waypoint_boundaries, terrain_ref, weather_point_id

Traversal
  segment_id, leg, direction, entry_utc, passage_utc, exit_utc
  estimated_arrival_ist, exposure_tier, contributing_factors, data_timestamp, freshness
  accessibility, evidence_quality, source_basis, provenance, restrictions, trace_id

Plan
  plan_id, normalized_inputs, context_id, assumptions, outbound, stay, return
  status, model_pass, complete, missing, warnings, access_summary, blocking_records
  distance_by_tier_m, contiguous_ranges, critical_segment, changed_pairs
  journey_times, delay_cases, jrm, adjustment, traces, source_limitations

Adjustment
  state, original_plan_id, minimum_stay_min, step_min, tested_count, exclusions
  candidate?, overrun_result?, earlier_option?, changed_segment_ids, tier_delta_m
  stay_reduction_min?, return_departure_utc?, home_arrival_utc?, limitations

Trace
  trace_id, context_reference, leg_and_segment, passage_and_interval
  source_point, raw_values_units_times, normalized_values, solar_and_terrain
  triggered_rule_ids, tested_thresholds, omitted_rules, missing, evidence, effect
~~~

Use exposure_tier as the canonical wire key for the traversal tier. Distances on the wire use metres, UI converts to kilometres. Store ISO 8601 absolute times with offsets. Raw Unix times in source archives are in seconds. Null requires an absence reason. Empty strings, sentinels or zero do not encode missing measurements. Any earlier kilometre fields are derived by one boundary adapter, never a second length calculation. Use plan_id for a single physical itinerary under a context and a separate comparison identity for the minimum-stay constraint. This lets a matrix cell and a full assessment share the same core plan ID. Compare the same plan fields on both paths, excluding presentation detail and request-specific diagnostics.

Illustrative request shape, using the private test adapter only. The private adapter uses TEST_FIXTURE to isolate its inputs. This mode, its IDs and its results must be rejected on the public endpoints. The sample is deliberately synthetic.

~~~json
{
  "schema_version": "ww.v1",
  "context_id": "fixture-round-trip-01",
  "mode": "TEST_FIXTURE",
  "origin_waypoint_id": "START",
  "destination_waypoint_id": "END",
  "travel_date_local": "2026-01-01",
  "departure_time_local": "09:30",
  "timezone": "Asia/Kolkata",
  "stay_minutes": 120,
  "minimum_stay_minutes": 90,
  "vehicle_class": "UNSPECIFIED",
  "selected_delay_min": 0
}
~~~

For the response, return +0/+30/+60 anchored to the original departure. selected_delay_min selects which of those cases is expanded. Its JRM and proposed stay changes are relative to that selected case. A matrix click resets the selected delay to zero. Do not let a selected +30 become +60 through double application. A matrix candidate and direct solve use identical normalized inputs. Include the actual effective departure in the echo.

### 11.3 Failure and UI state contract

| Condition | Server and client action |
|---|---|
| Invalid endpoint, date, minute range, mode or unsupported vehicle value | Return validation error with the field and allowed values. Keep valid form entries. |
| Unknown or changed context | 409 CONTEXT_CHANGED. Rebootstrap, discard stale compare/preview and request fresh results. |
| Invalid geometry, missing release rules or corrupt bundle | 503 with a safe reason code and correlation ID. Never invent measurements. |
| Overrun of valid forecast coverage during a supported trip | Return a structured partial assessment with UNKNOWN segments and incomplete result. Preserve known blocks and HIGH. |
| Missing optional weather variable | Disable dependent rule, trace why and show the data limitation. |
| No applicable official evidence | Show Road access unverified independently of weather. |
| Simulation input in LIVE | Reject before resolution. No evidence write. |
| Stale forecast, last run failed or health missing | Display real state and last success. Hide decision actions that require fresh data. |
| Tile failure | Keep chainage strips, distance table and model assessment. Map says unavailable. Do not draw a guessed route. |
| Trace retrieval or rendering failure | Flag unavailable explanation, log and keep supported status. Flag failed acceptance check. |
| Rate limit or temporary upstream issue | Clear retry guidance. Never silently retry indefinitely or inject mocked data. |
| Replay, matrix or tab unavailable | Live mode remains independent. A broken mandatory replay blocks readiness. Hide optional capabilities that were cut. |

### 11.4 Suggested module ownership

~~~text
contracts/       wire schema, generated types and example fixtures
config/          route point registry, models, thresholds, unit and freshness policy
scripts/         road validation, DEM build, five-point probe, replay import
backend/domain/  time math, C1, C2, C3, comparisons, summaries, trace
backend/io/      snapshot loader, publication, provider and evidence adapters
backend/api/     context, assess, outlook, matrix handlers in CoreApiFn
backend/jobs/    ForecastIngestionFn
frontend/        React, API client, context state, map, strips, comparison, trace
infra/           SAM templates, parameters, observability and deployment instructions
tests/           fixtures, contract, property, integration and browser tests
docs/            manifests, decisions, real test logs, demo evidence and attribution
~~~

Set up local contract fixtures and the first real one-leg route together. Never ship a production switch that substitutes fixtures for a failing live request. Keep the deployable API small. GIS scripts and raster dependencies stay outside Lambda.

---

## 12. Decisions on all previous improvement ideas

| Original ID | Revision 3.0 disposition |
|---|---|
| E01 · Intelligent trip optimiser | R16 implements a bounded reduction in the planned stay with one overrun test. General ranking across destinations, weights and arbitrary constraints is deferred. |
| E02 · Destination comparison | P2 within the current corridor only, after P0 and stable matrix and a specific owner assignment. Run the same trip at two named endpoints, hold input assumptions fixed, compare actual distances, time and coverage. Never auto-rank unknown or blocked options. |
| E03 · Robustness display | Incorporated into R09 and R16. Label the two types of delay separately. |
| E04 · Evaluation and ablation | Core acceptance uses direct-solve equality and controlled fixtures. If time permits, compare a documented weather-only test against weather plus terrain on identical trips, and outbound vs full trip with separate denominators. Report changed classifications and explanations. More flagged distance alone says nothing about accuracy. |
| E05 · Operational proof | Real health and traceable scheduled publication are P0. Additional cost and load dashboards are expendable. Report measured metrics only. |
| E06 · Traveller and analyst views | One traveller screen with an expandable explanation and one optional analytics panel. No duplicate dashboards. Conduct a small, honest usability test where possible. |
| E07 · Authority integration | Evidence contract and official precedence are P0. Real feed adapter only when a verifiable permitted source exists. A properly dated historical record remains historical. |
| E08 · Fleet telemetry | Future only. GPS and active-plough state might later support service-pass history. Even a confirmed pass cannot prove current pavement conditions. No simulator, MQTT or IoT infrastructure for this event. |
| E09 · Shareable result | P2 printable dated assessment with limitations and source/version. No public trip database, login or stale link presented as current guidance. |

Future opportunities include validated post-clearance modelling and additional routes only after independent evaluation and appropriate data agreements. They do not belong on the event checklist.

## 13. Traveller experience and wording

**First screen.** Show the trip summary, active mode, timestamps, source status and road access. Put the leading outcome at the top of the results. Keep the map and same-stretch comparison together. A detailed numerical card or system panel must never obscure the main decision.

**Same-road comparison.** Render aligned distance bars segmented proportionally by length. The top shows the outbound pass and the lower the return. Anchor both to the same physical axis, show direction and display entry/exit towns accordingly. Show the range and length affected, time of passage on each leg and the actual factor or rule that changed. Make the selected state visible on both bars and the map. When there is no difference, say so. An unknown pair cannot be described as an improvement.

**Action.** Show the original plan, the smallest tested change and its overrun consequence. Where it exists, show one additional option that also passed the +15-minute destination-delay check. Display stay sacrificed, planned return departure, home arrival, updated warning distances and access status. Let the traveller restore their original. If a hard restriction applies, prioritise its authority/time/scope and suppress the adjustment action.

**Secondary detail.** Expand “Why this stretch?” to see measured distance, modelled conditions, weather point ID, grid limitations, shade, time interval, input units, rules, evidence, omissions and trace ID. Explain JRM in natural language before exposing its name. The optional analytics panel shares the same context and legend.

| Situation | Main text | Supporting information |
|---|---|---|
| LOW everywhere and no access source | Lower modelled exposure · Road access unverified | Available inputs have no configured warning. Verify official notices before travel. |
| Model pass with a warning | Moderate exposure or Elevated exposure on return | Identify actual tier, kilometre range and passage. Keep any access conditions. |
| HIGH | High modelled exposure | State affected leg, times, causes, distance and gaps. |
| Data missing | Assessment incomplete | Identify missing input or bounds. Preserve known warnings. |
| Verified official block | Official restriction applies | Show source link, affected vehicles, time and route. |
| OPEN evidence valid | Official access evidence available | Show authority, validity and remaining environmental warnings. |
| Historical | Historical reanalysis · display date range | Retrospective model data, separate from live forecast and road reports. |
| Simulated evidence | Simulated restriction or simulated report | Demo only. No current official announcement implied. |
| No qualifying adjustment | No tested stay met the model checks | Explain the tested range and constraint. |
| Late departure from destination reverses result | The HIGH warning returns with a 15-minute delay | Identify the affected stretch and timing assumption. |

Always distinguish weather exposure from accessibility. Keep labels in the local trip language and machine enums in the API and trace. Avoid “SAFE”, “drive before”, “open until”, “road clear”, “ice detected”, “guaranteed” or a percentage safety score. Use complete times, dates and IST. The user must be able to see nonblocking restrictions and uncertainty without expanding a drawer.

On mobile, stack decision, paired strips, comparison and map. Allow map inspection from a keyboard-accessible range list. Use labels, patterns or icons alongside colour, readable contrast, large tap targets and no hover-only functions. Keep historical labels during scrolling. Prevent stale loading overlays from looking like updated data. The app is for pre-departure use. Include a visible reminder to check official restrictions and actual conditions.

---

## 14. Worked test case for every implementation

**Artificial fixture only.** Two imaginary 1,400 m segments, A then B. These are not the NH-5 geometry or a weather observation. Stub C1 to emit HIGH on B only for passages after 11:30 and up to and including 12:30 IST, LOW otherwise. Unlimited valid fixture coverage. No official evidence. This checks timing, status, access and UI integration independently of weather science. Use the request in §11.2.

Each segment takes exactly three minutes at the prototype's 28 km/h. Depart at 09:30, pass the midpoints of A and B at 09:31:30 and 09:34:30, and arrive at 09:36. Stay for 120 minutes, then reverse order. The same B that was LOW outbound becomes HIGH at 11:37:30. The homeward trip passes A at 11:40:30. Road access is unverified throughout.

| Stay | Leave destination | Return B midpoint | Home | HIGH distance on return | Initial-departure JRM | Leave destination 15 min late |
|---|---|---|---|---|---|---|
| 120 min | 11:36 | 11:37:30 | 11:42 | 1.4 km | Infeasible at baseline | HIGH |
| 105 min | 11:21 | 11:22:30 | 11:27 | 0 km | 0 min | HIGH |
| 90 min | 11:06 | 11:07:30 | 11:12 | 0 km | 15 min | Pass, access unverified |

**Expected user decision.** The first passing reduction costs 15 minutes of the visit. Leaving the destination 15 minutes late brings back the warning. The 90-minute option gives up another 15 minutes and still passes that specific overrun test. Both passing options retain unverified road access. The two forms of delay happen to agree on this fixture because the outbound remains LOW. They must remain distinct calculations.

**Disambiguation test.** Keep this geometry, select a 90-minute stay and replace the synthetic hazard with HIGH on outbound A from 09:45 to 10:00 IST only. At 09:30 the outbound midpoint is 09:31:30 and the trip passes. A +15 initial departure reaches A at 09:46:30 and fails. A +15 destination overrun still reaches outbound A at 09:31:30 and passes. The initial-departure JRM is zero even though the destination overrun passes.

Expected partial response for the baseline test adapter, with the candidate overrun kept separate from the selected verdict.

~~~json
{
  "status": "HIGH_EXPOSURE",
  "model_pass": false,
  "complete": true,
  "access_summary": "UNKNOWN",
  "jrm": {"margin_min": null, "state": "INFEASIBLE_AT_BASELINE"},
  "adjustment": {
    "state": "CHANGE_FOUND",
    "minimum_stay_min": 90,
    "step_min": 15,
    "stay_reduction_min": 15,
    "candidate": {"stay_minutes": 105, "status": "MODEL_CHECKS_PASS_ACCESS_UNVERIFIED"},
    "overrun_result": {"extra_stay_min": 15, "status": "HIGH_EXPOSURE"},
    "earlier_option": {"stay_minutes": 90, "overrun_model_pass": true}
  }
}
~~~

**Negative cases.** With minimum 110 minutes there is no valid 15-minute grid reduction. With minimum 105 minutes only one reduction qualifies and no earlier alternative fits. Set the 105-minute return B to UNKNOWN and stop the nearest-change claim. Add an applicable closure in the controlled test and suppress model-based recommendations. Introduce a HIGH on the original outbound and no stay reduction can repair it. For a non-monotonic test, let a later return become LOW again and ensure JRM never crosses the earlier failure.

---

## 15. Acceptance and proof plan

Check in automated fixtures, expected outputs and real integration logs. Unit tests verify algorithm behaviour. A replay shows reproducibility. Independent road-level validation would require separate observations with matched time, scope and measurement definition. Do not claim real-world accuracy from the former two.

| Test | Required result |
|---|---|
| T01 · R01 | Waypoint order, connected route, snap tolerances, stable geometry, endpoints and subroutes in both directions. Per-leg distance conservation to documented numeric tolerance. |
| T02 · R02 | Reference solar sanity check, blocked daylight, night, wrap at north, partial raster, no-data and daylight-only persistence. Terrain source and quality visible. |
| T03 · R03 | Verifiable provider and units at five points, one model per snapshot, optional snowfall unavailable, missing required field, hour gap, off-by-one and prior-hour boundary tests. |
| T04 · R04 | IST midnight and half-hour example in §6, valid date selection, partial first/last day, past departure disabled and return coverage overflow. |
| T05 · R05 | Full selected date's actual timestamps × validated segments, trace linkage, unknown gap policy, per-hour length sums and direct C1 equality. |
| T06 · R06 | Each rule tested below, at and above its cutoff. Stable IDs and explicit default, no double counting precipitation/snowfall, no automatic pass for invalid configuration. |
| T07 · R07 | Paired bars share geographic axis, reverse direction works, tier metres sum to actual length, ranges merge only when adjacent and same tier. Unknown pairs excluded from improvement. |
| T08 · R08 | Exact midpoint timing, arrival, stay and return math, preserved chainage, whole-leg restriction overlaps, identical inputs give identical outcomes. |
| T09 · R09 | +0/+30/+60 recomputation, null vs zero vs capped JRM, unknown, non-monotonic results and reusing 13 unique offsets. A delayed departure may change outbound while an overrun leaves it untouched. |
| T10 · R10 | Missing feed, stale closure at 12 h, supersession, vehicle conditions, conflict, scoped OPEN, HIGH + UNKNOWN and hard block + HIGH. |
| T11 · R11 | Reproducible trace, source point and intervals, unit conversions, solar input, rule IDs, omitted inputs and real limitation. Prefix and mode changes reflected. |
| T12 · R12 | Deployed Amplify URL → actual API Gateway → Lambda → existing S3 and metadata. No required source call during assessment. No exposed keys. |
| T13 · R13 | Cold LIVE flow, supported selection, map, return, delays, error paths, missing tiles, stale requests and desktop/mobile assessments. |
| T14 · A01 if shipped | Compare all 24 cells to direct solves, both route directions, disabled/out-of-range dates, snapshot equality. At most 15 distinct legs under fixed assumptions. |
| T15 · R07/R16 | Same segment's time, rule and evidence differences align across trace/map/timeline. Cover no difference, unknown pair, warming return and worsening return. |
| T16 · R16 | Exact §14 example, minimum constraints, already passing, official veto, failed outbound, nearest unknown, no pass and overrun. Using then restoring the plan is reversible. |
| T17 · R14 | Historical manifest and checksum validated, repeatable first trip, simulated records isolated, reset to actual LIVE, no leak across tabs. Missing replay gives explicit error. |
| T18 · R15 | Actual correlated ingestion run, last attempt vs last success, duplicate slot, older late write, interrupted S3 publication, stale and failed statuses. No replay data in live health. |
| T19 · R13 | Every shipped enhancement has regression tests and source labels. Disabled features cannot appear as computed. Validate readiness from a clean checkout. |
| T20 · A06 if shipped | Matrix and Outlook use one panel, correct hour/segment and snapshot, independent unknown legend and keyboard selection. |
| T21 · R13 | Schema and generated client agree. Reject forged simulation, invalid stay/vehicle/context, duplicate offsets, stale results and unbounded requests. Send two responses in reverse order and keep the latest selection. |

### 15.1 Engineering evidence

**Design checks performed while preparing this PRD.** A stand-alone arithmetic check compared the cached legs with direct traversal across three invented route lengths, two traversal directions and 24 cells each. All 144 synthetic comparisons matched. It also verified the two-segment example’s passage times, JRM values and overrun outcomes. This checked the design on synthetic data. Repeat T08, T09, T14 and T16 against the actual implementation. No AWS benchmark, provider-response test or field validation is implied.

- **Before optimisation**, save reference outputs from simple leg-by-leg calculations. Compare full structured results, not only the headline, to the reused-leg implementation. Instrument counts. A matrix that disagrees with direct evaluation must be disabled or fixed.
- Record actual cold and warm duration, payload bytes and provider calls for context, selected trip, Outlook and optional matrix. Profile the slowest operation. Targets are no weather calls per assessment or matrix, one batch on an ordinary successful ingestion, and one evaluator across modes. Publish no latency or cost estimate as a measured result.
- Evaluate model sensitivity with a small set of announced perturbations to input placement, assumed pace in a test harness or documented thresholds. The production pace stays fixed. Show whether the chosen result changes near an hourly boundary. An unstable result deserves a clear caveat.
- Check basic usability in §1. Verify unknown, stale and restricted states are legible in the actual video and at phone width. Keep raw status enums in the trace and human language in the UI.

**Readiness gate.** A stranger can open the real deployment, understand the data freshness, evaluate a route, select the same stretch both ways, inspect its explanation, run the replay and restore LIVE. The team can reproduce the result and show an actual scheduled cloud run. All P0 tests and tests for enabled additions need real evidence before calling the release complete. Report missing tests as unrun.


## 16. Construction plan

**Start with a complete small journey.** A useful first milestone is a browser showing the two-segment test, its changed return interval and a reproducible trace. In parallel, validate genuine source data, terrain and an early AWS skeleton. This uncovers integration errors while the expensive preprocessing runs. A fixture-backed screen must be visibly marked as an internal test and excluded from the public build.

### 16.1 First 90 minutes

| Target window | Action | Tangible output |
|---|---|---|
| 0–20 min | Inspect repository and dependencies, assign ownership, check event eligibility and cloud access. Pull the actual ordered centreline and inspect projections. | Existing-state report, route source IDs, first geometry and gap report |
| 20–40 min | Probe all five weather control points in a single-model batch. Run a separate archive probe. | Provider fixtures, unit/time matrix, actual coverage and recorded gaps |
| 40–55 min | Agree on shared schema and test data. Implement midpoint timing and the §14 assertions. Start the reviewed rule configuration. | Passing or diagnosed fixture, explicit rule owner, draft version and test list |
| 55–75 min | Validate DEM extent and the horizon profile of a few real samples. Test replay period and write the first manifest. | Source-backed sample and replay viability record |
| 75–90 min | Test a minimal SAM deployment and scheduled invocation with authorized resources. | Actual stack and log evidence or an assigned deployment blocker |

These are timeboxes for uncovering risks. Some downloads, rule review, IAM access and processing may take longer. Start the slow tasks early. If a control point, model ID, tile or credential is missing, document the exact failure and continue independent tests.

### 16.2 Milestones and integration

| Milestone | Work and exit check |
|---|---|
| M0 · Audit and contracts | Identify actual files, approved stack and cloud access. Pin enums, input shapes, configuration owners and geometry versioning. |
| M1 · Small complete journey | Run the two-segment test in Python and through the client contract. Prove the 120, 105 and 90 minute outcomes. |
| M2 · Real data | Pin actual OSM, DSM and weather manifests, validate five points, source time semantics and candidate historical file. Establish first real scheduled run and health data. |
| M3 · Real engine | Connect the approved rules, C1, C2 and C3. Check coverage boundaries, R05 data, tier distances, JRM, R16 and traces. Test at least one genuine end-to-end trip. |
| M4 · Public core | Integrate map and paired strips, comparison, readable evidence, replay/reset and actual AWS health. Check a fresh signed-out load. |
| M5 · Priority extras | Add the matrix only after direct-solve tests. Add the second Outlook tab if ready. Drop unstable additions. |
| M6 · Freeze and submit | Execute the test plan, record actual outputs, proof and video, publish the required materials and validate the submission links. |

A solo builder follows the same milestones sequentially. For a team, divide work into data and terrain, solver and tests, frontend and explanation, deployment and demonstration. The interface owner coordinates changes. Each milestone ends with runnable evidence, a brief change summary and any unresolved decision. Routine checks can proceed independently. Escalate conflicting architecture, source changes or risk rules before changing shared behaviour.

### 16.3 Calendar in IST

- **Thursday 17 December 2026** — Start M0–M2. Surface road, terrain, weather, replay and infrastructure risks.
- **Friday 18 December** — First complete real trip, trace, deployed ingestion, replay and R16 working through the client.
- **Saturday 19 December, 18:00** — Internal feature freeze. Preserve the reliable core, test selected P1 features and capture proof. No new feature work after the freeze.
- **Sunday 20 December, 20:30** — Internal submission target. The published event close is Sunday midnight IST [1]. Check the form for any update. Preserve time for a signed-out link test and a retry.

The timetable is a project plan. It makes no assertion that an earlier gate was completed.

---

## 17. Judging and submission

The public criteria cover idea and impact, AWS use, design and usability, execution, and the recorded demonstration [1]. The event relies on the submission, with no live judging call [2]. Keep the visual story reproducible and show each differentiator you want assessed.

| Criterion | What the judge should see | Weakness to address |
|---|---|---|
| Idea and impact | A traveller who wants time at a destination and needs to understand the trip home | Without user feedback, impact remains plausible rather than demonstrated. |
| Built on AWS | One real scheduled publication and an assessment referencing the corresponding live snapshot | A console screenshot alone cannot establish end-to-end execution. |
| Design and usability | One selected stretch with two passage times, one stay adjustment, readable uncertainty | Avoid many warning cards, raw enums and competing charts. |
| Execution | Rule-trace agreement, full-trip recheck, deterministic replay, status when incomplete | Real source coverage, terrain quality and threshold rationale are the main risks. |
| Demo | A visible decision changes, then the traveller tests a delay | A narrated feature list will hide the strongest evidence. |

### 17.1 Recording plan, 2 minutes 45 seconds

| Video time | Screen and narration goal |
|---|---|
| 0:00–0:15 | Open on the hosted LIVE screen. “We want two hours at our destination. What will this stretch look like on the way back?” Show the real model, coverage and refresh time. |
| 0:15–0:30 | Switch to the labelled historical example with one click. Explain that a past weather reconstruction makes the demonstration reproducible. |
| 0:30–0:55 | Show measured road distance, the two aligned bars and the highlighted interval. Point to its two times, individual tiers and affected kilometres. |
| 0:55–1:30 | Preview the smallest qualifying change to the stay. Show return passage, remaining warnings and time traded. Test a 15-minute late return. If an earlier qualifying option exists, show the difference. |
| 1:30–1:50 | Show departure sensitivity or one computed matrix cell. Keep a single comparison in focus. |
| 1:50–2:15 | Inspect the real rule, weather interval, terrain factor and source timestamp. Show road access separately. Explain the fixed pace and the unverified aspects. |
| 2:15–2:35 | Reset to LIVE. Show SAM, configured schedule, CloudWatch record and matching live snapshot/time/model. Show the actual app request. Redact secrets. |
| 2:35–2:45 | Close with the practical takeaway and project URL. “Plan the visit with the journey home in view.” |

All numbers in the video must come from actual source-derived outputs. Only use the two-hour hook if it suits the verified scenario. Never transfer the §14 artificial example to the historical demo. If a real example has no qualifying adjustment, show that honest constraint and another computed input if time permits.

### 17.2 Submission checklist

- [ ] Check team registration and student verification. Each member registers, with a maximum of four. Check eligibility and the separate interview rules directly with the organiser [2].
- [ ] Build during the event and retain authentic repository history. Protect secrets. Publish a public repository with setup, architecture, tested configuration, licence/attribution and limitations.
- [ ] Supply a short write-up covering problem, actual implementation, AWS use, credits, AI tools used and evidence. Clearly separate unbuilt future capabilities.
- [ ] Include the actual AWS proof within the video. Upload a public or unlisted YouTube recording strictly under three minutes. Open the link and repo signed out and verify the audio, legibility and permissions.
- [ ] Test the actual deployment URL and the cold one-click historical replay. Confirm that an expired snapshot, missing source or absence of official evidence produces the stated response.
- [ ] Submit once per team through the correct event form before closure and keep the receipt. Judges select projects and the Amazon interview process has its own eligibility and discretion. Do not use a self-assigned score as selection odds.

---

## 18. Working with multiple AIs

### 18.1 Decision log

| Decision | Chosen for this revision | Reason |
|---|---|---|
| D01 | One road, one pace, one route version, one declared weather model per mode | Supports consistent comparisons and bounded work. |
| D02 | One shared evaluator and context, four HTTP operations, no independent frontend logic | Eliminates competing sources of truth. |
| D03 | UTC instants, midpoint environmental lookups, full interval official checks | Removes timing ambiguity and boundary surprises. |
| D04 | One modest stay adjustment and its overrun test as R16 | Gives a traveller an actionable choice without full routing or an optimisation platform. |
| D05 | Reuse distinct leg starts and initial offsets, drill down only on selection | Limits repeated work while keeping every result directly testable. |
| D06 | Earlier historical replay, actual AWS telemetry and JRM priorities preserved | Keeps the demo reproducible and the AWS implementation observable. |
| D07 | Numeric exposure thresholds, provider identifiers, source coverage and achieved metrics remain evidence-dependent | Prevents examples and unsupported assumptions becoming live facts. |

For a change, record the affected IDs and version, evidence or user request, previous and new behaviour, API impact, fixtures and regression result, responsible person and date. Apply a new decision once in the canonical rules or schema. Preserve a mapping for impacted clients and reference the updated PRD in handoffs.

### 18.2 AI kickoff prompt

> Read the entire WinterWay Master PRD 3.0. My task is [one concrete assignment]. Start by inspecting the actual repository and finding the relevant requirement IDs, tests, data manifests and API contracts. Give a short plan and implement the assigned work in reviewable steps. If starting from an empty repository, begin with M0 and the §14 fixture while the real data path is verified. Keep one shared C1/C2/C3 implementation and a pinned context. Preserve R01–R16, independent official access, exact time semantics, labelled historical replay and actual AWS proof. Use the same selected segment in both directions. Avoid adding services, parallel calculators, fabricated source values or extra scope. Never render a test fixture as live or historical data. Identify real blockers and proceed with independent work. Report changed files, actual tests and results, evidence and remaining decisions. Never claim deployment or real-world validation without proof.

### 18.3 Handoff format

~~~text
PRD revision / assigned requirement IDs / repository revision
Inputs and source manifests inspected
Contract changes and their consumers
Files modified and why
Tests run / actual results / unrun checks
Visible limitations / data provenance / unresolved risks
Next integration action and owner
~~~

The technical lead should check the handoff against the acceptance table, especially stale context handling, artificial data isolation, warnings under a model pass and the exact return comparison. Agents reviewing code should report concrete file, line or test evidence and distinguish mandatory failures from optional opportunities.

---

## 19. Sources and provenance

The primary product inputs were the original resident and tourist description, WinterWay_Hackathon_Idea_and_Scope_v2.pdf, WinterWay_Product_Idea_and_Implementation_Spec_v2.pdf, WinterWay_Master_Product_and_MVP_Build_Spec_v2_1.pdf and the previous Master PRD 2.0. The v2 PDFs are alternate exports. The final nine pages of the v2.1 PDF informed delivery and proof priorities. Revision 3.0 consolidates these and the owner's request for a cleaner construction plan. It adds the bounded comparison R16, resolves internal timing and status conflicts, narrows optional feature work and supplies an implementation fixture. Earlier AI ratings are excluded from the build contract.

External references reviewed on 17 December 2026. The references establish the event, relevant provider behaviour and technical design basis. They do not verify a deployed WinterWay instance, a working forecast at every control point or a scientifically validated hazard model.

1. [WeMakeDevs Winter Hacks event and published judging criteria](https://www.wemakedevs.org/aws/winter)
2. [WeMakeDevs event rules, submissions and interview conditions](https://www.wemakedevs.org/aws/winter/rules)
3. [Drive Weather route forecasts and elevation](https://driveweatherapp.com/)
4. [Open-Meteo forecast API, coordinates, model selection and hourly variable definitions](https://open-meteo.com/en/docs)
5. [Open-Meteo GFS documentation for the first live model probe](https://open-meteo.com/en/docs/gfs-api)
6. [Open-Meteo historical weather and reanalysis models](https://open-meteo.com/en/docs/historical-weather-api)
7. [Copernicus DEM GLO-30 surface model description](https://dataspace.copernicus.eu/explore-data/data-collections/copernicus-contributing-missions/collections-description/COP-DEM)
8. [OpenStreetMap Foundation tile usage and attribution policy](https://operations.osmfoundation.org/policies/tiles/)
9. [Indian Express, regional snowfall report dated 23 January 2026, historical search lead only](https://indianexpress.com/article/cities/chandigarh/shimla-snowfall-traffic-power-supply-imd-weather-10490004/)
10. [AWS SAM ScheduleV2 and EventBridge Scheduler](https://docs.aws.amazon.com/serverless-application-model/latest/developerguide/sam-property-function-schedulev2.html)
11. [DynamoDB conditional writes and retries](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/WorkingWithItems.html)
12. [AWS Lambda execution reuse and operational practices](https://docs.aws.amazon.com/lambda/latest/dg/best-practices.html)

## 20. Shared vocabulary and finish line

| Term | Meaning |
|---|---|
| Chainage | Measured distance along the road, anchored at Shimla. |
| DSM and terrain shadow | Surface elevation including objects, with an estimate of when that surface blocks direct sun. |
| Control point | A requested model location. Several road segments can share a grid cell. |
| Exposure | Weather and terrain indicators evaluated under transparent prototype rules. |
| Access | Independent official evidence for the actual route, time, direction and vehicle. |
| Context | The fixed versions, weather, rules, evidence, mode and reference used to compare inputs. |
| JRM | Contiguous additional initial-departure delay passing checks on a discrete grid. |
| Overrun | Extra stay time at the destination with the outward journey unchanged. |
| Decision Trace | The actual inputs, rules, uncertainties and versions behind a result. |
| Replay | Historical reconstruction of weather used to demonstrate the same code path. |
| Fixture | Artificial input with known expected output for testing only. |

**Construction finish line.** A traveller can point to a real stretch of road, read the two modelled passage times, understand the changed warning, compare a feasible change to the visit, see how a delay affects it and tell what remains unverified. A reviewer can reproduce that decision and identify the AWS run behind the live data.

**End of WinterWay Master PRD 3.0**
