# Decision log

Master PRD 3.0 is authoritative. This records how we read it where the text left
a choice. Changing one means changing its test.

| # | PRD | Reading used | Why |
|---|---|---|---|
| 1 | §8.5 | During the stay search, HIGH plus missing data counts as a known failure and the search continues. Missing data alone stops it. | Same precedence as JRM in §8.4 and the verdict order in §8.2. |
| 2 | §8.2, §8.5 | An unresolved vehicle restriction gives `INSUFFICIENT_DATA`, but `complete` stays true. `complete` describes model inputs only. | §8.2 lists coverage and restrictions as separate fields. |
| 3 | §3.1, §9.1 | Official OPEN evidence that is 12 or more hours old verifies nothing, either when the question is asked or on entry to the segment. | Owner decision, see below. It is stricter than §3.1, which measures freshness once per request, and §9.1, which asks for timely evidence but states 12 hours only for closures. A notice dated after the question is asked is not relied on. |
| 4 | §11.3 | Stale weather makes every segment `UNKNOWN`. | §7.1 lists freshness as a required input. |
| 5 | §4, §11.2 | `vehicle_class` accepts only `UNSPECIFIED`. | No verified vehicle taxonomy exists (§4.1). |
| 6 | §11.1 | Outlook and matrix have request types only. Their responses are added with the features. | Avoids fixing shapes nothing has produced. |
| 7 | §11.2 | Fixtures use the public schema with only the mode enum replaced, inside `tests/`. | The public contract cannot express `TEST_FIXTURE`. |
| 8 | §8.1 | Lengths are integer millimetres; each time boundary is rounded once to the microsecond. | Reversed legs take exactly the same time. |
| 9 | §5.1 | Towns are OpenStreetMap place nodes moved to the nearest mapped point on the road, at most 100 m away. Segments are cut at mapped points too. | No coordinate is invented. |
| 10 | §5.1 | `Segment` in the contract has a `section`, `CITY_APPROACH` or `NH5`. | Needed to show the city approach separately. |
| 11 | §6.1 | Live model is `gfs_global`. `gfs_seamless` is not used. | One model. Open-Meteo describes its seamless options as combining a provider's models. |
| 12 | §6.4 | Replay model is `era5`. `era5_land` returned no precipitation here, and `era5_seamless` blends two datasets. | Only `era5` is a single model with every required value. |
| 13 | §6.3 | A departure with no weather data is refused. One that starts inside the data and returns outside it gets a partial result. | §6.3 asks for both. |

## Decided by the Project Owner

| Date | Decision | Effect |
|---|---|---|
| 17 Dec 2026 | Deploy in Sydney, `ap-southeast-2`. | Our AWS account's managed policy denies other regions such as Mumbai. The PRD names no region, so it is unchanged. The SAM template should keep the region as a parameter. |
| 17 Dec 2026 | The route starts in Shimla city: Cart Road, Victory Tunnel, Circular Road, Sanjauli and Dhalli Tunnel to Dhalli, then NH-5 to Narkanda. | Closer to the journey a visitor drives. PRD §4 says NH-5, which goes around the city. Shimla–Dhalli is labelled `CITY_APPROACH`, never NH-5. The seven towns and chainage from Shimla are kept. |
| 17 Dec 2026 | A connected road on the map does not show that the public may use it. | Unverified access stays `UNKNOWN`. The route checks read map tags only. |
| 18 Dec 2026 | Forecast freshness. FRESH up to and including 7 hours after the last good fetch, and up to and including 18 hours after the model run started. STALE beyond either. Fetch every 3 hours. | `backend/domain/freshness.py`. Connected in M3 stage 3. GFS runs every 6 hours and became available 5.3 to 6 hours after starting when checked. |
| 18 Dec 2026 | **D1: every exposure category stays `UNKNOWN`.** No snowfall-only prototype and no numeric threshold are approved. The public evidence (published criteria, the ten-winter dataset, the NH-5 closure search) cannot calibrate or validate any exposure rule. | `config/c1_ruleset.json` stays the unpublishable draft with no rules (later the same day replaced by the approved rule-free release, E2 and E3 below); nothing in the evaluator changes. Every segment is `UNKNOWN` (`NO_RULES_CONFIGURED`), every trip `INSUFFICIENT_DATA`, never LOW and never a model pass. Weather and official access stay separate. The public API refuses with `503 RULES_NOT_PUBLISHABLE`, because PRD 7.1 requires a release file to contain rules. Consequences for M3: `docs/evidence/m3-d1-consequences.md`. Evidence: `d1-decision-package.md`, `d1-closure-records-report.md`, `docs/research/winter-dataset.md`. |
| 18 Dec 2026 | The website's background map is OpenFreeMap's public instance (§4.1). Free, no key, no uptime promise. | `frontend/src/RoadMap.tsx`. Each visitor's browser contacts tiles.openfreemap.org. Country and state borders are left out. If it fails, the road is drawn on a plain ground. |
| 18 Dec 2026 | One new live forecast fetched for M4, 15:25 UTC. | `scripts/refresh_forecast.py`, which leaves the M3 evidence alone. Further fetches need approval again. |
| 19 Dec 2026 | **Fog camera added**, outside PRD 3.0, at the owner's request: live camera and photo, six looks, and recognition of people and vehicles with a ready-made model. | `fog-camera/`. A separate page that runs in the browser. It shares no code or data with the trip planner and never changes a trip result. The same day the owner answered "not now" to linking it from the website and to running its tests on GitHub. |
| 19 Dec 2026 | **The fog camera becomes part of the website**, as its second page. This replaces "not now" in the row above, for the link and for its tests on GitHub. | Now `frontend/fog-camera/`, served at `/fog-camera/` and linked in the header of both pages. Still experimental and outside PRD 3.0. It shares no data with the trip planner, never changes a trip result, and its warning stays on screen. It shows no trip, so the release gate does not cover it: once the website is hosted, anyone can open it. Not tried on a real phone. |
| 18 Dec 2026 | Closure expiry. An active closure restricts. Once it has ended, access is `UNKNOWN` unless official evidence confirms the road is open. Never infer reopening from expiry. | `backend/domain/access.py`. Detailed by choices 1 to 3 below. |

