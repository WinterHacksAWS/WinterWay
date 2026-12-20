# Data sources

What WinterWay uses, what it can add, and what does not exist. Checked 20 December 2026.

Letters A to F match the steps in [WEATHER_LEVELS_PLAN](WEATHER_LEVELS_PLAN.md). **Nothing under "To add" is built yet.**

## In use now

| Source | Gives us | Refresh | Key | Limits |
|---|---|---|---|---|
| Open-Meteo, NOAA GFS (`gfs_global`) | Hourly temperature, dew point, precipitation, snowfall at 5 points | We fetch every 3 h. Model runs every 6 h | None | About 13 km grid. Free for non-commercial use, under 10,000 calls a day |
| Open-Meteo archive, ERA5 | January 2026 example | Fixed | None | Reanalysis, not road observations |
| OpenStreetMap | Road shape and distances | Fixed version | None | ODbL credit |
| Copernicus GLO-30 | Heights, hill shade | Fixed version | None | Shade is information only, not in the rules |
| Sun position | Daylight | Calculated | None | |
| OpenFreeMap | Map background | Live tiles | None | Trips still work without it |

## To add

| # | Source | Gives us | Status when tested | Rule for using it |
|---|---|---|---|---|
| A | **NDMA SACHET, Himachal feed** `sachet.ndma.gov.in/cap_public_website/rss/rss_himachal.xml` | Official snow, rain and avalanche warnings with level, area and expiry | **Works, no key.** Returns HTML despite the `.xml` name; each alert links to a CAP 1.2 XML record | Shown as an official alert. Never changes our level or road access |
| B | **GFS past hours** (same Open-Meteo call) | Snowfall forecast in the last 24 h | Same source, longer window | "Snow may still be on the road" notice only |
| C | **Shimla Airport METAR** `aviationweather.gov/api/data/metar?ids=VISM` | A real measured temperature, visibility and weather | **Works, no key.** Latest report was over 3 h old | Shown with time and place. The airport is at 1,537 m, below and off the route |
| D | **ECMWF IFS** through Open-Meteo | A second opinion on the same hours | Documented, not called yet | Shows "second forecast agrees / differs". Never averaged with GFS |
| E | **NASA MODIS snow cover** | Satellite snow near the road | Used in our research, not live | Shown with its date. Cloud means "No data". 500 m pixels can't show the road |
| F | **IMD API** `api.imd.gov.in` | District warnings, nowcasts, station data; lists a **Highway Warning** API | **Needs a key** (`API key missing`) | **Owner registers.** The key goes in AWS Secrets Manager, never in code or chat |

## No usable source: show "No data" or "unverified"

| Wanted | Finding |
|---|---|
| Live NH-5 open/closed status | No public feed found. HP disaster authority, traffic police and BRO sites did not respond; the PWD site loads but showed no road-status feed. Access stays **unverified** unless an official notice is entered by hand with `scripts/publish_records.py` |
| Ice, grip, snow depth on the road | Nobody publishes it for this road |
| Live traffic speed | Needs a paid service. Timing stays at 28 km/h and says so |

News reports are not used as official notices.

## Keeping data current and honest (rules for the build)

- Every source keeps its raw answer, fetch time, checksum and address in S3, as `backend/jobs/ingest.py` already does.
- Every value on the page shows its source and time in IST.
- Forecasts go stale after 7 h (existing rule), then show No data. Alerts older than 2 h show "Alerts couldn't be checked", **never "no alerts"**. Airport readings over 2 h old are hidden behind "No recent reading".
- Each source fails alone: a broken alert feed must not stop trips.
- The browser calls no data provider. Only the map background loads directly.
