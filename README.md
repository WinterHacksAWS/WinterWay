# WinterWay

Plans a round trip on the Shimla–Narkanda road by comparing modelled winter
exposure on the same stretch going out and coming back. Official road access is
reported separately. WinterWay does not detect ice, measure road conditions or
certify that travel is safe.

**Status:** the timing and comparison engine works, and the real road, weather,
January 2026 replay and terrain sources have been checked. Exposure thresholds
are not approved, so no real trip has been assessed. Terrain shading, scheduled
weather updates, the user interface and the AWS deployment do not exist yet.
Everything so far has been tested on Windows only. Results so far: [docs/evidence/m2-summary.md](docs/evidence/m2-summary.md).

## Layout

| Path | Contents |
|---|---|
| `contracts/` | `ww.v1.schema.json`, the one definition of the API, and the type generator |
| `backend/domain/` | The engine: timing, trips, comparisons, weather lookups, official access |
| `backend/io/` | Loading and checking route, weather and replay data |
| `backend/api/` | Request validation and the public boundary |
| `frontend/src/contract/` | TypeScript types generated from the schema |
| `scripts/` | Offline data preparation and source checks |
| `config/` | Corridor, weather source and draft exposure rules (not approved) |
| `data/` | Versioned route and replay data. Downloads go to `data/raw/`, which is ignored |
| `tests/` | Tests and the artificial journey, never shipped |
| `docs/` | Decisions, route versioning and evidence |

## Run the tests

Needs Python 3.13+ and Node 24+. Tested with Python 3.13 and 3.14 and Node 26.

```
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev,gis]"
python -m pytest
cd frontend
npm ci
npm test
```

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
- Weather from [Open-Meteo](https://open-meteo.com/), CC BY 4.0. The replay
  contains modified Copernicus Climate Change Service information (ERA5).
- Terrain, including the small test file `tests/fixtures/kufri_glo30.tif`:
  produced using Copernicus WorldDEM-30 © DLR e.V. 2010-2014 and © Airbus Defence
  and Space GmbH 2014-2018 provided under COPERNICUS by the European Union and
  ESA; all rights reserved. The organisations in charge of the Copernicus
  programme by law or by delegation do not incur any liability for any use of the
  Copernicus WorldDEM-30.
- Reanalysis comparison: NASA POWER (MERRA-2).
- Elevation comparison: NASA SRTM through [OpenTopoData](https://www.opentopodata.org/).