Measured for the route decision, both from the same Shimla start to Dhalli: 7.29 km
by the city road and 20.77 km by the NH-5 bypass, so the bypass is 13.48 km
longer. Evidence: `docs/evidence/m2-bypass.json`. An earlier version of this page
said 12.43 km, which compared two different starting points.

### Review of the remediation, 18 December 2026

| Choice | Decision | Where |
|---|---|---|
| 1 (A) | After a closure ends, an open notice counts only if it was confirmed after that closure was. | `backend/domain/access.py` |
| 2 (A) | An ended closure stays visible for information. It no longer blocks. | `backend/domain/access.py` |
| 3 (B) | Choices 1 and 2 apply to vehicle restrictions too, whatever they meant for the vehicle. | `backend/domain/access.py` |
| 4 (A) | A missing or future fetch or model-run time is `INSUFFICIENT`, never `FRESH`. | `backend/domain/freshness.py` |
| 5 (A) | A departure with no weather data is refused with a clear error. | `backend/api/boundary.py` |
| 6 (A) | Terrain heights below −500 m or above 9,000 m count as missing. | `scripts/terrain.py` |
| 7 (A) | The "Current project status" section of `CLAUDE.md` is updated, and nothing else in it. | `CLAUDE.md` |

### Age of open notices, 18 December 2026

Approved by the Project Owner after the first F2 fix, `4bf315a`, proved incomplete:
it checked age only when the question was asked.

- An open notice under 12 hours old is `FRESH`. At 12 hours or more it is `STALE`.
- Age is checked on entry to each segment, separately for every passage, outbound and return. A notice already stale when the question is asked stays stale.
- Freshness and validity must both pass. Validity means that the notice's own start and end cover the passage from entry to exit.
- Closures and restrictions block as before, whatever their age. Their label is still judged when the question is asked. Expiry never means `OPEN`.
- LIVE asks the question at the server clock of the request. A replay asks it at its fixed reference time and never reads the server clock.

Where: `backend/domain/access.py`. Each segment's `evidence_quality` shows the result. A notice's own `stale` flag describes only the moment the question was asked.

### M3 contract and order of work, 18 December 2026

