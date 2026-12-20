# Plan: build trips between any two places

For the developer who builds this, and their coding LLM. What to build and why: [ANY_ROUTE_PRD](ANY_ROUTE_PRD.md).

**Approved by the project owner on 20 December 2026. Nothing here is built yet.** Written for `main` at `d452bfa`.

IDs: AR = requirement, AT = acceptance test, AD = owner decision (all in the PRD), AP = task (here).
"Owner" always means the project owner, not the developer.

## 0. Start here

**You need** Git, Python 3.13 or newer, Node 24 or newer, a coding LLM, about 5 GB of free space, and permission to push to the GitHub repository.
You need no AWS access and no keys. Only stage 6 touches AWS, and the owner does that with you.

**1. Get the code and make the branch:**

```text
git clone https://github.com/WinterHacksAWS/WinterWay.git
cd WinterWay
git switch --no-track -c ww/any-route origin/main
```

**2. Put this file and `ANY_ROUTE_PRD.md` into the `docs` folder.**

**3. Start your LLM in the `WinterWay` folder.** With Claude Code, use `claude --agent orchestrator --effort high`, because the repository has ready-made roles for it. Any other coding LLM works too: it does the roles in this plan itself, one task at a time.

**4. Paste the first prompt:**

```text
You are adding a feature to WinterWay: a round trip between any two places in Himachal Pradesh, chosen by typing a name or clicking a map.

Read completely, in this order:
1. docs/ANY_ROUTE_PLAN.md: your tasks and rules. For this feature it replaces docs/NEXT_STEPS.md.
2. docs/ANY_ROUTE_PRD.md: what to build.
3. CLAUDE.md and docs/decisions.md: the project's rules.

The project owner has approved this feature and the 12 decisions in section 12 of the PRD. The feature freeze doesn't apply to it on the branch ww/any-route.

Do stage 1 only:
1. Set the project up as "Set up" in docs/CHECKS_AND_AUDITS.md describes.
2. Run checks 1.1 to 1.4 of that file and show me the results. Change nothing before that.
3. Do AP-01, then AP-02.

Rules:
- Work only on the branch ww/any-route. Don't commit, push or merge.
- No AWS action, no real forecast fetch, no schedule, no release gate.
- Never invent a road, a height, weather, a closure or a test result.
- If something needs the project owner, stop and write the question, so I can send it.

When stage 1 is done, stop. Show me the changed files, the full test results, what you couldn't check, and the commit command.
```

**5. Look at the result and commit it yourself.** Then paste this for each next stage, up to stage 5, with the right numbers:

```text
Stage 1 of docs/ANY_ROUTE_PLAN.md is committed. Read that plan, docs/ANY_ROUTE_PRD.md and .claude/ledger.md again.
Do stage 2 only: its AP tasks, one at a time, in the order the plan allows, each with its tests.
Follow section 2 of the plan. At the end, run checks 1.1 to 1.4 of docs/CHECKS_AND_AUDITS.md.
Then stop. Show me the changed files, the full test results, what you couldn't check, and the commit command.
```

**6. After stage 5, paste this into a new chat,** so that the check isn't done by the chat that wrote the code:

```text
Review the branch ww/any-route against main. Don't change any file.
Compare it with docs/ANY_ROUTE_PRD.md and with sections 2 and 7 of docs/ANY_ROUTE_PLAN.md.
List every missing requirement, every broken rule, and every test that was skipped, weakened or deleted. Give the file and line for each.
Start with anything that changes the Shimla–Narkanda trip, stores or logs a chosen place, or makes missing data look like good news.
```

Stage 6 needs the owner for every step.

## 1. Read this first

- **Some status texts are out of date.** `README.md`, `docs/NEXT_STEPS.md` and section 8 of `CLAUDE.md` say nothing is deployed and the public gate is closed. That is wrong since 20 December: the site is live, the gate is open (E5) and the forecast runs every 3 hours. Trust `docs/decisions.md` (E4, E5) and `docs/evidence/aws-deploy-2026-12-20.md`.
- **Real people can use the live site.** This work must not change what it shows until the owner releases it.
- **The stored forecast ends on 20 December, 20:30 IST.** After that, the website on your computer has no day to offer. The automatic tests still work, because they fix the clock. To look at the site by hand, ask the owner for a new forecast.
- The master PRD is frozen. Don't edit it. E6 and the new PRD come on top of it.

