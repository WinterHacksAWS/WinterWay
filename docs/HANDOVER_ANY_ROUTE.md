# Handover: trips between any two places (E6, "Any Route")

Written 20 December 2026 for a teammate who has AWS access and will carry on from here.
Read this first, then [HANDOVER_ANY_ROUTE_PROMPT](HANDOVER_ANY_ROUTE_PROMPT.md), which is a ready prompt for Claude Code.

## 1. What this feature is, in one minute

WinterWay used to work for one road only: Shimla to Narkanda on NH-5. Owner exception **E6** adds trips between **any two
places in Himachal Pradesh** (2 to 1,000 km one way since the owner raised it from 150 km on 20 December 2026, see
[decisions](decisions.md)), worked out by the **same engine** at the same 28 km/h, with the same
rules. The stored Shimla–Narkanda trip must give **exactly the same answers as before**.

| Where it is described | What |
|---|---|
| [ANY_ROUTE_PRD](ANY_ROUTE_PRD.md) | What and why. Section 9 contract, 10 refusals, 11 privacy and limits, 12 the owner's 12 decisions (AD-1 to AD-12), 14 tests AT-01 to AT-22 |
| [ANY_ROUTE_PLAN](ANY_ROUTE_PLAN.md) | How. AP-01 to AP-23, section 8 is the release order, section 10 the known answers |
| [evidence/any-route-run-log](evidence/any-route-run-log.md) | Every decision taken while building (rows 1 to 67) and the checks after each group |
| [evidence/any-route-final-report](evidence/any-route-final-report.md) | Results of every check, with commands |

**Status in one line: built and tested on one Windows computer. Not deployed. Its own gate `any_route_public` is closed.**

## 2. What was built

| Part | What | Main files |
|---|---|---|
| Area data | The Himachal road network (OpenStreetMap, Geofabrik files of 18 Dec 2026), Copernicus heights, places, built into one versioned folder `data/areas/himachal-r1-40d3447468bb` (22 MB). A second build gives the same bytes | `scripts/fetch_area.py`, `area_roads.py`, `area_network.py`, `area_terrain.py`, `area_places.py`, `build_area.py`, `backend/io/area_asset.py` |
| Road search | Finds the road between two places on mapped main roads only, in allowed directions, the same way every time. Offers a lower road when the quickest climbs over 3,000 m | `backend/domain/road_search.py`, `backend/io/area_route.py` |
| API | `POST /v1/routes`, `POST /v1/context` (with `route_key`), `POST /v1/assess` with `route_key`. Five new error codes. Everything optional in the contract | `backend/api/area_context.py`, `handler.py`, `boundary.py`, `gates.py`, `contracts/ww.v1.schema.json` |
| Area forecast | A scheduled job fetches the forecast for 360 points (batches of 50, under 600 calls a minute), publishes it all or nothing, keeps the old one on failure | `backend/io/area_snapshot.py`, `backend/jobs/area_ingest.py`, `area_handler.py` |
| Official notices | A notice applies to area roads through the OSM ways it names (AT-16). A notice that names none is refused when an area exists | `backend/io/records.py`, `scripts/publish_records.py` |
| AWS template | New function `AreaForecastFn`, its own roles, log group, failure alarms, a schedule that is **DISABLED** by default, own limit `AnyRouteRateLimit` (1 a second, bursts of 3), new routes and their preflights. Nothing that exists was changed (a test compares every old resource with the template of `de0fdc8`) | `infra/template.yaml`, `backend/api/lambda_entry.py`, `scripts/build_lambda.py` |
| Website | Type to choose a place (from the second letter, our own list, nothing sent while typing), or tap on a map. Shows the road found, both roads when there are two, the notice over 3,000 m, how the way back differs, tunnels, height notes | `frontend/src/useTrip.ts`, `PlaceField.tsx`, `PickMap.tsx`, `RouteSummary.tsx`, `PlanFields.tsx`, `places.ts`, `Problem.tsx`, `Compare.tsx`, `Stretch.tsx`, `Reading.tsx` |
| Tests | Safety net first (`tests/test_pilot_unchanged.py` records the Shimla–Narkanda answers before any change), then a tiny made-up area (`tests/make_tiny_area.py`) with an **invented** forecast that lives only in `tests/` or a temporary folder | `tests/test_area_*.py`, `tests/test_road_search.py`, `frontend/test/places.test.tsx`, `frontend/e2e/any-route.spec.ts` |