| Decision | Effect |
|---|---|
| **D11.** Add the contract fields in section 4.2 of `docs/evidence/m3-readiness-assessment.md`, keeping the name `ww.v1`. | Done in M3 stage 1. `contracts/ww.v1.schema.json` holds exactly those definitions. Values that later stages produce are null, explained by `NOT_IMPLEMENTED`. |
| D11 conditions: the notice quality label is for display only, an expired opening keeps its record and provenance, `stale` keeps its meaning, every null is explained. | The label is computed in `backend/domain/assess.py` and nothing reads it. Keeping expired notices is tested in stage 7. |
| `SolarTerrain.light` describes the stored road points only and is decided by `maximum_sun_altitude_deg`. The midpoint values are diagnostic only. | Contract wording. Calculated in stage 5. |
| **D14.** M3 stages 1 to 8 may proceed while M2 is incomplete, one stage at a time, each stopping for review. | The PRD and the M2 exit criteria are unchanged. M2 stays incomplete. |
| **N1 to N3.** `ThresholdTest.input` names: `dew_point_depression`, `temperature_change_3h`, `shade_fraction`, `recent_shade_fraction`, beside the four provider names. | In the contract's reason rules. |
| **N4.** "Recent daylight support" gets no name until D1. Until then it is a gate, with only the generic reasons. | In the contract's reason rules. |
| Evidence lists follow record ID order, and record IDs are unique. | Done in M3 stage 1. Trace IDs no longer depend on the order in which notices were loaded. |

The owner defined M3 stage 1 as the contract and the evidence order. The input checks the assessment had planned for stage 1 (F13, F14, F15, L3, L8) are not done yet.

### Readings made while building M3 stage 3, to be confirmed by the owner

| Reading | Why |
|---|---|
| With two published model runs, both must be 18 hours old or less, so the older one counts (assessment D9). | It is the only reading that never calls a forecast fresh when the approved rule would not. |
| A run whose data became available after the forecast was fetched cannot describe it. The forecast is then `INSUFFICIENT`. | Run times are published apart from the forecast. |
| A live forecast must hold exactly the requested hours, with one hour of slack at the turn of an hour. | PRD §6.1 rejects a wrong shape. |

### Readings made while building M3 stage 5, to be confirmed by the owner

| Reading | Why |
|---|---|
| "Astronomical horizon" means true altitude 0, without the bending of light. | It is the literal reading of §5.2, and the terrain horizons are geometric too. With bending, night would start about 0.57° later. |
| The sun is calculated by the Meeus method in the app, without a library. Measured against NREL's SPA over one winter: 0.0042° altitude, 0.0055° azimuth. | No new runtime dependency. |
| While D5 is undecided, a segment with a road sample inside a listed tunnel has no shade value. | Missing is never favourable. On the current road this is one segment, `r1.s005`. |
| Shade needs every daylight sample's horizon; if one is missing the value is withheld. | §5.2: missing required daylight observations prevent using the feature. |

### Readings made while building M3 stage 6, to be confirmed by the owner

| Reading | Why |
|---|---|
| The rules file is JSON, with a list of approved file hashes beside it. The YAML draft is replaced. | The package already reads JSON. Listing hashes means a file cannot approve itself. |
| All conditions in a rule must hold; alternatives are separate rules; the strongest tier wins. | PRD §7.1: no additive points. |
| A rule using shade must also test temperature and a moisture or precipitation input. | §7.1: shade or night alone cannot establish a hazard. |
| At night, shade conditions do not fire and are not treated as missing data. | §7.1: night is a valid astronomical state. |
| A missing required input, an empty rules file, or rules that could none be evaluated give `UNKNOWN`. | §7.1: never fall through to LOW. |

### Readings made while building M3 stage 7, to be confirmed by the owner

| Reading | Why |
|---|---|
| A notice is replaced only by one that is issued, verified, certainly located, covers the same segment and direction, and is in effect when the segment is entered. | R10. Anything less keeps the old restriction. |
| A replaced closure whose replacement has ended gives `UNKNOWN`, not `CLOSED` or `OPEN`. | The authority withdrew the closure; expiry never implies open. |
| An unverified or uncertainly located closure still closes; the same doubt means an opening proves nothing. | Caution (PRD §10). |
| The evidence label of an `OPEN` segment comes from the notice that verified it. | Audit finding L2. |

### Readings made while building M3 stage 8, to be confirmed by the owner

| Reading | Why |
|---|---|
| A LIVE departure earlier than the moment of asking is refused, to the second. | D10: refuse, with no allowance. |
| LIVE offers the hours from the fetch hour to 48 hours after the fetch. A replay offers its analysed days, and its clock is their first instant. | PRD §6: the retrieval buffer is never offered as forecast. |
| If the official record set cannot be read, the context is refused with `ROUTE_UNAVAILABLE`. | Carrying on could hide a closure. The contract has no code for it. |
| LIVE uses only `REAL` notices and a replay only `HISTORICAL` ones. Stored `SIMULATED` notices reach neither. The optional simulated replay presets of PRD §6.4 are not built. | R13. |
| Health is `UNAVAILABLE`, and the outlook capability is off. | No scheduled run exists, and the outlook response is not approved. |

