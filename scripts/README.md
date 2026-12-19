Offline data preparation. Run from the repository root with the `gis` extra
installed. GIS libraries stay here, never in Lambda.

| Command | Does |
|---|---|
| `python -m scripts.fetch_osm` | Downloads the corridor's roads to `data/raw/` |
| `python -m scripts.build_route` | Builds and checks a versioned route |
| `python -m scripts.build_mapping` | Assigns segments to weather points |
| `python -m scripts.crosscheck_route` | Compares the route with an outside router |
| `python -m scripts.compare_bypass` | Compares the city road with the NH-5 bypass from one start |
| `python -m scripts.probe_weather` | Checks the live forecast at all five points |
| `python -m scripts.refresh_forecast` | Stores one new live forecast and switches the app to it. Needs the owner's approval |
| `python -m scripts.import_replay` | Stores the January 2026 reanalysis. Never overwrites it |
| `python -m scripts.crosscheck_replay` | Compares it with NASA's reanalysis and with unadjusted ERA5 |
| `python -m scripts.validate_terrain` | Checks the terrain tile along the road. Refuses a tile that differs from the recorded one |
| `python -m scripts.local_api` | Serves the API on this computer (needs the `dev` extra, not `gis`). See `docs/API_REFERENCE.md` |
| `python -m scripts.measure_api` | Times the API on this computer and records answer sizes. Fails if it tries to use the network |
| `python -m scripts.check_package` | Proves the packaged backend starts on its own |
| `python -m scripts.build_lambda` | Builds and checks the AWS Lambda bundle in `build/lambda/`. Creates nothing on AWS. Needs the internet for pip. See `infra/README.md` |
| `python -m scripts.build_lambda --check-built <folder>` | Checks a folder made by `sam build` |
| `python -m scripts.rule_review [file] [--out report.md]` | PRD 7.1 review evidence for a C1 rules file: for every rule, a case that fires, one just past each boundary, one per missing input, and one without shade. Exits 1 if a rule misbehaves. Holds no thresholds |

## Historical winter research dataset

Not used by the backend or the exposure rules. See `docs/research/`.

| Command | Does |
|---|---|
| `python -m scripts.research.fetch all` | Downloads ten winters (December to February, 2016-17 to 2025-26) from free sources into `data/raw/research/`, never January 2026 IST. Skips files already recorded |
| `python -m scripts.research.fetch <source>` | One source: `om_era5_points`, `om_era5_cells`, `om_era5_land`, `om_ifs`, `om_gfs_hist`, `nasa_power`, `imd_rf025`, `modis_snow`, `modis_lst` |
| `python -m scripts.research.build` | Builds `data/research/processed/` from the recorded raw files only |
| `python -m scripts.research.audit` | Checks raw files and processed tables; writes `data/research/audit.json`; exits 1 on a hard failure |
