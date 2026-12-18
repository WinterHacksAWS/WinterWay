# WinterWay

Plans a round trip on the Shimla–Narkanda road by comparing modelled winter
exposure on the same stretch going out and coming back. Official road access is
reported separately. WinterWay does not detect ice, measure road conditions or
certify that travel is safe.

**Status (18 December 2026):** the engine (round-trip timing, official
access, traces, sun and terrain shade, freshness, coverage) works on the real
road, terrain and stored forecast, and one genuine live trip has been recorded.
**Winter exposure is not assessed:** no scientifically defensible thresholds
exist (decision D1), so every exposure classification is `UNKNOWN`. M3 is
closed under an approved scope exception (E3), not as compliant with the PRD.
The API and website run locally and everything that needs neither AWS nor an
owner decision is built, up to the submission draft. Nothing is deployed to AWS;
the public release gate is closed. Tested on Windows and Linux.

| Read | For |
|---|---|
| [docs/PROJECT_HANDOFF.md](docs/PROJECT_HANDOFF.md) | Onboarding: architecture, data, commands, next task |
| [docs/evidence/project-status-and-prd-gap-audit.md](docs/evidence/project-status-and-prd-gap-audit.md) | Every PRD requirement and its status |
| [docs/evidence/mvp-readiness-and-execution-plan.md](docs/evidence/mvp-readiness-and-execution-plan.md) | What remains for the MVP (M4–M6) |
| [docs/decisions.md](docs/decisions.md) | Decisions and owner exceptions D1, E1, E2, E3 |
| [docs/SUBMISSION.md](docs/SUBMISSION.md) | Write-up, video script and checklist |
| [docs/evidence/m6-test-report.md](docs/evidence/m6-test-report.md) | What was tested, and what was not |
| [docs/API_REFERENCE.md](docs/API_REFERENCE.md) | The `ww.v1` contract and what is implemented |
| [docs/CONTRIBUTING.md](docs/CONTRIBUTING.md) | Branching, commits, ground rules |

## Layout

| Path | Contents |
|---|---|
| `contracts/` | `ww.v1.schema.json`, the one definition of the API, and the type generator |
| `backend/domain/` | The engine: timing, trips, comparisons, weather lookups, official access |
| `backend/io/` | Loading and checking route, weather and replay data |
| `backend/api/` | Request validation, context building, the public boundary and release gate |
| `frontend/src/` | The website (React, Vite, MapLibre) and the TypeScript types generated from the schema |
| `scripts/` | Offline data preparation, source checks, the live check and trip, research (`scripts/research/`) |
| `config/` | Corridor, weather source, the approved rule-free rules file, approved hashes, release gates |
| `data/` | Versioned route, terrain, replay, official notices, the live forecast and the research dataset. Downloads go to `data/raw/`, which is ignored |
| `tests/` | Tests and the artificial journey, never shipped |
| `docs/` | Decisions, route versioning and evidence |

## Run the tests

Needs Python 3.13+ and Node 24+. Tested with Python 3.13 and 3.14 and Node 26.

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
`npm run dev` (in `frontend/`) in another, then open <http://localhost:5173>.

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
- Elevation comparison: NASA SRTM through [OpenTopoData](https://www.opentopodata.org/).