### Readings made while building the M4 HTTP API, to be confirmed by the owner

| Reading | Why |
|---|---|
| A local preview may serve the not-assessed release without the gate, to this computer only. The gate file is unchanged and the shipped package holds no way around it. | The frontend that shows the disclosure must be built before the gate can open, and needs answers to build against. E2 forbids public exposure. |
| A 404, 405 or 500 carries `message` and `correlation_id` but no `code`. | `ww.v1` has no fitting code, and the owner owns the contract. |

### D1 evidence route, 18 December 2026

Approved by the Project Owner. This is an explicit exception to the M3 instruction
(`docs/evidence/M3_AUTONOMOUS_EXECUTION.md`) that forbade fitting thresholds to
historical storm data. The Master PRD is unchanged.

| Decision | Effect |
|---|---|
| D1 Route A: cutoffs need cited outside evidence. The published criteria found use road surface temperature, 24-hour totals or other climates; none transfers to WinterWay's modelled inputs. | `docs/evidence/d1-rule-worksheet.md` stays blank. No threshold is approved. |
| Winters other than January 2026 may be used to calibrate and validate exposure rules. | Protocol in `docs/evidence/d1-calibration-protocol.md`. |
| January 2026 is the final held-out test. It is not used until the rule table is frozen, and nothing is tuned after the test. | Any value already seen is disclosed in the protocol. |
| Use local IMD observations and documented NH-5 closure events, with provenance and recorded gaps. | |
| Closures are imperfect administrative outcome labels, not measurements of road icing. | |
| The aim is a locally evidence-supported snow and closure exposure rule. It is never described as a validated road-ice model. | Applies to all wording, including the UI and the submission. |
| Thresholds, rationale, limitations and uncertainty are frozen and documented before the January 2026 test. | |
| No threshold is invented for an unsupported category. Those stay `UNKNOWN`. | |
| Nothing is implemented or activated until the evidence and the proposed rule table are reviewed by the owner. | `config/c1_ruleset.json` and `config/approved_rulesets.json` unchanged. |
| D1 option 3 (owner, 18 December): look for NH-5 closure records before deciding on any prototype. Result: nine news-reported event days in five of ten winters, no official primary records, no records of open days. Insufficient to calibrate or validate any rule. | `docs/evidence/d1-closure-records-report.md`, `data/research/closure_records.csv`. No rule approved. |

## Owner exceptions to the frozen PRD

The Master PRD file is not edited. Each exception below is the owner's explicit
departure from its text, with conditions.

### E1. Historical calibration (18 December 2026)

Winters other than January 2026 may be used to calibrate and validate exposure
rules; January 2026 is the held-out final test. Departs from the M3 instruction
against fitting thresholds to historical storm data. See "D1 evidence route".

### E2. EXPOSURE_NOT_ASSESSED release (18 December 2026)

Departs from PRD 7.1: "A release rule file must define complete eligible
conditions, units, IDs, explanations, tested numeric thresholds and a default."
A rules file with `release: EXPOSURE_NOT_ASSESSED` holds no rule and may be
approved and published, so that timing and official access can be served while
exposure is not assessed (D1). Conditions set by the owner:

1. Every exposure segment and trip classification stays `UNKNOWN`.
2. Never LOW, a model pass or any suggestion of safety from missing rules.
3. Journey timing and official access are returned independently.
4. Access `UNKNOWN` stays distinct from exposure `UNKNOWN`.
5. The API returns a mandatory disclosure (`exposure_notice`). **Any public
   frontend showing journey results must display it prominently; this must be
   implemented and tested before public release, and until then the release
   is not publicly exposed** (`config/release_gates.json`, closed).
6. No exposure distance, resilience margin, HIGH-removal or minimum-stay
   recommendation is produced; withheld values are null, never zero.
7. The PRD is preserved; this record is the exception.
8. Tests cover LIVE and HISTORICAL_REPLAY private paths, missing rules,
   official closures, missing and unreadable official records.
9. **M3 stays PARTIAL.** This exception satisfies none of R05, R06, R09, R14,
   R16 or the M3 exit.
10. Unaccepted replays are never served: `REPLAY_UNAVAILABLE` stays.

