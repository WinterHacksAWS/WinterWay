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
| `python -m scripts.refresh_area_forecast` | Stores one new forecast for every point of the area in `data/` (537 points for Himachal Pradesh, about 11 batches) and switches trips between any two places to it. Needs the owner's approval each time (AD-13) |
| `python -m scripts.import_replay` | Stores the January 2026 reanalysis. Never overwrites it |
| `python -m scripts.crosscheck_replay` | Compares it with NASA's reanalysis and with unadjusted ERA5 |
| `python -m scripts.validate_terrain` | Checks the terrain tile along the road. Refuses a tile that differs from the recorded one |
| `python -m scripts.local_api` | Serves the API on this computer (needs the `dev` extra, not `gis`). See `docs/API_REFERENCE.md` |
| `python -m scripts.measure_api` | Times the API on this computer and records answer sizes. Fails if it tries to use the network |
| `python -m scripts.check_package` | Proves the packaged backend starts on its own |
| `python -m scripts.build_lambda` | Builds and checks the AWS Lambda bundle in `build/lambda/`. Creates nothing on AWS. Needs the internet for pip. See `infra/README.md` |
| `python -m scripts.build_lambda --check-built <folder>` | Checks a folder made by `sam build` |
| `python -m scripts.rule_review [file] [--out report.md]` | PRD 7.1 review evidence for a C1 rules file: for every rule, a case that fires, one just past each boundary, one per missing input, and one without shade. Exits 1 if a rule misbehaves. Holds no thresholds |

## Areas for trips between any two places (E6)

Run in this order. Each step keeps its output in `build/any-route/` (not in git), so a later step can be run
again on its own. Only the last step writes `data/areas/` and `frontend/public/areas/`.

| Command | Does |
|---|---|
| `python -m scripts.fetch_area --roads` | Downloads the two dated Geofabrik files named in `config/areas.json` into `data/raw/`, resuming, and checks their MD5 and size |
| `python -m scripts.area_roads` | Reads the roads, places and state outline from them into `build/any-route/himachal-osm.json.gz` (about 2 minutes) |
| `python -m scripts.fetch_area --terrain` | Downloads the Copernicus tiles the network needs (15 for Himachal Pradesh) into `data/raw/copernicus/` |
| `python -m scripts.area_terrain --workers 4` | Height, quality and horizon for every road piece, tile by tile, resumable (about 1 hour) |
| `python -m scripts.build_area` | Builds, checks and writes the area version, and removes older versions of the same area |
| `python -m scripts.area_places --report` | Writes `docs/evidence/area-himachal-points.md` |
| `python -m scripts.crosscheck_area` | Compares 24 known trips with an outside router, at most one request a second; writes `docs/evidence/area-himachal-roads.md` for a person to check |

The area in the repository is `himachal-r1-40d3447468bb`, built on 20 December 2026 from the Geofabrik files of
18 December 2026. Its size, in `data/areas/` (a second build gave the same bytes):

| File | Bytes |
|---|---|
| `network.json.gz` | 8,531,117 |
| `terrain.bin.gz` | 13,352,414 |
| `points.json` | 483,696 |
| `places.json` | 151,669 |
| `coverage.json` | 17,628 |
| `manifest.json` | about 23,000 |
| Together | about 22.6 MB |

**Official notices with an area (AT-16).** While `data/areas` holds an area, `python -m scripts.publish_records <file>`
refuses a notice without `osm_way_ids`, or whose ways are on no road of the area, and writes nothing. So a notice
for Shimla–Narkanda now needs the OSM way numbers of the road it covers as well as its stretch IDs: the same
closure must also stop trips on other roads that use that road.

The browser gets only `places.json` and `coverage.json` (169 KB) from `frontend/public/areas/`. Every new version
stays in git for good, so commit only finished versions (plan AP-07).

## Historical winter research dataset

Not used by the backend or the exposure rules. See `docs/research/`.

| Command | Does |
|---|---|
| `python -m scripts.research.fetch all` | Downloads ten winters (December to February, 2016-17 to 2025-26) from free sources into `data/raw/research/`, never January 2026 IST. Skips files already recorded |
| `python -m scripts.research.fetch <source>` | One source: `om_era5_points`, `om_era5_cells`, `om_era5_land`, `om_ifs`, `om_gfs_hist`, `nasa_power`, `imd_rf025`, `modis_snow`, `modis_lst` |
| `python -m scripts.research.build` | Builds `data/research/processed/` from the recorded raw files only |
| `python -m scripts.research.audit` | Checks raw files and processed tables; writes `data/research/audit.json`; exits 1 on a hard failure |