## 2. Rules

**The owner's 12 decisions already allow:** the contract additions in PRD section 9, `config/areas.json` with the decided limits, a new closed gate, the downloads and the `osmium` package of AD-10, and new files in `data/areas/`.

**Send the owner a question, and wait, before:**

- any other change to `config/`, `contracts/`, `data/` or `CLAUDE.md`, or any other dependency or download
- changing a limit or a text that the owner decided
- any AWS action, any real forecast fetch, any schedule, any gate
- merging into `main`

**Always:**

- Exposure stays `UNKNOWN` (D1). Missing data stays missing. Official access stays separate.
- Invented roads, weather and heights exist only in `tests/`, marked as fixtures. They never go into `data/`.
- Runtime code in `backend/` uses the Python standard library and `jsonschema` only. Map and terrain libraries stay in `scripts/`.
- Chosen places never go into a log, a web address or storage on the server.
- If a test fails, fix the cause. Don't weaken the test.
- Don't write "done", "tested" or "deployed" without the command and its output.
- The LLM never commits or pushes. The developer does, on `ww/any-route`, without AI co-author lines.
- Merge only through a pull request, with all GitHub checks passed and the owner's yes.

## 3. How it fits together

```mermaid
flowchart LR
  subgraph offline["Once, on our computer"]
    O["Road files"] --> B["scripts/build_area.py"]
    T["Terrain tiles"] --> B
    B --> A["data/areas"]
  end
  subgraph schedule["Every 3 hours"]
    W["Open-Meteo"] --> F["Area forecast"]
  end
  P["Two places"] --> R["Find the road"]
  A --> R
  R --> C["Context"]
  F --> C
  C --> E["Today's engine"]
  E --> S["Result"]
```

**The main idea:** today's code turns stored files into `RouteAsset`, `WeatherMapping` and `TerrainAsset`, and the engine only sees those. The new code makes the same three objects from the area data. The engine in `backend/domain/` then needs no change.

| Piece | Decision |
|---|---|
| Cells | Every road is cut into pieces of about 250 m. Cut at map points where there are any. Where two map points are farther apart, cut the mapped line between them. Height and the 72 horizon angles are stored for the middle of each piece, offline. A trip is made of whole cells, so nothing is measured or guessed while planning |
| Stretches | Cells are joined into stretches of 1 to 2 km. Boundaries fall on the two ends, the labelled places and the ends of tunnels over 1 km. A shorter tunnel stays inside its stretch and is counted in `tunnel_m` |
| Route key | `<area version>:<start>:<end>:<choice>`, for example `himachal-r1-0123456789ab:18234:20911:a`. Start and end are cut point numbers of that area version, because not every cut point has an OSM number. It fits the contract's `Id` pattern. The server finds the road again from it |
| Choices | `a` is the quickest road by type. `b` is the quickest one that stays under the height limit, offered only if `a` goes above it |
| Area version | Made from the content of the files, like today's road version |
| Forecast | Stored apart from the five-point forecast: prefix `areas/`, items `AREA#<id>#POINTER` and `AREA#<id>#ATTEMPT`. Today's `live/`, `LIVE#POINTER` and `LIVE#ATTEMPT` are never touched |
| Gate | `any_route_public` in `config/release_gates.json`, closed. While it is closed, the context doesn't mention `capabilities.any_route`, so the website shows today's planner. When it is open, that field names the area, its version and its limits, so the website loads the right place list |

**Files of an area**, in `data/areas/<area version>/`, with `data/areas/current.json` naming the active one:

| File | Holds |
|---|---|
| `manifest.json` | Format `ww.area.v1`, sources with date, checksum and licence, settings, counts, checks, checksums |
| `network.json.gz` | Nodes, road pieces, direction, type, road name, shape, length in mm, OSM way and node IDs |
| `terrain.bin` | For each cell: height, height error, quality codes and 72 angles, as whole numbers |
| `points.json` | Forecast points, and the nearest one for each cell |
| `places.json` | Towns, villages and passes with all their spellings |
| `coverage.json` | The shape of the supported roads, for shading the map. It is made from the roads, not from the state border |

Copies of `places.json` and `coverage.json` for the browser go to `frontend/public/areas/<area version>/`.

## 4. Stages