Implementation: `backend/domain/c1.py` (release states), `backend/domain/assess.py`
(withheld fields, official-only critical segment, guard), `backend/api/gates.py`,
`contracts/ww.v1.schema.json` (conditional rules), `frontend/src/disclosure.ts`.
Tests: `tests/test_exposure_not_assessed.py`, `tests/test_d1_all_unknown.py`,
`frontend/test/disclosure.test.ts`. Opening the release gate is an owner
decision.

### E3. M3 closed with a stated scope exception (18 December 2026)

**Departs from** PRD §16.2, M3 exit: "Connect the approved rules, C1, C2
and C3. Check coverage boundaries, R05 data, tier distances, JRM, R16 and
traces. Test at least one genuine end-to-end trip."

**Decision.** M3 is recorded as **closed with an approved scope exception**,
not as compliant with the PRD. It is closed when every item in "Closure
evidence" below exists and has been reviewed by the owner.

**Rationale.** Under D1 no exposure rule can be approved: published criteria
use road-surface measurements WinterWay does not have, ten free winters of
data contain no road outcomes, and public NH-5 closure records are too few
and unofficial to calibrate anything. Holding M3 open indefinitely would
stop the MVP; closing it as compliant would be untrue. This exception
closes the engineering milestone while keeping every exposure gap visible.

**What "approved rules connected" means under E3.** The owner-approved
`EXPOSURE_NOT_ASSESSED` release (exception E2) is the packaged rules file,
approved by its exact SHA-256:
`1fc9406677325baed0b5258da91138c2e81bd557b0a4dbe473cd79d4a3155869`.
It holds no rule. Every exposure classification stays `UNKNOWN`; no
numerical threshold or alternative classification is introduced.

**Requirements not satisfied, deferred until approved exposure rules and
supporting evidence exist:** R05 (day outlook), R06 (exposure rules), R09
(initial delays and JRM), R16 (stay comparison and overrun test), and
real-data tier distances (§5.3). Also not satisfied: R14 (historical replay
demo), because the replay cannot be accepted without approved rules (§6.4).
None of these may be reported as met.

**Satisfied under E3:** C1 connected (returns `UNKNOWN`), C2 timing, C3
official access logic, coverage boundaries, traces, one genuine LIVE trip,
the internal LIVE check (stage 11).

**Constraints.** The public release gate stays closed until M4 implements
and tests the prominent frontend disclosure (E2 condition 5). Historical
replay is excluded from M3 and stays `CANDIDATE`; `REPLAY_UNAVAILABLE`
stays. The Master PRD is unchanged.

**Closure evidence.**
1. Release record: the file above packaged as `config/c1_ruleset.json`, its
   hash in `config/approved_rulesets.json`, the loader accepting it, the gate
   closed.
2. Stage 11 report `docs/evidence/m3-stage11-live-check.json`: one real
   forecast fetched and stored with its raw answer (closes audit finding
   L10); freshness `FRESH` when checked and `STALE` beyond the approved
   limits; coverage window; a past departure refused; a departure outside
   coverage refused.
3. Genuine LIVE trip report `docs/evidence/m3-genuine-live-trip.json`: real
   route, terrain and forecast through the private path with the approved
   release; schema-valid; every segment `UNKNOWN`, status
   `INSUFFICIENT_DATA`, withheld fields null, disclosure present.
4. Determinism: the same trip run twice, and once on a clean copy of the
   repository files, gives identical plan, comparison and trace IDs.
5. Hand-check: for one segment, entry, passage and exit times recomputed by
   hand from its chainage at 28 km/h, and the forecast values in its trace
   matched against the stored raw provider answer.
6. M3 exit report with this scope exception and the deferred requirements.

**Reopening.** If exposure rules are later approved under PRD §7.1, R05,
R06, R09, R16 and tier distances are tested on real data and this exception
is withdrawn for them.

Approved by the Project Owner on 18 December 2026 (checklist A1 to A8). Readings recorded at stages 3 and 5 to 8 stay unconfirmed (A6). Release record: `config/approved_rulesets.json`.

### E4. Website served by a Lambda function URL, not Amplify (20 December 2026)

**Departs from** the stack in `CLAUDE.md` §3: "Hosting: AWS Amplify".

**Decision.** The website (trip planner and fog camera) is served over HTTPS from a Lambda function URL in stack
`winterway-web` (`infra/web-lambda.yaml`, server `infra/web-lambda/handler.mjs`, packaging
`scripts/build_web_lambda.py`). The backend's `AllowedOrigins` holds that address.

