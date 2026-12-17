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

## Ownership

Decided by the Project Owner on 17 December 2026.

| Responsibility | Owner |
|---|---|
| Approving numeric C1 exposure thresholds (§7.1) | Project Owner |
| The shared `ww.v1` API contract (§0.1) | Project Owner |

Owning the approval does not approve any value. No C1 threshold is approved yet.

## Open

- Numeric C1 thresholds, with rationale and boundary tests, for approval (§7.1). The rules file is `config/c1_ruleset.json`; it becomes usable only when its SHA-256 is added to `config/approved_rulesets.json`.
- Map tile provider (§4.1).
- Audit findings that are not fixed: see `docs/evidence/audit-findings.md`.
