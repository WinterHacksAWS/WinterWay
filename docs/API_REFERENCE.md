# API reference (`ww.v1`)

The contract is [`contracts/ww.v1.schema.json`](../contracts/ww.v1.schema.json);
TypeScript types are generated into `frontend/src/contract/ww.v1.ts`. This page
summarises it and states what is implemented.

## Implementation status

> **20 December 2026.** Since this page was written the API is deployed and the public gate is open
> (decisions E4 and E5, proof: [aws-deploy-2026-12-20](evidence/aws-deploy-2026-12-20.md)). The section
> [Trips on other roads (E6)](#trips-on-other-roads-e6-not-live) describes operations that exist only on the
> branch `ww/any-route` and are **not live**.

`backend/api/handler.py` answers the HTTP operations without a web framework. Two things use it:

- `scripts/local_api.py` serves it on your computer with FastAPI.
- `backend/api/lambda_entry.py` serves it on AWS Lambda, behind the HTTP API in
  `infra/template.yaml`. It is tested with stand-ins for AWS. **Nothing is deployed.**

| Command | Serves |
|---|---|
| `python -m scripts.local_api` | Preview for frontend work at `http://127.0.0.1:8000`: the stored LIVE data without the release gate, to this computer only. Any other client or host name gets 403. Not in the shipped package |
| `python -m scripts.local_api --public` | Exactly what the public API would answer, gate included |

Neither fetches a forecast. Once the stored one is over, every departure is
refused until a new one is stored.

| Operation | Python entry point | Status |
|---|---|---|
| `GET /v1/context?mode=LIVE\|HISTORICAL_REPLAY` | `backend.api.context.context_public(data_dir, mode, preset=None)` | Built, served locally |
| `POST /v1/assess` | `backend.api.boundary.assess_public(request, context, now=None)`, with the context from `backend.api.context.load_public` | Built, served locally |
| `POST /v1/outlook` | `backend.domain.outlook.day_outlook` (internal) | Request type only; response unapproved (R05 deferred) |
| `POST /v1/matrix` | — | Request type only; not built (A01) |

**Today every public call is refused** with `503 RULES_NOT_PUBLISHABLE`: the
packaged rules are the rule-free `EXPOSURE_NOT_ASSESSED` release and the
release gate (`config/release_gates.json`) is closed. Its condition, a website that
shows the disclosure prominently and is tested, is met by the browser tests.
Opening it is the owner's decision; see [NEXT_STEPS](NEXT_STEPS.md#step-4-open-the-release-gate).
Replay is refused with `REPLAY_UNAVAILABLE` even when
the gate is open, because no replay is accepted. The private path
`load_context` is used by tests, `scripts/live_trip.py` and the local preview.

## `GET /v1/context`

Returns `ContextResponse`: `context_id` (content-derived), versions of route,
terrain, mapping, ruleset, evidence and snapshot, provider and model, data
window (`data_start_utc`, `data_end_utc`, `local_dates`, `gap_flags`),
waypoints, the 40 segments with geometry, the five weather points,
`live_pipeline_health` (the real status from the Lambda
API in LIVE; always `UNAVAILABLE` from the local API, which has no pipeline),
`historical_manifest` (replay only), `capabilities` (matrix and outlook both
false), and `exposure_assessment` with `exposure_notice`.

## `POST /v1/assess`

Request (`AssessRequest`), required fields:

```json
{
  "schema_version": "ww.v1",
  "context_id": "ctx_…",
  "mode": "LIVE",
  "origin_waypoint_id": "SHIMLA",
  "destination_waypoint_id": "NARKANDA",
  "travel_date_local": "2026-12-19",
  "departure_time_local": "09:30",
  "timezone": "Asia/Kolkata",
  "stay_minutes": 120,
  "vehicle_class": "UNSPECIFIED",
  "selected_delay_min": 0
}
```

Optional: `minimum_stay_minutes`, `replay_preset_id` (refused in LIVE).
`stay_minutes` is 0–240; `selected_delay_min` is 0, 30 or 60;
`vehicle_class` only `UNSPECIFIED`. A departure before the server's clock, or
outside the data window, is refused.

Response (`AssessResponse`): status and verdict fields, normalised inputs,
`outbound` and `return` legs with every traversal (entry, passage, exit,
exposure tier, access, evidence quality, restrictions, trace ID), arrival and
home times, segment pairs, warnings, missing inputs, official records and
blocking IDs, traces, source limitations, and the E2 fields below.

### When exposure is not assessed (E2)

`exposure_assessment` is `EXPOSURE_NOT_ASSESSED` and the schema enforces:

- `status` is `NOT_ADVISABLE_OFFICIAL` (verified official block) or
  `INSUFFICIENT_DATA`; `model_pass` and `complete` are false;
- every traversal, pair and trace is `UNKNOWN`;
- `distance_by_tier_m`, `new_high_on_return_m`, `unknown_pair_m`, `jrm`,
  `overrun_result`, `adjustment` are **null** (never zero), `delay_cases` and
  `contiguous_ranges` are empty, and all eight are listed in
  `withheld_fields`;
- `exposure_notice` is non-empty and must be shown prominently by any client;
- warnings include `EXPOSURE_NOT_ASSESSED`, separate from `ACCESS_UNVERIFIED`.

Full example: [`tests/fixtures/two_segment.not_assessed.response.json`](../tests/fixtures/two_segment.not_assessed.response.json).
A real one: [`docs/evidence/m3-genuine-live-trip.response.json`](evidence/m3-genuine-live-trip.response.json).

## Errors (`ErrorResponse`)

Fields: `code`, `message`, `field`, `allowed_values`, `correlation_id`.

| Code | HTTP | When |
|---|---|---|
| `VALIDATION_ERROR` | 400 | Malformed request, unsupported mode or replay, past or out-of-coverage departure, numbers too large |
| `SIMULATION_NOT_ALLOWED` | 400 | A replay preset in LIVE |
| `CONTEXT_CHANGED` | 409 | The request's `context_id` is not the current one |
| `RULES_NOT_PUBLISHABLE` | 503 | Rules not approved, or the not-assessed release while the gate is closed |
| `ROUTE_UNAVAILABLE` | 503 | Road data or official notices unreadable |
| `TERRAIN_UNAVAILABLE` | 503 | Terrain unreadable |
| `WEATHER_UNAVAILABLE` | 503 | No usable live weather |
| `REPLAY_UNAVAILABLE` | 503 | No accepted replay, or unusable replay weather |

`ww.v1` has no code for an unknown path (404), a wrong method (405) or an
unexpected failure (500). Those bodies hold only `message` and
`correlation_id`, so a client must not assume a `code`. The details of a 500
are logged under its `correlation_id` and never sent. Adding a code is a
contract change for the owner.

## Trips on other roads (E6, not live)

Built on the branch `ww/any-route`, uncommitted on 20 December 2026. Spec: [ANY_ROUTE_PRD](ANY_ROUTE_PRD.md)
section 9. Nothing of it is deployed. It has its own gate, `any_route_public` in `config/release_gates.json`,
which is **closed**: with it closed, both new operations answer `503 AREA_UNAVAILABLE`, `GET /v1/context`
has no `capabilities.any_route`, and the website shows today's planner. The local preview
(`python -m scripts.local_api`) skips the gates, as it does for the stored road, and offers the feature
when `data/areas` holds a built area.

| Operation | Python entry point | Status |
|---|---|---|
| `POST /v1/routes` | `backend.api.area_context.routes_public` | Built and tested; not live |
| `POST /v1/context` | `backend.api.area_context.load_area_public` | Built and tested; not live |
| `POST /v1/assess` with `route_key` | as above, with the area context | Built and tested; not live |

**`POST /v1/routes`** (`RoutesRequest`): `schema_version`, `mode` (`LIVE` only), `origin` and `destination`,
each `{"lon": …, "lat": …}`. The answer (`RoutesResponse`) has the area's ID and version, a `RoutePlacement` for
each end (where it meets the road, how far away, the nearest named place, whether that is over 500 m), and one
or two `RouteOption`s. Each option has a `route_key`, its length, roads, highest point and where it is,
passes, tunnel length, how far the way back differs, the high-road notice (over 3,000 m), whether it is
selected, and its line. When a road climbs over 3,000 m and a lower one exists, both are offered and the lower
one is selected. The positions sent are used to answer and then forgotten: they are not logged or stored,
and no error message repeats them.

**`POST /v1/context`** (`AreaContextRequest`): `schema_version`, `mode`, `route_key`. A replay answers
`503 REPLAY_UNAVAILABLE`: there is no replay for other roads. The answer is a
`ContextResponse` for that road, with `route_summary` (`RouteSummary`), its stretches, waypoints and weather points.
Its `context_id` changes with the road, the area version and the area forecast.

**`POST /v1/assess`** takes an optional `route_key`. With it, the trip is worked out on that road by the same
engine and rules as the stored road, at the same 28 km/h, shown beside the times. Without it, the answer
for Shimla–Narkanda is exactly as before (`tests/test_pilot_unchanged.py`).

New error codes:

| Code | HTTP | When |
|---|---|---|
| `OUTSIDE_AREA` | 422 | A chosen place is outside the area's outline |
| `NO_ROAD_NEARBY` | 422 | A chosen place is over 2 km from a main road. The message offers the nearest road |
| `NO_ROUTE_FOUND` | 422 | No road joins the two places within the area |
| `TRIP_LENGTH_UNSUPPORTED` | 422 | The road is under 2 km or over 1,000 km one way (AD-4, raised by the owner on 20 December 2026 so every trip in Himachal Pradesh works; the longest found is Chitkul to Bharmour, 612 km). The message gives its length |
| `AREA_UNAVAILABLE` | 503 | The gate is closed, or the area data is missing or damaged. The stored trip still works |

A `route_key` from an older area version gives `409 CONTEXT_CHANGED`, and so does a trip whose `context_id`
is no longer current, as today. The website then finds the road again, once.

Limits (PRD section 11, measured on one computer in [area-performance](evidence/area-performance.md)):
road searches 1 a second in bursts of 3 (`AnyRouteRateLimit`; 0 switches off only this feature's two new
operations); a trip
result for a 150 km road in 3 s and under 100 KB compressed (measured: 0.4 s and 36 KB).

`AnyRouteRateLimit=0` stops new road searches and new area contexts at once. A trip already open in a browser tab can still be worked out again (`POST /v1/assess` with its `route_key`) until the gate is closed, so close `any_route_public` too.

## Differences on AWS

By design and tested locally, not yet seen on AWS:

- Each answer also carries `X-Correlation-Id` and `Cache-Control: no-store`.
- API Gateway itself answers paths and methods it doesn't know, so `GET /v1/assess` gives 404, not 405.
- A browser on another address is allowed only if it is listed in the `AllowedOrigins` parameter.
- The live forecast comes only from S3. With no forecast stored there, LIVE answers
  `503 WEATHER_UNAVAILABLE`, but only once the gate is open. Before that it is `RULES_NOT_PUBLISHABLE`.
- Requests are limited to 10 a second, with bursts of 20.
- A trip answer is about 223 KB. Neither the function nor the template compresses it.