**Rationale.** The deployment account refuses Amplify Hosting ("maximum number of apps" with none created) and
CloudFront ("Your account must be verified before you can add new CloudFront resources"). Everything stays on AWS.
`infra/web.yaml` (S3 and CloudFront) is ready for when AWS verifies the account.

**Limits.** No CDN, so every file comes from Sydney. Lambda concurrency in this account is 10, shared with the API
and ingestion, so many simultaneous visitors may see refusals. The fog camera's headers are sent by the server.

Requested in chat on 20 December 2026 by the team member whose AWS account is used. To be confirmed by the Project Owner.

### E5. Public release gate opened (20 December 2026)

**Decision.** `config/release_gates.json` has `open` and `frontend_disclosure_verified` set to `true`, so the public
API serves the rule-free `EXPOSURE_NOT_ASSESSED` release (E2, E3) to anyone.

**Condition met.** E2 condition 5: the public website shows `exposure_notice` prominently with every journey result.
It is implemented and covered by the browser tests, and checked on the deployed website after this change.

**Unchanged.** Every exposure grade stays `UNKNOWN` (D1); no threshold is approved. Historical replay stays
unavailable. Official road access stays separate from exposure.

**Tests.** The closed gate stays tested: the `closed_gate` fixture in `tests/conftest.py`, and the `public` scenario
of `tests/e2e_server.py`, close it whatever the file says.

Approved in chat on 20 December 2026: "Owner approves, open it".

### E6. Trips between any two places in a supported hill area (20 December 2026)

**Departs from** Master PRD §2.3 and §12 (no second corridor, no other roads), §4 and §18.1 D01 (one road),
§5.1 (seven towns), §6.1 (five weather points in one request), §10.3 (only listed origins), §11.1 (four operations)
and §16.3 (feature freeze).

**Decision.** Build `docs/ANY_ROUTE_PRD.md`, following `docs/ANY_ROUTE_PLAN.md`, as an addition to the Master PRD.

1. The feature is allowed, although the Master PRD excludes it.
2. Building may start now, on its own branch. Nothing goes into `main` or onto AWS before the current version is submitted and the owner says so.
3. Himachal Pradesh first, then Uttarakhand.
4. Trips of 2 to 150 km one way.
5. A start or end over 500 m from a main road is pointed out. Over 2 km it is refused. Within 300 m of one of the seven stored towns counts as that town.
6. Above 3,000 m, the high-road notice is shown (new PRD, section 7). It is not an exposure rule.
7. A different way back is mentioned when more than 1 km of it lies over 150 m away.
8. One pace, 28 km/h, on every road.
9. The additions to `ww.v1` listed in the new PRD, section 9.
10. Offline downloads: two road files from Geofabrik (226 and 354 MB) and up to about 1.7 GB of Copernicus terrain. The package `osmium` 4.4.0, for offline use only.
11. A scheduled forecast for about 360 points, while the project is non-commercial.
12. A height difference of over 300 m between the road and its forecast point is mentioned.

**Still needs its own yes each time (AD-13).** Deploying, the first area forecast, turning on its schedule, opening its gate.

**Affected.** R01, R02, R03, R07, R10, R12, R13 and R15, with tests T01, T02, T03, T07, T10, T12, T18, T19 and T21. For the stored road
they stay as they are. For other roads, AR-01 to AR-21 and AT-01 to AT-22 of the new PRD apply. What E3 defers stays deferred on every road.

**API.** Two new operations, `POST /v1/routes` and `POST /v1/context`, and an optional `route_key` in `POST /v1/assess`. Old requests and answers keep working.

**Reading used, not one of the 12 decisions.** Reading 9 above stays for the stored road: places at most 100 m away, cuts at mapped points.
On other roads, decision 5 sets the distance. Where two mapped points are far apart, the mapped line between them is cut.

**Unchanged.** Every exposure grade stays `UNKNOWN` (D1) and the notice comes first (E2). Official access stays separate.
The stored Shimla–Narkanda road and its answers stay as they are. No weather, road or terrain service is called while a trip is planned.

**Condition.** The new part has its own release gate, `any_route_public`, which is closed. Only the owner opens it, after AT-01 to AT-22 pass.

Approved by the project owner in chat on 20 December 2026: "Accept all 12".

