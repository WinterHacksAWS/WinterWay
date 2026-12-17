# Decision log

Master PRD 3.0 is authoritative. This records how we read it where the text left
a choice. Changing one means changing its test.

| # | PRD | Reading used | Why |
|---|---|---|---|
| 1 | §8.5 | During the stay search, HIGH plus missing data counts as a known failure and the search continues. Missing data alone stops it. | Same precedence as JRM in §8.4 and the verdict order in §8.2. |
| 2 | §8.2, §8.5 | An unresolved vehicle restriction gives `INSUFFICIENT_DATA`, but `complete` stays true. `complete` describes model inputs only. | §8.2 lists coverage and restrictions as separate fields. |
| 3 | §9.1 | Official OPEN evidence confirmed 12 or more hours ago no longer verifies access. | §9.1 requires timely evidence and states 12 hours only for closures. The age is still measured from the context's reference time, which PRD §3.1 does not allow for LIVE. To fix before any LIVE context exists. |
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
| 18 Dec 2026 | Forecast freshness. FRESH up to and including 7 hours after the last good fetch, and up to and including 18 hours after the model run started. STALE beyond either. Fetch every 3 hours. | `backend/domain/freshness.py`. Not connected yet: snapshots do not record these times, so no forecast may be called FRESH. GFS runs every 6 hours and became available 5.3 to 6 hours after starting when checked. |
| 18 Dec 2026 | Closure expiry. An active closure restricts. Once it has ended, access is `UNKNOWN` unless official evidence confirms the road is open. Never infer reopening from expiry. | `backend/domain/access.py`. An opening counts only if it was confirmed after the closure was. An ended closure stays visible in the result. |

Measured for the route decision, both from the same Shimla start to Dhalli: 7.29 km
by the city road and 20.77 km by the NH-5 bypass, so the bypass is 13.48 km
longer. Evidence: `docs/evidence/m2-bypass.json`. An earlier version of this page
said 12.43 km, which compared two different starting points.

## Ownership

Decided by the Project Owner on 17 December 2026.

| Responsibility | Owner |
|---|---|
| Approving numeric C1 exposure thresholds (§7.1) | Project Owner |
| The shared `ww.v1` API contract (§0.1) | Project Owner |

Owning the approval does not approve any value. No C1 threshold is approved yet.

## Open

- Numeric C1 thresholds, with rationale and boundary tests, for approval (§7.1).
- Map tile provider (§4.1).