| Stage | Result | Show the owner |
|---|---|---|
| 1. Safety net | Today's trip is locked by tests | Branch and baseline |
| 2. Area data | Himachal Pradesh roads, terrain and places on disk | The 20 known trips |
| 3. Find and calculate | The local API answers for any two places | Contract change |
| 4. Forecast | Area ingestion and AWS files, tested with stand-ins | Template change |
| 5. Website | Choose by name or on the map, full result | Try it on a phone |
| 6. Release | Measured, reviewed, then deployed step by step | A yes for each step |

Stages 2 to 5 can overlap. The small test area from AP-03 lets everyone work before the real data exists.

| These can run at the same time | Because |
|---|---|
| AP-04 to AP-07 with AP-09 and AP-10 | Scripts and backend don't share files |
| AP-14 with AP-12 | `backend/jobs/` and `backend/api/` |
| AP-16 to AP-18 with AP-13 to AP-15 | Website and backend |

## 5. Tasks

Size: S, M or L compared with each other. No hours are given, because nobody has measured them.

### Stage 1: safety net

**AP-01 · Prepare · orchestrator · S · needs: nothing**
- Files: `docs/decisions.md`, `docs/NEXT_STEPS.md`, `docs/CHECKS_AND_AUDITS.md`, `README.md`, `.claude/ledger.md`
- Paste exception E6 from [PRD section 13](ANY_ROUTE_PRD.md#13-exception-e6) into `docs/decisions.md`, word for word. The owner has approved that text.
- Correct the outdated status, link both documents, add AT-01 to AT-22 as a new section of the checks file, and add the AP rows to the ledger. Write the corrected text for `CLAUDE.md` section 8 for the owner to approve.
- Done when: checks 1.1 to 1.4 pass on the new branch, and their output is saved as the baseline.

**AP-02 · Lock today's trip · qa · M · needs: AP-01**
- Files: `tests/test_pilot_unchanged.py`, `tests/fixtures/pilot/`
- Save the context and at least six answers for the stored road, with a fixed clock: both directions, part of the road, short and long stay, a delay, and a trip that runs past the forecast.
- Done when: the tests pass **before** any product change. After that, only the new optional fields may differ. `context_id` may not. (AT-01)

### Stage 2: area data

**AP-03 · File format, loader and a tiny test area · backend · M · needs: AP-02**
- Files: `backend/io/area_asset.py`, `config/areas.json`, `pyproject.toml`, `scripts/check_package.py`, `.gitattributes`, `tests/test_area_asset.py`, `tests/fixtures/tiny_area/`
- First the shared files, so that no later task needs them. `config/areas.json` holds the area, its sources and the limits from the owner's answers. List it under `package-data` in `pyproject.toml` and in `check_package.py`, or the server won't have it. Add `osmium==4.4.0` to the `gis` extra. Mark the new data folders `-text` in `.gitattributes`, as `data/` is today, so Git never changes their bytes.
- The tiny area has about 30 road pieces: a one-way pair, a tunnel, a pass with a lower way round, a loose bit of road, two places with one name, two map points over 1 km apart, and one cell without terrain.
- The loader checks every checksum, and refuses a wrong format, unknown road type or damaged file.
- Done when: the tiny area loads, and each kind of damage is refused by a test. (AT-22)

**AP-04 · Roads · data-ops · L · needs: AP-03**
- Files: `scripts/fetch_area.py`, `scripts/area_roads.py`, `tests/test_area_roads.py`
- Download two dated files from [Geofabrik](https://download.geofabrik.de/asia/india.html) into `data/raw/`: northern zone (226 MB) and central zone (354 MB). The second one covers the Uttarakhand side of the 30 km margin. Store date and checksum.
- Keep roads a car may use, with direction. Join both files by OSM ID. Keep only the part where every place can reach every other **and come back**. In our test that was 96% of the junctions, and every failed trip started or ended outside it.
- Mark each node as inside or outside the area, from the state outline in the data. If the outline isn't closed, stop.
- Done when: the network has about 13,300 km inside Himachal Pradesh, not counting link roads (within 5%, or explained), and the same files give the same output twice. (AT-06, AT-22)

**AP-05 · Terrain · data-ops · L · needs: AP-04**
- Files: `scripts/area_terrain.py`, `scripts/terrain.py`, `tests/test_area_terrain.py`, `tests/test_terrain_reader.py`
- Today's reader opens one tile, and a ray that leaves it becomes a gap. Join neighbouring tiles, so that the 8 km rays cross tile edges.
- Keep today's settings: 5° steps, 30 m to 8,000 m, every 10 m. Expect about an hour of computing.
- Done when: the same method gives exactly the stored values for the Shimla–Narkanda samples, and a cell near a tile edge has no gap. (AT-13)

**AP-06 · Places, passes and forecast points · data-ops · M · needs: AP-04**
- Files: `scripts/area_places.py`, `tests/test_area_places.py`
- Places: names in `name`, `name:en`, `name:hi`, `alt_name` and `old_name`, kind, position, distance to the nearest road, and the nearest town for repeated names.
- Forecast points: one per 0.1° square with a main road, placed on the road at its middle height in that square. Each stretch uses the nearest point to its middle, and the point ID settles a tie, as today. Report how much road is over 300 m above or below its point.
- Done when: Keylong, Keylang, Simla and Narkanda are found, every cell has a point, and the report is in `docs/evidence/`. (AT-02)

**AP-07 · Build the area · data-ops · M · needs: AP-05, AP-06**
- Files: `scripts/build_area.py`, `data/areas/`, `frontend/public/areas/`, `scripts/README.md`, `tests/test_area_build.py`
- Write the files of section 3, the checks and the licences. Roads and places come from OpenStreetMap, so both stay under ODbL.
- Commit one finished version, not every attempt. Each one adds 10 to 20 MB to the repository for good.
- Done when: two builds give the same version, the loader from AP-03 accepts it, and the size is written down. (AT-22)

**AP-08 · Check 20 known trips · qa and a person · M · needs: AP-07, AP-09**
- Files: `scripts/crosscheck_area.py`, `docs/evidence/area-himachal-roads.md`
- Compare with the outside router: at most 1 request a second, only for this check. Include all trips in [section 10](#10-known-answers). Compare where the roads run, not only their length: a different street at one end can add several kilometres.
- Done when: every difference over 5% has a reason, and someone who knows the roads has written their name under the list.

### Stage 3: find the road and calculate

**AP-09 · Road search · backend · M · needs: AP-03**
- Files: `backend/domain/road_search.py`, `tests/test_road_search.py`
- A plain function: network, start, end and height limit in, path out. It obeys one-way streets and settles ties by cut point number.
- Start and end: compare up to 8 cut points near the chosen place, not only the nearest one. The nearest may be on the wrong side of a divided road.
- Done when: the tiny area gives the expected roads, results are the same in two processes, and 200 random trips on the real data take under 0.5 s each. (AT-06, AT-07)

**AP-10 · Turn a path into a trip road · backend · L · needs: AP-09**
- Files: `backend/io/area_route.py`, `tests/test_area_route.py`
- Make `RouteAsset`, `WeatherMapping` and `TerrainAsset` from a path, and read and write route keys.
- Make the summary: length, road names, highest point, passes, tunnels, and how far the way back differs.
- Choose up to 8 labels: the ends first, then passes, towns and villages, at least 3 km apart.
- Done when: lengths add up to the millimetre, and today's engine runs on it unchanged. (AT-08 to AT-12)

**AP-11 · Contract · backend, then frontend · S · needs: AP-02**
- Files: `contracts/ww.v1.schema.json`, `frontend/src/contract/ww.v1.ts` (only by `npm run generate`), `tests/test_stage1_contract.py`
- Add what [PRD section 9](ANY_ROUTE_PRD.md#9-api-and-data) lists. Every addition is optional, and nothing is renamed or removed. All shapes refuse unknown fields today, so a field that isn't listed breaks the answer.
- Write a few example answers that fit the contract. The website tasks work with them until AP-12 is done.
- Done when: all saved answers from AP-02 are still valid.

**AP-12 · API · backend · L · needs: AP-10, AP-11**
- Files: `backend/api/context.py`, `backend/api/boundary.py`, `backend/api/handler.py`, `backend/api/gates.py`, `config/release_gates.json`, `scripts/local_api.py`, `tests/test_area_api.py`
- Split `load_context`: one part finds the sources (stored road or area), one shared part builds the context.
- `ROUTES` allows one method per path today. `/v1/context` now needs GET and POST.
- Area trips are live only. A replay request answers `REPLAY_UNAVAILABLE`.
- Put the route key into the context ID, and keep at most 8 area contexts in memory. The stored road's context ID must not change.
- Done when: AT-04, AT-05, AT-07, AT-11, AT-14, AT-19, AT-20 and AT-21 pass with the tiny area, and AP-02 still passes. Repeat AT-10 with the real area after AP-07.

**AP-13 · Notices belong to the road · backend · M · needs: AP-10**
- Files: `backend/io/records.py`, `scripts/publish_records.py`, `tests/test_area_records.py`
- Today a notice names stretch IDs of the stored road. Let it name the OSM road pieces as well. When a notice is published, match it to the stored road and to the active area, and save both lists.
- If the notice has no list for the data in use, refuse to answer. Never skip it quietly.
- The stored empty notice set must stay valid as it is. Changing it would change the stored road's context ID.
- Done when: AT-16 passes. **No real notice may be published before this.**

### Stage 4: forecast

**AP-14 · Area ingestion · data-ops · L · needs: AP-03**
- Files: `backend/jobs/area_ingest.py`, `backend/jobs/area_handler.py`, `backend/io/open_meteo.py`, `backend/io/aws_store.py`, `tests/test_area_ingest.py`
- A separate job. Don't change `backend/jobs/handler.py`, which insists on five points.
- Batches of 50 points, with a pause that keeps it under 600 points a minute. Read the model's run time before and after. If it changed, start again once, then refuse.
- Publish everything or nothing. Store the area version with the forecast.
- No real fetch here. Until the owner allows one, local work uses an invented forecast in the test server only.
- Done when: with a stand-in provider, one failed batch, a changed model run, a missing point and a late older run all leave the old forecast in place. (AT-14, AT-15)

**AP-15 · AWS files · data-ops · M · needs: AP-12, AP-14**
- Files: `backend/api/lambda_entry.py`, `infra/template.yaml`, `infra/README.md`, `scripts/build_lambda.py`, `tests/test_api_lambda.py`, `tests/test_infra_template.py`, `tests/test_build_lambda.py`
- New function and schedule with their own switch, `AreaScheduleState`, off by default. New alarms. Permission only for `areas/*` and the two new items.
- New routes `POST /v1/routes` and `POST /v1/context`, **with their own OPTIONS routes**, and their own limit, `AnyRouteRateLimit`. Setting it to 0 switches off only the new part.
- Add `data/areas` and `config/areas.json` to what `build_lambda.py` packs and requires.
- Load area data and forecast only when a request needs them, so Shimla–Narkanda stays as fast as now. An area context reports the area's update status, not the five-point one.
- `_safe_path` must know the new path. It is what keeps logs clean.
- Done when: the template tests pass and a comparison shows no change to the existing bucket, table, function or schedule. **Deploy nothing.**

### Stage 5: website

**AP-16 · Trip state · frontend · M · needs: AP-11**
- Files: `frontend/src/api.ts`, `useTrip.ts`, `navigation.ts`, `reasons.ts`, `Problem.tsx`, `frontend/test/app.test.tsx`
- Today a plan holds two town IDs. Let it also hold two positions and a route key. Cancel old requests, so a slow answer never replaces a newer one.
- For an area trip, the stretch page address holds only the stretch ID. The trip stays in the tab's storage. (Today's address holds from and to.)
- Swapping places asks for the road again. The way back can be another road.
- Done when: every case in [PRD section 10](ANY_ROUTE_PRD.md#10-when-something-goes-wrong) shows its message, and no old times stay on screen.

**AP-17 · Choose places · frontend · L · needs: AP-16**
- Files: `frontend/src/PlanFields.tsx`, new `PlaceField.tsx`, `places.ts`, `PickMap.tsx`, `RouteSummary.tsx` and `places.css`, `frontend/test/places.test.ts`
- A search box with suggestions that works with the keyboard, and "Pick on map" for both places. The place list loads once and is searched in the browser.
- "Pick on map" shows the whole area where the result map is now. People can move and zoom freely, by mouse or finger, then click a point.
- If both places are among the seven stored towns, use today's requests and the stored road, without calling the new part. A click within 300 m of such a town counts as the town. This keeps Shimla–Narkanda working when the new part fails.
- Shade the map outside the supported roads. Don't draw it as a state border.
- Load this map only when someone asks for it. Reuse `relief.ts`, and add no new map service.
- Done when: AT-02, AT-03, AT-04, AT-05, AT-09 and AT-18 pass with the example answers from AP-11.

**AP-18 · Result for any road · frontend · M · needs: AP-16**
- Files: `frontend/src/Strips.tsx`, `Stretch.tsx`, `Compare.tsx`, `Why.tsx`, `RoadMap.tsx`, `RouteOutline.tsx`, `Journey.tsx`, `Reading.tsx`, `App.tsx`, `format.ts`, `layout.css`, `frontend/index.html`, `frontend/public/home.html`
- Remove what is tied to one road: the header text (`App.tsx:39`), label positions (`RoadMap.tsx:75`), "Shimla is always on the left" (`Strips.tsx:25`), "city road" or "NH-5" (`Stretch.tsx:27`), and forecast points named after towns (`Why.tsx:48`).
- In `Compare.tsx`, add the height note beside the temperature and the tunnel note beside sun and shade. In `Reading.tsx`, say what the map services can see.
- Change the home page text only when the gate opens.
- Done when: AT-17 passes for three roads, and today's browser tests pass unchanged.

**AP-19 · Browser tests · qa · M · needs: AP-12, AP-17, AP-18**
- Files: `frontend/e2e/any-route.spec.ts`, `tests/e2e_server.py`
- Cover AT-02 to AT-05, AT-09, AT-10, AT-17, AT-18 and AT-21 on desktop and phone sizes, with the tiny area.
- Done when: all pass, and a person has tried a real phone and a screen reader.

### Stage 6: release

**AP-20 · Measure · data-ops · M · needs: AP-07, AP-15**
- Files: `scripts/measure_api.py`, `docs/evidence/area-performance.md`
- Build the bundle and run it in the AWS Python 3.13 container with 1,024 MB (needs Docker). Measure first and later requests, memory, answer size and bundle size. The limit is 250 MB unpacked.
- Done when: every target in [PRD section 11](ANY_ROUTE_PRD.md#11-privacy-speed-and-limits) has a measured number beside it. A computer is faster than AWS, so AP-22 measures again.

**AP-21 · Review · architecture-reviewer · S · needs: everything above**
- Read-only. Compare the whole change with the PRD, E6 and section 2 of this plan. Fix what it finds before asking for a release.

**AP-22 · Release · owner with data-ops · M · needs: AP-21, and the owner's yes for each step**
- Follow section 8. Each step needs its own yes.

**AP-23 · Papers · orchestrator · S · needs: AP-22**
- Files: `README.md`, `docs/API_REFERENCE.md`, `docs/NEXT_STEPS.md`, `docs/evidence/`
- Say what is live, with proof. Keep the limits visible.

**Later: Uttarakhand.** Repeat AP-04 to AP-08. Build one area that holds both states, so trips across the state line work. In the road data its code is `IN-UK`, not `IN-UT`. Both states need about 7,000 forecast calls a day, close to the free limit.

## 6. If time is short

Leave out in this order: the copy-link button (AR-21), Hindi names, then the lower road beside a high one (but keep the high-road notice).

Never leave out: AP-02, the gate, the privacy rules, the high-road notice, AP-08 and AP-13.

## 7. Traps we already found

We saw most of these in our tests or in today's code. The ones marked † are expected, not seen yet.

| Trap | What to do |
|---|---|
| With the road data cut off just west of Mandi, Shimla–Manali silently went over Jalori Pass: 259 km instead of 241 | Keep the 30 km margin, and test this trip |
| 1,801 of 11,195 km are one-way, almost half of them on trunk roads. Today's check refuses every one-way road | Use the new check from AR-09 for area roads. Keep the old one for the stored road |
| The way back differs by 14.8 km between Mandi and Kullu | Say so in the result |
| In the Atal Tunnel, two neighbouring map points are 8.6 km apart. In the test area, 1,913 pairs were over 250 m apart | Cut the mapped line between them, as section 3 says |
| None of 9,138 road entries had a tag about seasons or closing, and only 24 of 125 passes had a height | Take heights from terrain. Never read a missing tag as "open" |
| † Over a tunnel, the terrain height is the mountain, not the road | Leave tunnel cells out of the highest point. Shade there stays unknown (D5) |
| The centre points of Shimla, Solan and Kasauli are 166 to 291 m from a main road. Today's limit is 100 m | Use AD-5 |
| The starting street inside a town changes the length: the outside router drives 7.7 km more inside Shimla than our test | Always show the starting point and its distance (AR-04) |
| Keylong's English name on the map is "Keylang" | Search all spellings |
| Our test found 58.2 km for Shimla–Narkanda, and the stored road has 60.6 | Between the seven towns, always use the stored road |
| † Compressed files can differ between computers | Make the version from the uncompressed content |
| † A forecast belongs to one area version | After new area data is deployed, fetch again. Until then say "not available" |
| Open-Meteo answers with a list for several points, but a single object for one | Never send a batch of one |
| The Lambda bundle refuses any folder called `live` | Don't use that name in `data/areas/` |
| The public Overpass server often answered 502 or 504, and its rules don't allow use in a website | Use the downloaded files |

## 8. Releasing without breaking the live site

Before the first step, the current version is submitted, the owner confirms that judging is over or accepts the risk, and the current commit is tagged.

| Step | Check before going on |
|---|---|
| 1. Deploy with the gate closed and `AreaScheduleState=DISABLED` | The change set replaces nothing that exists. Shimla–Narkanda works on the live site, and its schedule is still on |
| 2. Fetch one area forecast | `PUBLISHED`, and the five-point forecast is untouched |
| 3. Measure on AWS | Targets of PRD section 11 |
| 4. Turn on the area schedule | Three runs in a row succeed |
| 5. Deploy the website | It still shows today's planner, because the gate is closed |
| 6. Open `any_route_public` and deploy | AT-01 to AT-22 by hand on the live site |

**Every deployment must pass `ScheduleState=ENABLED`, `AllowedOrigins` and `AlarmTopicArn`, and from step 4 on also `AreaScheduleState=ENABLED`.** A value left out goes back to its default: a schedule stops, the website loses its access, or the alarms tell nobody.

**To undo:** set `AnyRouteRateLimit=0` to stop the new part at once. Then close the gate, or deploy the tagged commit. The old trip keeps working in each case.

The AWS account runs at most 10 functions at once. That is shared by the website, the API and the forecast, so don't run load tests against the live site.

## 9. Stop and ask the owner when

- AP-02 fails after any change
- The area doesn't match the known trips, and you can't explain why
- The server needs more than 15 s, more than 1,024 MB or a new AWS service
- Open-Meteo refuses requests, or a paid plan seems needed
- A rule here contradicts the PRD or a recorded decision
- Something would need a guess about a road, a closure or the weather

## 10. Known answers

From our test on 20 December, with the same road types and speeds. Use them to find mistakes, not as exact targets: the map changes every day.

| Trip | There / back | What it tests |
|---|---|---|
| Shimla–Narkanda | 60.64 km, stored road | Nothing changed |
| Kullu–Manali | 40.7 / 40.2 km | A simple road. Way back differs by 0.8 km, so no message |
| Manali–Keylong | 70.1 / 70.1 km | 9.2 km in tunnels, mostly the Atal Tunnel. We expect it to go above 3,000 m, but measured no heights |
| Mandi–Kullu | 70.5 / 69.6 km | NH-3 with tunnels. Way back differs by 14.8 km. The outside router takes smaller roads (65.3 km) |
| Mandi–Manali | 107.3 / 109.7 km | Way back differs by 17.4 km |
| Shimla–Rampur | 124.4 / 124.4 km | A long trip inside the limit |
| Solan–Shimla | 51.7 / 48.1 km | Outside router: 59.3 / 55.3 km. Same road, then 7.7 km more inside Shimla |
| Kasauli–Shimla | 75.6 / 72.2 km | Outside router: 83.4 / 80.0 km. The same 7.7 km inside Shimla |
| Shimla–Manali | 240.9 / 243.4 km | Refused: over 150 km. It must not go over Jalori Pass |

At 28 km/h, 40.7 km takes 1 h 27 min and 124.4 km takes 4 h 27 min.

Positions used (longitude, latitude): Shimla 77.1734, 31.1048 · Narkanda 77.4606, 31.2549 · Kullu 77.1095, 31.9579 · Manali 77.1887, 32.2432 · Keylong 77.0330, 32.5710 · Mandi 76.9318, 31.7080 · Rampur 77.6300, 31.4490 · Solan 77.0967, 30.9045 · Kasauli 76.9650, 30.8988