**Changed later the same day.** The owner wanted a trip between any two places in Himachal Pradesh to work like the
stored road, with the 3D map and day and night, and decided three things in chat on 20 December 2026:

- **Decision 4 (AD-4) becomes trips of 2 to 1,000 km one way** (`max_trip_m` in `config/areas.json` and in the settings
  of the built area's manifest; the area's content and version are unchanged). The longest trip found in the area is
  Chitkul to Bharmour, 612 km, about 22 hours each way at 28 km/h, so part of a long trip can fall after the forecast
  ends. Chosen: "Every trip in Himachal (Recommended)".
- **An area forecast point may be answered from a model cell up to 25 km away, not 20** (`live.max_grid_offset_km` in
  `config/weather.json`; the 20 km was a setting, not a PRD rule). At 20 km the answer for 3 of the 537 points was
  refused (20.5 to 21.5 km, near Udaipur, Sihunta and Manali), so no area forecast could ever be stored. The stored
  road's five points are 2 to 6 km from their cells, so its answers do not change. Chosen: "Allow 25 km (Recommended)".
- **The first area forecast (AD-13)**, given as "start working on it gather what all the data you want". It was fetched
  once, on one computer, with `python -m scripts.refresh_area_forecast`, into `data/area-forecasts/` (GFS run of
  20 December, 00 UTC). Nothing was deployed, the schedule is still off and `any_route_public` is still closed: each
  still needs its own yes. Each new local forecast needs the owner's yes too.

Not measured on AWS: on this computer the context for the longest trip takes about 6 s, and `CoreApiFn` stops after 15 s.

### E7. Winter exposure graded by one snowfall rule, an owner prototype (20 December 2026)

**Decision (D1 revisited).** The packaged release `config/c1_ruleset.json` (`winterway-c1-snowfall-prototype`,
release `RULES`) has one rule, `C1-SNOWFALL-FORECAST`: a stretch is **Moderate** when the forecast shows snowfall
**more than 0 cm** in the hour it is passed. Nothing is ever graded Elevated or High. Without snowfall the stretch is
Lower; without temperature, dew point or precipitation it is Unknown. Chosen: "Snowfall rule (Recommended)".

**What Lower means (P6 option a).** Lower is shown with the rule's own limitation first among the trip's source
limitations: ice, frost, snow lying on the road and closures are not assessed. Chosen: "Lower exposure (Recommended)".

**What follows.** With an assessed release the engine runs what PRD 8.3 to 8.5 describe and E2 had withheld: tier
distances and ranges, the three later starts, the Journey Resilience Margin, the 15-minute overrun and the shorter
stay (R09, R16). The website leads with PRD 13's outcome and shows these as "If your plans change".
The release gate of E5 holds back only a release that assesses nothing.

**Kept.** The rule-free release of 18 December is archived as `tests/fixtures/rules/exposure_not_assessed.json`;
both hashes are in `config/approved_rulesets.json`. Tests that pin the earlier behaviour use it, as does the closed-gate
`public` scenario of `tests/e2e_server.py`. This threshold is an owner prototype, not a calibrated one: the D1
calibration protocol still applies before any other tier or threshold.

Approved in chat on 20 December 2026: "Snowfall rule (Recommended)" and "Lower exposure (Recommended)".

### E8. Three winter weather levels, on every road (20 December 2026)

**Decision.** The packaged release `config/c1_ruleset.json` (`winterway-c1-weather-levels`) has three rules and replaces
the single snowfall rule of E7:

- **High:** 0 °C or colder **and** at least 1.0 mm of precipitation in the hour a stretch is passed;
- **Medium:** any snowfall, **or** 0 °C or colder;
- **Low:** neither. Without temperature, dew point or precipitation the stretch has no data, never Low.

The levels describe forecast weather, not proven road danger, and the website says so. They apply to every road the
API serves, the stored one and those of E6.

**Departs from** the advice in `docs/evidence/d1-decision-package.md` (P5: Moderate at most). The owner was told.

**What supports it.** The numbers were fixed before being tried on any weather. Then, on archived GFS forecasts for the
nine days NH-5 was reported closed or diverted, the worst daytime level was High on 7 and Medium on 2. The rule of E7
gave Low on 3 of them. High came up on 24 of 407 winter days in all. This is a small test on news reports, with no
record of days the road was open, so it is support and not validation.

**Kept.** The release of E7 is archived as `tests/fixtures/rules/snowfall_prototype.json`.

