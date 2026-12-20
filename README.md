# WinterWay

Plans a round trip on the Shimla–Narkanda road: when you pass each stretch going
out and coming back. It is designed to compare modelled winter exposure too, but
exposure is not assessed yet. Official road access is reported separately. WinterWay does not detect ice, measure road conditions or
certify that travel is safe.

**Status (20 December 2026, commit `de0fdc8`):**

- **Live on AWS** in `ap-southeast-2`: the API, the 3-hourly forecast schedule and the
  website on a Lambda function URL (decision E4). Proof: [aws-deploy-2026-12-20](docs/evidence/aws-deploy-2026-12-20.md).
- **The public release gate is open** (decision E5), so anyone can plan a trip. Every result
  starts with the "Winter exposure not assessed" notice.
- **Winter exposure is not assessed.** No scientifically defensible thresholds
  exist (decision D1), so every exposure grade is `UNKNOWN`. M3 is closed under an
  approved exception (E3), not as compliant with the PRD.
- **Works on your own computer too:** the engine, the API and the website, with the
  real road, terrain and a stored forecast.
- **The fog camera** is the website's second page, at `/fog-camera/`. It is experimental,
  not in the PRD, and never changes a trip result.
- **Trips between any two places** in Himachal Pradesh are built on the branch `ww/any-route`
  (decision E6): [ANY_ROUTE_PRD](docs/ANY_ROUTE_PRD.md), [ANY_ROUTE_PLAN](docs/ANY_ROUTE_PLAN.md).
  Their automatic tests pass on one computer, with the results in
  [any-route-final-report](docs/evidence/any-route-final-report.md). **Nothing of it is live, committed or
  deployed.** It has its own gate, `any_route_public`, which is closed. A person still has to check the
  roads, try a real phone and a screen reader, and the owner has to approve each release step.
  On your computer, `python -m scripts.local_api` with `npm run dev` finds roads between any two places.
  A trip result on those roads needs an area forecast, which only the scheduled function fetches. That
  function is not switched on, so until then the result is `WEATHER_UNAVAILABLE`.

New here? Read [PROJECT_HANDOFF](docs/PROJECT_HANDOFF.md), then
[NEXT_STEPS](docs/NEXT_STEPS.md).

| Read | For |
|---|---|
| [docs/NEXT_STEPS.md](docs/NEXT_STEPS.md) | **What to do next**, in order, and which steps need the owner |
| [docs/CHECKS_AND_AUDITS.md](docs/CHECKS_AND_AUDITS.md) | Checks to run before a pull request, a deployment and the submission |
| [docs/PROJECT_HANDOFF.md](docs/PROJECT_HANDOFF.md) | Onboarding: architecture, data and commands |
| [docs/AWS_TEAM_HANDOVER.md](docs/AWS_TEAM_HANDOVER.md) | The AWS work: what is built, what is unproven |
| [infra/README.md](infra/README.md) | Commands to build, deploy, roll back and clean up on AWS |
| [docs/AWS_INGESTION_HANDOFF.md](docs/AWS_INGESTION_HANDOFF.md) | The detailed AWS design |
| [frontend/fog-camera/README.md](frontend/fog-camera/README.md) | The fog camera: how to run it, what was measured, its limits |
| [docs/evidence/project-status-and-prd-gap-audit.md](docs/evidence/project-status-and-prd-gap-audit.md) | Every PRD requirement and its status |
| [docs/decisions.md](docs/decisions.md) | Decisions and owner exceptions D1, E1 to E6 |
| [docs/ANY_ROUTE_PRD.md](docs/ANY_ROUTE_PRD.md) and [docs/ANY_ROUTE_PLAN.md](docs/ANY_ROUTE_PLAN.md) | Trips between any two places (E6): what to build and how. Not live |
| [docs/SUBMISSION.md](docs/SUBMISSION.md) | Write-up, video script and checklist |
| [docs/evidence/m6-test-report.md](docs/evidence/m6-test-report.md) | What was tested, and what was not |
| [docs/API_REFERENCE.md](docs/API_REFERENCE.md) | The `ww.v1` contract and what is implemented |
| [docs/CONTRIBUTING.md](docs/CONTRIBUTING.md) | Branching, commits, ground rules |

