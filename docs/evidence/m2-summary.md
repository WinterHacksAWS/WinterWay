# M2 evidence: real data checks

Checked on 17 December 2026 and corrected on 18 December after an audit. The
JSON files beside this page hold the full results and are written by the named scripts. "Verified" means a check was run.
Nothing here has been compared with road observations.

## Road: verified

`scripts/build_route.py`, `scripts/crosscheck_route.py`, `scripts/compare_bypass.py`

- Version `shimla-narkanda-r1-3c42339fa46f`: 60.640 km, 40 segments, 2,309
  points, all of them OpenStreetMap nodes. All 8 build checks pass.
- The seven towns are in order, each within 66 m of its map point.
- The public OSRM router, given only the two ends, chose the same road both
  ways: 60.6385 km, never more than 0.1 m from our line. It uses the same map,
  so this checks our method and not the map.
- From the same Shimla start to Dhalli: 7.29 km by the city road, 20.77 km by the
  NH-5 bypass. The bypass is 13.48 km longer.

Limits: the last 1.2 km before Dhalli is labelled city approach but is tagged
NH5 on the map. One-way and access rules come from map tags only. Local traffic
orders were not checked.

## Live weather: source verified, freshness not connected

`scripts/probe_weather.py`

- `gfs_global` returned temperature, dew point, precipitation and snowfall for
  all five points with no gaps, 54 hours, to 22:30 IST on 19 December.
- One batch request and five single requests gave identical values.
- The provider documents precipitation and snowfall as preceding-hour totals.

Limits: five points give only **three** different forecast cells. Shimla shares
one with Kufri, and Matiana with Narkanda. Within a pair, differences come only
from the provider's height adjustment. The provider does not name the model in
its answer. The freshness limits are approved and tested, but snapshots do not
record when they were fetched or which run they hold, so no forecast may be
called fresh yet. The raw answer behind the recorded probe was not kept, so that
one snapshot cannot be checked again.

## January 2026 replay: data verified, replay not accepted

`scripts/import_replay.py`, `scripts/crosscheck_replay.py`

- ERA5, 22 to 24 January IST, every hour present, stored with checksums and
  loadable offline.
- 22 January is dry. 23 January has about 48 to 50 mm of precipitation with 13
  to 27 cm of snowfall.
- The date is supported. NASA's separate MERRA-2 reanalysis has the storm on the
  same day, and the news report cited in the PRD describes snow in Shimla and
  Kufri that morning. The report gives no depth and does not mention Theog,
  Matiana, Narkanda or NH-5.
- Every supported trip on the real route falls inside the data.

Limits: **the amounts are uncertain.** MERRA-2 has only 46 to 70% of ERA5's
precipitation on 23 January, depending on the point. The values are also not raw
ERA5: Open-Meteo lowers temperatures by 2.5 to 5.6 °C to match each point's
height, which cuts Shimla's snowfall over the period from 19.0 to 14.0 cm. No
figure here is a measurement of snow on the road.

The five points fall in only **two** ERA5 cells. The status stays
`CANDIDATE` because no exposure rules are approved, so no real result exists.
Thresholds must be justified and frozen before any trip is run on this data.

## Terrain: verified, with weak spots

`scripts/validate_terrain.py`

- One GLO-30 tile covers the route and the 8 km view around it. All 242 road
  samples have a height and all 17,424 horizon directions are complete. The tile
  declares no gap value, so this was confirmed with its quality mask, which
  marks no void pixels.
- Original pixels differ from NASA's SRTM by 4 m in the median and 12 m at the
  95th percentile, once both are measured from the same geoid. The two sources
  use references about 4 m apart here.
- The sun calculation matches NREL's published example to five decimals.
- On 22 January, north-facing road is in terrain shade for about half of
  daylight and south-facing road for about an eighth.

**Terrain shading is not implemented.** The shares above come from a check script.
The app computes no shade, and nothing treats tunnels specially.

Limits that the shade step in M3 must handle:

- 35 of 242 samples sit on patched pixels, which have no error estimate at all.
  The three worst, near km 33.4, 47.2 and 48.7, differ from SRTM by 34 to 42 m.
- Patched ground also sets 14% of all horizon directions, and over a quarter of
  them for 51 samples. No quality flag is stored yet.
- The sample at km 5.956, near the Dhalli Tunnel, is about 50 m too high. It is
  not inside the tunnel as mapped: OpenStreetMap tags only 6.00 to 6.06 km, and
  no sample lies in either tagged tunnel. The sample is on the stretch from 5.90
  km that the map names "Dhalli Tunnel" without tagging it. A rule based on
  tunnel tags alone would miss it.
- About a third of horizon directions are set by something within 100 m, such as
  trees or buildings. Ignoring the nearest 100 m lowers total shade from about
  27% to 21% of daylight, so shade is an estimate that depends on this choice.

## Across sources: air temperature and road height

Found by the audit of 18 December. Each segment uses the temperature given for
the height of its nearest weather point. Where the road is higher or lower, the
temperature is off. At 6.5 °C per km, 16.3 km of the road is off by more than
0.5 °C: 8.9 km too warm, by up to 0.9 °C, and 7.4 km too cold, by up to 1.6 °C.
PRD §6.1 allows no extra correction, so this matters when thresholds near
freezing are approved. No script in this repository records it yet.

## Still open in M2

The first scheduled run on AWS, its ingestion function and live health data.
All are deferred by the owner. Nothing has been tested on Linux, which Lambda
uses.