Numbers approved by the owner in chat on 20 December 2026 ("Winter weather level (Recommended)"). After seeing samples of
each feature, the owner asked the same day for "all the risk analysis feature we just discussed" on every route.

### E9. Four days of forecast, official alerts, and a planner led by its risk analysis (20 December 2026)

**Decision.**

1. **The offered window is 96 hours, not 48** (departs from PRD 6.1). `forecast_hours` in `config/weather.json` is 98. The
   model gives true hourly values for 120 hours after its run starts, so no hour is filled in. A forecast stored with
   the earlier 50 hours still loads.
2. **Official alerts are read live** from the Himachal Pradesh feed of NDMA SACHET (`POST /v1/alerts`,
   `backend/io/cap_alerts.py`), kept for ten minutes. An alert is matched to the road by its outline and height, and to
   the trip by its times. It never changes a weather level or road access. If the feed can't be read, the page says so.
3. **The word "unverified" is not shown.** Where no official notice exists the page says "No official closure notices",
   with the district helpline to ask whether the road is open. It never says that the road is open. The API's codes
   (`UNKNOWN`, `ACCESS_UNVERIFIED`) are unchanged.
4. **The planner opens on "Risk analysis"**, with its details on the left half and the map on the right.

**Why no road status is shown.** No public feed of closures exists for Himachal Pradesh. The state's daily reports reach
the public as district totals in the news: 70 roads were reported blocked on 16 December 2026, most in Lahaul and Spiti.

Requested by the owner in chat on 20 December 2026: "go get DATA", "I HATE THE WORD UNVERIFIED", "Add a new Header inside
trip planner just for risk analysis".

### E10. Plainer words in the leading outcome (20 December 2026)

Called E8 in the commits of the same evening that made it (`be5f3d9`). Renumbered when they were merged with the work
above, because E8 is already named in the approved rules file.

**Departs from** Master PRD §13's text for a trip with nothing to warn about ("Available inputs have no configured
warning. Verify official notices before travel.").

**Decision.** The banner says what is not forecast for the hours you drive, how much of the drive is in the dark,
the coldest forecast air on the way, and "Ice, snow already on the road and closures are not checked". The dark and the
cold are read from the API's traces and grade nothing. The rule's own text stays, under "How the levels work".
On a road above 3,000 m the high-road notice (E6, decision 6) leads, with the title "High road: ask if it is open", so
that a pass never looks like a good answer. Grades, statuses and the separate access line are unchanged.

**Affected.** R12 and T12 (wording only). No API change.

Approved by the project owner in chat on 20 December 2026: "okey go on with the fix in the fastest manner selecting
from the highest importance to lowest inportance", after a list that named this message and the missing warning.

### E11. Any two places in Himachal opened to the public (20 December 2026)

**Decision.** `any_route_public` in `config/release_gates.json` is open, the statewide forecast is fetched on AWS, and its
3-hour schedule is on (`AreaScheduleState=ENABLED`).

**Not met when it was opened.** E6 asked for AT-01 to AT-22 first. The automatic ones pass. Nobody who knows these roads
has reviewed the routes, and no real phone or screen reader was used.

**To undo.** `AnyRouteRateLimit=0` and `AreaScheduleState=DISABLED` in the stack `winterway` switch off other roads and
their forecast. Shimla–Narkanda keeps working.

Asked for by the owner in chat on 20 December 2026, after being told that it includes the public switch and the 3-hour
statewide forecast: "Now time todeploy all of this into AWS".

## Ownership

Decided by the Project Owner on 17 December 2026.

| Responsibility | Owner |
|---|---|
| Approving numeric C1 exposure thresholds (§7.1) | Project Owner |
| The shared `ww.v1` API contract (§0.1) | Project Owner |

Owning the approval does not approve any value. No C1 threshold is approved: on 18 December 2026 the owner decided that all exposure categories stay `UNKNOWN` (D1). The only approved rules file is the rule-free `EXPOSURE_NOT_ASSESSED` release (E2, E3), public since 20 December 2026 (E5).

## Open

- Numeric C1 thresholds: decided against for now (D1, 18 December 2026). Reopening needs new outcome evidence, such as official daily NH-5 road status.
- Audit findings that are not fixed: see `docs/evidence/audit-findings.md`.
- AWS account, budget, deployment, first fetch, schedule, release gate, licence and the rest: see [NEXT_STEPS](NEXT_STEPS.md#decisions-the-owner-needs-to-make). Record each answer on this page.
