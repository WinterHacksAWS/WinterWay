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
| `python -m scripts.import_replay` | Stores the January 2026 reanalysis. Never overwrites it |
| `python -m scripts.crosscheck_replay` | Compares it with NASA's reanalysis and with unadjusted ERA5 |
| `python -m scripts.validate_terrain` | Checks the terrain tile along the road. Refuses a tile that differs from the recorded one |
| `python -m scripts.check_package` | Proves the packaged backend starts on its own |
