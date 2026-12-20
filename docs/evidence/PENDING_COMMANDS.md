# Commands to put the Any Route work on main (4 commits)

Prepared on 20 December 2026. The session that built this was **not allowed to run `git commit` or `git push`**, so nothing is committed yet.
Run these yourself in PowerShell, in `D:\AWS_winter\WinterWay`. No `Co-Authored-By` line, as the project requires.

**Read this first.** `origin/main` has moved on to `39d79a2` since this work started from `de0fdc8`. Six files overlap, so the commits must be rebased before they are pushed (step 3). Per PLAN section 8 and AD-2, nothing may go onto AWS before the current version is submitted and the owner says so. Pushing to `main` deploys nothing by itself (no deployment is wired to it here, and the new gate is closed), but check that your CI or Amplify setup doesn't deploy from `main` before you push.

## 1. Look before you commit

```powershell
git branch --show-current
```

```powershell
git status --short
```

Expected: branch `ww/any-route`; `docs/AWS_DEPLOYMENT_RUNBOOK.md` stays untracked and is never added here.

## 2. The four commits

### Commit 1: 51 files

```powershell
git add -- .gitattributes backend/domain/road_search.py backend/io/area_asset.py config/areas.json data/areas docs/evidence/any-route-baseline.md docs/evidence/area-himachal-points.md docs/evidence/area-himachal-roads.md frontend/public/areas pyproject.toml scripts/area_network.py scripts/area_places.py scripts/area_roads.py scripts/area_terrain.py scripts/build_area.py scripts/crosscheck_area.py scripts/fetch_area.py scripts/terrain.py tests/fixtures/pilot tests/fixtures/tiny_area tests/make_tiny_area.py tests/pilot_cases.py tests/test_area_asset.py tests/test_area_build.py tests/test_area_places.py tests/test_area_real.py tests/test_area_roads.py tests/test_area_terrain.py tests/test_pilot_unchanged.py tests/test_road_search.py tests/update_pilot.py
```

```powershell
git commit -m "feat(area): build the Himachal Pradesh road, terrain and place data and the road search (E6)" -m "The Himachal Pradesh road network, Copernicus heights and place list built into one versioned, checksummed area (himachal-r1-40d3447468bb, 22 MB), the road search over it, the scripts that build and cross-check it, a tiny made-up area for tests, and the recorded Shimla-Narkanda answers that must never change. Nothing here is served yet."
```

### Commit 2: 35 files

```powershell
git add -- backend/api/area_context.py backend/api/boundary.py backend/api/context.py backend/api/gates.py backend/api/handler.py backend/api/lambda_entry.py backend/io/area_route.py backend/io/area_snapshot.py backend/io/aws_store.py backend/io/records.py backend/io/route_asset.py backend/jobs/area_handler.py backend/jobs/area_ingest.py config/release_gates.json contracts/ww.v1.schema.json docs/evidence/area-local-measurements-windows.json docs/evidence/area-performance.md infra/template.yaml scripts/README.md scripts/build_lambda.py scripts/check_package.py scripts/local_api.py scripts/measure_api.py scripts/publish_records.py tests/area_testing.py tests/fixtures/template_before_e6.yaml tests/test_api_lambda.py tests/test_area_api.py tests/test_area_ingest.py tests/test_aws_store.py tests/test_build_lambda.py tests/test_http_api.py tests/test_infra_template.py tests/test_lambda_artifact.py tests/test_solar_proposal.py
```

```powershell
git commit -m "feat(api): trips on other roads in the API, the area forecast job and the AWS template, gate closed (E6)" -m "POST /v1/routes, POST /v1/context and POST /v1/assess with route_key, five new error codes, the area forecast job and its Lambda, the AWS template (own function, roles, alarms, a schedule that is DISABLED, its own rate limit), notice matching by OSM way, and the speed measurements. The any_route_public gate stays closed. Nothing is deployed."
```

### Commit 3: 27 files