Older plans and audits are kept as records. If one disagrees with the documents above, trust the ones above:
[first implementation audit](docs/WINTERWAY_IMPLEMENTATION_AUDIT.md) and
[MVP plan of 18 December](docs/evidence/mvp-readiness-and-execution-plan.md).

## Layout

| Path | Contents |
|---|---|
| `contracts/` | `ww.v1.schema.json`, the one definition of the API, and the type generator |
| `backend/domain/` | The engine: timing, trips, comparisons, weather lookups, official access |
| `backend/io/` | Loading and checking route, weather and replay data; the S3 and DynamoDB store |
| `backend/api/` | Request validation, context building, the release gate, and the Lambda entry point of the API |
| `backend/jobs/` | Scheduled forecast fetch and its Lambda entry point. Runs on AWS every 3 hours since 20 December |
| `infra/` | The AWS SAM templates and deployment guide. Deployed on 20 December (stacks `winterway` and `winterway-web`) |
| `frontend/` | The website: the trip planner (React, Vite, MapLibre), the TypeScript types generated from the schema, and browser tests |
| `frontend/fog-camera/` | The website's fog camera page, with its tests |
| `scripts/` | Offline data preparation, source checks, the local API, the Lambda bundle, research (`scripts/research/`) |
| `config/` | Corridor, weather source, the approved rule-free rules file, approved hashes, release gates |
| `data/` | Versioned route, terrain, replay, official notices, the live forecast and the research dataset. Downloads go to `data/raw/`, which is ignored |
| `tests/` | Tests and the artificial journey, never shipped |
| `docs/` | Decisions, route versioning and evidence |

## Run the tests

Needs Python 3.13 or newer (3.12 is refused) and Node 24 or newer. GitHub runs the tests
on Python 3.13 and 3.14, Linux and Windows.

```
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"        # add ,gis for data scripts and all tests
python -m pytest
cd frontend
npm ci
npm test
```

To use the website, run `python -m scripts.local_api` in one terminal and
`npm run dev` (in `frontend/`) in another, then open <http://localhost:5173>. The links at the
top lead to the trip planner and the fog camera. The first start downloads the camera's two models (24 MB).
The stored forecast has been out of date since about 3:55 am on 19 December, and covers
departures only until 20 December, 20:30 India time. The site says so.

Without the `gis` extra the route builder and terrain tests are skipped. The
engine, stored data and everything that will run in Lambda do not need it.

`python -m scripts.check_package` builds the backend package, installs it in a
clean environment and checks that it starts without the repository.

After editing the schema, run `npm run generate` in `frontend/`. After an
intended change in engine output, run `python -m tests.update_golden` and review
the diff. To change the route, see [docs/route-versioning.md](docs/route-versioning.md).

## Data credits

- Road data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright),
  Open Database License 1.0. Files under `data/route/` are derived from it and
  carry the same licence.
- Weather data by [Open-Meteo.com](https://open-meteo.com/), CC BY 4.0. The
  replay and research data contain modified Copernicus Climate Change Service
  information (ERA5, ERA5-Land); the live forecast is NOAA GFS.
- Research data: IMD gridded rainfall (Pai et al. 2014); MODIS MOD10A1,
  MYD10A1 and MOD11A1 (NASA, via Microsoft Planetary Computer); ECMWF IFS.
- Terrain, including the small test file `tests/fixtures/kufri_glo30.tif`:
  produced using Copernicus WorldDEM-30 © DLR e.V. 2010-2014 and © Airbus Defence
  and Space GmbH 2014-2018 provided under COPERNICUS by the European Union and
  ESA; all rights reserved. The organisations in charge of the Copernicus
  programme by law or by delegation do not incur any liability for any use of the
  Copernicus WorldDEM-30.
- Reanalysis comparison: NASA POWER (MERRA-2).
- Fog camera: YOLOX models (Megvii, Apache 2.0) and ONNX Runtime Web (Microsoft, MIT).
  Details in [its README](frontend/fog-camera/README.md#credits).
- Elevation comparison: NASA SRTM through [OpenTopoData](https://www.opentopodata.org/).