### How a trip flows

1. Website loads `GET /v1/context`. `capabilities.any_route` appears **only when the gate is open** (or in the local preview).
2. Two places chosen. If both are stored towns (a point within 300 m of one counts), today's stored road and requests are used.
3. Otherwise `POST /v1/routes` (positions in the body, never logged) returns one or two `RouteOption`s with a `route_key`
   `<area version>:<start node>:<end node>:<a|b>`.
4. `POST /v1/context` with the key returns the area context. `POST /v1/assess` with `route_key` returns the trip.
5. A key from an older area version gives `409 CONTEXT_CHANGED`; the website finds the road again once.

## 3. Rules to keep (do not break these)

- The release gate `any_route_public` in `config/release_gates.json` stays **closed**. **Only the owner opens it**, at step 6 of release.
- Nothing is used on AWS before the current version is submitted and the owner says so (AD-2).
- Chosen places are never logged, stored on the server or put in a URL. The stretch link holds only the stretch ID.
- Missing data is UNKNOWN, never low. Exposure and official access stay separate. Never claim black ice or safety.
- No invented data in `data/` or `frontend/public/`. Invented forecasts only in `tests/` or temporary folders.
- Do not change the owner's 12 decisions, `docs/WinterWay_Master_Project_Context_PRD.md`, or `config/approved_rulesets.json`.
- Do not edit CLAUDE.md. The proposed section 8 text is in [claude-md-section-8-proposal](evidence/claude-md-section-8-proposal.md) for the owner to approve.
- Commits in this repository carry **no** `Co-Authored-By` trailer.
- Region `ap-southeast-2` only. The account runs at most 10 functions at once, so never load-test the live site.

## 4. Results on the final code (20 December 2026, Windows, Python 3.13.5, Edge)

| Check | Result |
|---|---|
| `python -m pytest` | **2,357 passed, 1 skipped** (raw terrain tiles not on this computer) |
| `python -m scripts.check_package` | Passed, 51 files |
| `npm test` (in `frontend/`) | 19 node tests and **112 unit tests passed** |
| `npm run test:e2e` | 84 passed, 2 skipped (screenshots), **2 failed**: `site.spec.ts` "road notices list the trip's own notices…", desktop and phone. It failed before this work too. `origin/main` commit `39d79a2` says it fixes it; confirm after rebasing |
| Fog camera suite | 22 passed |
| `sam validate --lint` | Valid |
| Local `sam build` | Succeeded. The three bundles pass `build_lambda --check-built` and the artifact tests |
| New browser tests (`frontend/e2e/any-route.spec.ts`) | 22 passed (11 tests, desktop and phone sizes) |