```powershell
git add -- frontend/e2e/any-route.spec.ts frontend/playwright.config.ts frontend/src/App.tsx frontend/src/Compare.tsx frontend/src/Journey.tsx frontend/src/PickMap.tsx frontend/src/PlaceField.tsx frontend/src/PlanFields.tsx frontend/src/Problem.tsx frontend/src/Reading.tsx frontend/src/RoadMap.tsx frontend/src/RouteSummary.tsx frontend/src/Stretch.tsx frontend/src/Strips.tsx frontend/src/Why.tsx frontend/src/api.ts frontend/src/contract/ww.v1.ts frontend/src/main.tsx frontend/src/navigation.ts frontend/src/places.css frontend/src/places.ts frontend/src/relief.ts frontend/src/useTrip.ts frontend/test/places.test.tsx frontend/test/solar-proposal.test.ts frontend/vite.config.ts tests/e2e_server.py
```

```powershell
git commit -m "feat(site): choose any two places, see the road found and plan a trip on it" -m "Typing or tapping chooses two places; the website shows the road found, both roads when there are two, the high-road notice, how the way back differs, tunnels and height notes, and plans the trip on that road. With the gate closed the planner is today's. Browser and unit tests for desktop and phone sizes."
```

### Commit 4: 15 files

```powershell
git add -- .claude/ledger.md README.md docs/ANY_ROUTE_OVERNIGHT.md docs/ANY_ROUTE_PLAN.md docs/ANY_ROUTE_PRD.md docs/API_REFERENCE.md docs/CHECKS_AND_AUDITS.md docs/HANDOVER_ANY_ROUTE.md docs/HANDOVER_ANY_ROUTE_PROMPT.md docs/NEXT_STEPS.md docs/decisions.md docs/evidence/any-route-run-log.md docs/evidence/claude-md-section-8-proposal.md docs/evidence/any-route-final-report.md docs/evidence/PENDING_COMMANDS.md
```

```powershell
git commit -m "docs: Any Route PRD, plan, run log, checks, handover and next steps (E6)" -m "The feature PRD and plan, the run log of 67 decisions, the checks table with AT-01 to AT-22 marked, the API reference, NEXT_STEPS, the CLAUDE.md section 8 proposal, the final report, and the handover with a prompt for the next session."
```

Check: `git status --short` should now show only `docs/AWS_DEPLOYMENT_RUNBOOK.md`, and `git log --oneline -5` the four commits.

## 3. Rebase onto the new main

```powershell
git fetch origin
```

```powershell
git rebase origin/main
```

Expected conflicts, in commits 3 and 4: `frontend/src/Compare.tsx`, `frontend/src/Reading.tsx`, `frontend/src/Stretch.tsx`, `frontend/src/main.tsx`, `docs/CHECKS_AND_AUDITS.md`, `docs/NEXT_STEPS.md`.
Keep **both** sides' intent: upstream removed `brand.css` (so drop its import in `main.tsx` but keep the `places.css` import), trimmed `layout.css`, and fixed the road-notices test. Keep this work's rule that the new height, tunnel and map-services text appears only for the area feature. After each file: `git add <file>`, then `git rebase --continue`.

## 4. Check the result before pushing

```powershell
.venv\Scripts\python -m pytest -q
```

```powershell
.venv\Scripts\python -m scripts.check_package
```

```powershell
cd frontend; npm test; $env:PYTHON = "D:\AWS_winter\WinterWay\.venv\Scripts\python.exe"; npm run test:e2e; cd ..
```

Expected: 2,357 Python tests passed (1 skipped), 19 + 112 unit tests passed, and all browser tests passing (the road-notices test should now pass). Anything else: do not push, see `docs/HANDOVER_ANY_ROUTE.md` section 8.

## 5. Push to main

```powershell
git push origin HEAD:main
```

If it is refused because `main` moved again, repeat step 3 and 4. Never use `--force`. Then tell your teammate to start from `docs/HANDOVER_ANY_ROUTE_PROMPT.md`.
