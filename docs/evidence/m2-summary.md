# M2 evidence: real data checks

Checked on 17 December 2026. The JSON files beside this page hold the full
results and are written by the named scripts. "Verified" means a check was run.
Nothing here has been compared with road observations.

## Road: verified

`scripts/build_route.py`, `scripts/crosscheck_route.py`

- Version `shimla-narkanda-r1-3c42339fa46f`: 60.640 km, 40 segments, 2,309
  points, all of them OpenStreetMap nodes. All 8 build checks pass.
- The seven towns are in order, each within 66 m of its map point.
- The public OSRM router, given only the two ends, chose the same road both
  ways: 60.6385 km, never more than 0.1 m from our line. It uses the same map,
  so this checks our method and not the map.
- City road to Dhalli 7.29 km, NH-5 bypass 19.73 km.

Limits: the last 1.2 km before Dhalli is labelled city approach but is tagged
NH5 on the map. One-way and access rules come from map tags only. Local traffic
orders were not checked.

## Live weather: verified, one policy open

`scripts/probe_weather.py`

- `gfs_global` returned temperature, dew point, precipitation and snowfall for
  all five points with no gaps, 54 hours, to 22:30 IST on 19 December.
- One batch request and five single requests gave identical values.
- The provider documents precipitation and snowfall as preceding-hour totals.

Limits: five points give only **three** different forecast cells. Shimla shares
one with Kufri, and Matiana with Narkanda. Within a pair, differences come only
from the provider's height adjustment. The provider does not name the model in
its answer. The refresh and stale policy awaits approval, so no forecast may be
called fresh yet.

## January 2026 replay: data verified, replay not accepted

`scripts/import_replay.py`

- ERA5, 22 to 24 January IST, every hour present, stored with checksums and
  loadable offline.
- 22 January is dry. 23 January has about 48 to 50 mm of precipitation with 13
  to 27 cm of snowfall. This fits the date of the news report cited in the PRD.
- Every supported trip on the real route falls inside the data.

Limits: the five points fall in only **two** ERA5 cells. The status stays
`CANDIDATE` because no exposure rules are approved, so no real result exists.
Thresholds must be justified and frozen before any trip is run on this data.

## Terrain: verified, with weak spots

`scripts/validate_terrain.py`

- One GLO-30 tile covers the route and the 8 km view around it. All 242 road
  samples have a height and all 17,424 horizon directions are complete.
- Original pixels differ from NASA's SRTM by 4 m in the median and 12 m at the
  95th percentile.
- The sun calculation matches NREL's published example to five decimals.
- On 22 January, north-facing road is in terrain shade for about half of
  daylight and south-facing road for about an eighth.

Limits that the shade step in M3 must handle:

- 35 of 242 samples sit on patched pixels. The three worst, near km 33.4, 47.2
  and 48.7, differ from SRTM by 38 to 46 m. They need a quality flag.
- At the Dhalli Tunnel, near km 6, the surface is the hill above the road.
  Terrain shade must not be used inside tunnels.
- About a third of horizon directions are set by something within 100 m, such as
  trees or buildings. Ignoring the nearest 100 m lowers total shade from about
  27% to 21% of daylight, so shade is an estimate that depends on this choice.