AT-01 to AT-22 are marked in [CHECKS_AND_AUDITS section 11](CHECKS_AND_AUDITS.md#11-trips-between-any-two-places-e6). All 22 pass automatically.
Not run, because they need a person or AWS: a real phone (AT-03), a screen reader (AT-18), AWS logs (AT-19 on AWS),
the AWS forecast fetch (AT-14 on AWS).

### Speed and size (this computer, not Lambda; [area-performance](evidence/area-performance.md))

| Target (PRD 11) | Limit | Measured here, Mandi to Parwanoo 149.6 km |
|---|---|---|
| Find a road, server in use | 3 s | 0.17 s |
| Find a road, first request after a quiet hour | 12 s | **3.9 s in a new process. The tightest target: measure it on AWS** |
| Trip result for a 150 km road | 3 s | 0.42 s |
| Trip result, compressed | 100 KB | 36 KB |
| Memory | 1,024 MB | 326 MB |
| Bundle | 250 MB | about 25 MB |

## 5. Things you must know before touching anything

1. **`origin/main` has moved on.** This work was built on `de0fdc8`. `origin/main` is at `39d79a2` (audit clean-up of styles, fonts, docs; fixes the road-notices browser test). Six files overlap and will conflict when you rebase:
   `docs/CHECKS_AND_AUDITS.md`, `docs/NEXT_STEPS.md`, `frontend/src/Compare.tsx`, `frontend/src/Reading.tsx`, `frontend/src/Stretch.tsx`, `frontend/src/main.tsx`.
   Upstream deleted `frontend/src/brand.css` and trimmed `layout.css`. After the rebase, **rebuild and re-run the whole browser suite** and look at the picker and result pages by eye: my `places.css` uses the existing colour variables and may need small fixes.
2. **Local SAM build needs Python 3.13 first on the PATH**, or it fails with "Binary validation failed" and **empties `.aws-sam/build`**:
   `export PATH="$PWD/.venv/Scripts:$PATH"` (bash) before `sam build`. Run `python -m scripts.build_lambda` first.
3. **The Windows path-length limit** bit the Lambda cache once: area forecast folders in `/tmp` have short names on purpose. Keep them short.
4. `data/areas` is committed (22 MB). **Every new area version stays in git for good**, so commit only finished versions. Only one version is kept in the folder.
5. If `config/areas.json` changes, **the area must be rebuilt**. The server refuses an area built with other settings (`AREA_UNAVAILABLE`) and the website then doesn't offer other roads. This is on purpose.
6. A real notice for Shimla–Narkanda now needs `osm_way_ids` as well as stretch IDs to be published while `data/areas` exists, and the ways must be on a road of the area.
7. `AnyRouteRateLimit=0` stops new road searches and new area contexts at once. A trip already open in a browser tab can still be worked out until the **gate is closed**, which needs a redeploy.
8. The browser-test area forecast is invented but carries the real model name; it is only ever in a temporary folder. Never record or screenshot the `area` test scenario as evidence.

## 6. Open questions for the owner

| # | Question | Where |
|---|---|---|
| 1 | Approve the CLAUDE.md section 8 text | [claude-md-section-8-proposal](evidence/claude-md-section-8-proposal.md) |
| 2 | `ErrorResponse.allowed_values` carries the nearest road point for `NO_ROAD_NEARBY`. PRD section 9 adds only the codes. Is that use of the field accepted? | run log row 6 and 60 |
| 3 | Show the height note and the tunnel note on the stored road too, once the gate opens? Now they appear on found roads only, so today's pages stay exactly as they are | run log row 53 |
| 4 | Home page and About text still describe one road. They change only when the gate opens | run log row 40 |
| 5 | AD-13 is still open: the decision to switch the area forecast schedule on (about 360 points every 3 hours, inside the free limit while the project is non-commercial) | PRD 12 |
| 6 | Uttarakhand is the next area. Both states need about 7,000 forecast calls a day, close to the free limit | PLAN, "Later" |

## 7. What is left, in order

Each item says who does it. **Every AWS step needs the owner's own yes, per step.**

### A. Before anything else (the owner or you)

1. **Commit and push.** Four commits are prepared: [PENDING_COMMANDS](evidence/PENDING_COMMANDS.md). They must be rebased onto `origin/main` first (section 5.1). The model that built this was not allowed to run `git commit` or `git push`.
2. After the rebase: `python -m pytest`, `python -m scripts.check_package`, `cd frontend && npm test && npm run test:e2e`, `npx playwright test --config playwright.fog.config.ts`. Compare with section 4. The road-notices failure should be gone.
3. Check GitHub CI is green. CI runs on Linux; nothing here was run on Linux. Likely places to look if it fails: path separators in `tests/test_lambda_artifact.py` (it skips unless a `sam build` output exists), Linux wheels for `osmium` (offline tool only), file mode or line endings of the committed area files (`.gitattributes` keeps them as they are).

### B. People who must look (cannot be done by a program)

4. **A person who knows the roads** signs off the 24 known trips in [area-himachal-roads](evidence/area-himachal-roads.md) (AP-08). The automatic part passes (all within 5% of the plan, except Solan to Shimla, which is 15% and 9% shorter, explained there).
5. **A real phone**, then **a screen reader** (VoiceOver or TalkBack): plan a trip on another road with the local preview (AT-03, AT-18).
6. **Optional, no AWS needed:** run the speed measurement in the AWS Python 3.13 container (Docker Desktop must be running and the image `public.ecr.aws/lambda/python:3.13` downloaded; the earlier run did not have it). The command is in [area-performance](evidence/area-performance.md).

### C. The release (AP-22). Follow PLAN section 8. Each step needs the owner's yes.

Before the first step: the current version is submitted, the owner confirms judging is over or accepts the risk, and the current commit is tagged.

| Step | Do | Check before going on |
|---|---|---|
| 1 | Deploy the new template with `AnyRouteRateLimit` left at 1 and `AreaScheduleState=DISABLED` | The change set only **adds** resources: the new function, roles, log group, filters, alarms, schedule, routes and the second read policy. The old stack's functions, roles and schedule must show no replacement. Shimla–Narkanda works on the live site and its schedule is still on |
| 2 | Run `AreaForecastFn` once by hand | `PUBLISHED`. The five-point forecast is untouched. An item `AREA#himachal#POINTER` and objects under `areas/himachal/...` appear |
| 3 | Measure on AWS | PRD 11 targets. The first road search after a quiet hour must be under 12 s (function limit 15 s). If it is not, raise memory or trim the area load; do not change a limit |
| 4 | Switch on the area schedule (`AreaScheduleState=ENABLED`) | Three runs in a row succeed. Both alarms OK |
| 5 | Deploy the website | It still shows today's planner, because the gate is closed |
| 6 | The owner opens `any_route_public` and deploy | AT-01 to AT-22 by hand on the live site |

**Every deployment must pass** `ScheduleState=ENABLED`, `AllowedOrigins` and `AlarmTopicArn` (and from step 4 `AreaScheduleState=ENABLED`). A value left out goes back to its default: a schedule stops, the website loses its access, or the alarms tell nobody. How the last deployment was done and with which values: [aws-deploy-2026-12-20](evidence/aws-deploy-2026-12-20.md) (look there, never copy values from here).

**To undo:** `AnyRouteRateLimit=0` stops the new routes at once, then close the gate or deploy the tagged commit. The stored trip keeps working in each case.

### D. After the release (AP-23)

7. Update `README.md`, `docs/API_REFERENCE.md`, `docs/NEXT_STEPS.md` to say what is live, with proof. Change the home page and About text. Update CHECKS section 11 with the live results.
8. Use AWS access to check what could not be checked locally: access log has no body or query (AT-19 on AWS), the Lambda area cache folder is pruned to the active version, `/tmp` use, cold start numbers, alarm for a missing area forecast.

## 8. Where to look when something breaks

| Symptom | Look at |
|---|---|
| Every other-road request gives `AREA_UNAVAILABLE` | Gate closed (expected). Else: `data/areas/current.json` pins a manifest; a changed byte or a `config/areas.json` that differs from the manifest's `settings` refuses the area. Rebuild with `python -m scripts.build_area` |
| `WEATHER_UNAVAILABLE` on an area trip | No area forecast published yet, or the pointer's model or folder doesn't match. Local: `tests/area_testing.py` publishes an invented one. AWS: the `AREA#himachal#POINTER` item and `areas/himachal/` objects |
| `CONTEXT_CHANGED` loops | A new area version or forecast while the key is old. The website retries once, then shows the message |
| `ROUTE_UNAVAILABLE` on an area trip | The notice set holds a notice with no usable `osm_way_ids` (by design), or unreadable road data |
| Lambda artifact tests fail or skip | `python -m scripts.build_lambda`, then `sam build` with Python 3.13 first on the PATH |
| Browser tests hang on first run | `npm run build` first; the e2e servers need `PYTHON=<path to .venv python>` |
| Map picker tiles missing in tests | The tests block outside services on purpose; "Map background unavailable" is the expected fallback text |

## 9. Evidence and files you will want

- Plan and decisions: `docs/ANY_ROUTE_PRD.md`, `docs/ANY_ROUTE_PLAN.md`, `docs/decisions.md` (E6), `docs/evidence/any-route-run-log.md`
- Road checks: `docs/evidence/area-himachal-roads.md`, `area-himachal-points.md`
- Speed: `docs/evidence/area-performance.md`, `area-local-measurements-windows.json`
- Checks: `docs/CHECKS_AND_AUDITS.md` section 11, `docs/evidence/any-route-final-report.md`
- Scripts for the area: `scripts/README.md` ("Areas for trips between any two places")
- Run locally: `python -m scripts.local_api` and `cd frontend && npm run dev`. The preview skips the gates and offers other roads when `data/areas` exists. A trip result needs an area forecast, which only the scheduled function fetches, so locally the result is `WEATHER_UNAVAILABLE` unless you use the invented one from `tests/area_testing.py` in a temporary folder.
