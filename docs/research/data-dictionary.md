# Research dataset: data dictionary

Files in `data/research/`, built by `scripts/research/build.py` from the raw
files listed in `raw-manifest.json`. Times are UTC unless a column says IST
(UTC+5:30). Empty cells are missing values; nothing is filled in.

Record classes: `OBSERVED` (measurements, satellite retrievals, gauge-based
grids), `MODELLED` (reanalysis, analysis, forecast, and anything derived from
them). `SYNTHETIC` data exists only inside `tests/` and is refused by the build.

## Provenance files

| File | Content |
|---|---|
| `locations.json` | The five weather points, each segment's midpoint (middle road sample by chainage) with its road height, the five ERA5-Land 0.1° cells, and all 242 road samples. Taken from the pinned route and terrain versions it names. |
| `raw-manifest.json` | One entry per raw file: source, class, request URL or form, retrieval time, SHA-256, size, period, locations. MODIS entries also list every array: STAC item, asset, original `href`, and a `grid` key into the entry's `grids`, which holds each distinct pixel grid once (CRS, pixel transform and the pixel under each road sample). `scripts/research/common.py:array_meta` restores an array's full description. `unavailable` lists requests that failed. The MODIS entry fetched after the duplicate fix (LST 2024-25) also lists `missing_dates`, `missing_assets` and `older_duplicates_dropped`; `replaced` records a raw file that was removed and fetched again, and why. |
| `processed-manifest.json` | Inputs (raw file checksums) and outputs (rows, columns, SHA-256) of one build, with the code commit. |
| `quality.json` | Checks computed by the build: snowfall to precipitation ratio, IMD day convention test, satellite surface minus model air and soil temperature. |
| `audit.json` | Written by `scripts/research/audit.py`: raw file integrity, duplicates, missing timestamps and days per source, January 2026 checks, segment coverage, units and value ranges, cloud and night shares, resolution and heights, provenance completeness, licences, and `hard_failures` (empty when every hard check passes). |

## `processed/hourly_modelled.csv.gz`

One row per source, location, variable and hour.

| Column | Meaning |
|---|---|
| `time_utc` | Hour stamp from the provider. |
| `time_ist`, `date_ist` | The same instant in IST, and the IST date it belongs to. For sums, `date_ist` is the date of the hour the sum covers (an hour ending 00:30 IST belongs to the previous date). |
| `season` | Winter, for example `2024-25` = December 2024 to February 2025. |
| `location_id` | `WP.<name>` weather point or `EL.<lat>N.<lon>E` ERA5-Land cell. |
| `source`, `model` | Source key from `scripts/research/sources.json` and the provider's model name. |
| `class` | `MODELLED`. |
| `variable`, `original_variable` | Open-Meteo variable name; identical, no renaming. |
| `value`, `unit` | Exactly as sent. Units are checked against the expected list; a mismatch stops the build. |
| `time_meaning` | `preceding-hour sum ending at time_utc` for precipitation, rain, snowfall and shortwave radiation; otherwise instantaneous. |
| `transformation` | `none`. Notes whether Open-Meteo's own height adjustment was applied (`om_era5_points`, `om_ifs`, `om_gfs_hist`) or not (`elevation=nan`: `om_era5_cells`, `om_era5_land`). |
| `spatial_resolution`, `grid_lat`, `grid_lon`, `grid_elevation_m` | Grid description, and the coordinates and height the provider reports for its answer. |
| `quality_flag` | `OK` or `MISSING_IN_SOURCE`. |
| `raw_file`, `retrieved_utc` | The raw file the value came from and when it was downloaded. |

Open-Meteo `snowfall` is in cm of snow. Its documentation says to divide by 7
for water equivalent, but its own example (7 cm = 10 mm) and this dataset (in
cold hours, a median of exactly 0.7 cm per mm) both show the factor is 0.7. See
the quality report.

## `processed/daily_features_modelled.csv.gz` (derived, MODELLED)

One row per hourly source, location and IST date. A daily statistic is
present only if all 24 hourly values of that IST day are present.

| Column | Meaning |
|---|---|
| `hours_present` | Hourly rows found for the day (24 expected). |
| `t2m_min_c`, `t2m_max_c`, `t2m_mean_c` | Air temperature at 2 m. |
| `td_min_c`, `dpd_min_c` | Lowest dew point and lowest dew-point depression (air minus dew point). |
| `wet_bulb_min_c` | Lowest wet-bulb temperature, Stull (2011) formula, from relative humidity (provider's, or Magnus from dew point). Missing outside RH 5–99% or −20 to 50 °C. |
| `precip_sum_mm`, `snowfall_sum_cm` | Totals over the IST day. |
| `precip_hours`, `snowfall_hours` | Hours with a value above zero. |
| `hours_t2m_at_or_below_0c` | Hours with air temperature at or below 0 °C. |
| `hours_precip_with_t2m_at_or_below_0c` | Hours with precipitation above zero and air temperature at or below 0 °C. |
| `air_crossed_0c` | Day minimum below and maximum above 0 °C. |
| `soil0_7_min_c`, `soil0_7_max_c`, `soil0_7_crossed_0c` | Same for model soil temperature, 0–7 cm (not road temperature). |
| `snow_depth_max_m` | ERA5-Land only. |
| `provider_snow_fraction` | (snowfall cm ÷ 0.7) ÷ precipitation mm, capped at 1; missing on dry days. The provider's own rain/snow split, not an independent estimate. |
| `consecutive_snowfall_days`, `consecutive_snow_on_ground_days` | Days in a row, within one season and series, with snowfall above zero or snow depth above zero. Reset by a missing day. |

0 °C is the freezing point of water. It is used here only to describe what
happened, never as an exposure threshold.

## `processed/daily_merra2_power.csv.gz` (MODELLED)

NASA POWER daily values from MERRA-2 at the weather points:
`T2M`, `T2M_MAX`, `T2M_MIN`, `T2MDEW` (°C), `PRECTOTCORR`, `PRECSNOLAND`
(mm/day), `SNODP` (cm), `TS` (earth skin temperature, °C). `date_local_solar`
is the local solar day (about UTC+5:09). POWER does not adjust for height:
`grid_elevation_m` is the cell's average height.

## `processed/daily_imd_rainfall.csv.gz` (OBSERVED)

IMD 0.25° gauge-based gridded rainfall at the grid point nearest each weather
point (no interpolation). `date_ist` is IMD's date. The build's test finds
that IMD's value for a date matches the 24 hours **ending** 08:30 IST on that
date (correlation 0.82 with ERA5, against 0.32 for the 24 hours after it).
Shimla, Kufri and Theog share one grid point; Matiana and Narkanda another.

## `processed/daily_modis_snow_by_segment.csv.gz` (OBSERVED)

One row per segment, day and satellite (Terra about 10:30, Aqua about 13:30
local time). Where the catalogue holds a granule twice, only the latest
production is used.

| Column | Meaning |
|---|---|
| `pixels` | Distinct 500 m pixels under the segment's road samples. |
| `clear_pixels`, `snow_pixels`, `no_snow_pixels` | Pixels with a valid land value; of which NDSI snow cover 1–100 (snow); of which 0 (no snow). |
| `cloud_pixels`, `night_pixels`, `other_unusable_pixels` | Pixels without a snow decision. |
| `mean_ndsi_snow_cover_of_snow_pixels` | Mean of the 1–100 values. |
| `qa_best_or_good_pixels` | Pixels with basic QA 0 or 1. |
| `snow_observed` | True if any clear pixel shows snow, false if clear pixels show none, missing if no pixel is clear. |

A pixel is 500 m across; the road is about 7–10 m wide. Snow in a pixel is
snow somewhere near the road, not on it.

## `processed/daily_modis_lst_by_segment.csv.gz` (OBSERVED)

Terra land surface temperature, day and night overpass, per segment: valid
1 km pixels (QC bits 0–1 equal 00 or 01), their mean, minimum and maximum in
°C, and the mean view time in local solar hours. Clear sky only. A 1 km pixel
temperature is a mix of forest, slope, roofs and road; it is not road
temperature.

## `processed/source_comparisons.csv`

Pairwise comparisons, never averages. `a` and `b` name the two series;
`mean_diff_a_minus_b`, `mae`, `diff_p05`, `diff_p95`, `pearson_r` over `n`
common days. For precipitation, `wet_*` counts days at or above 1 mm (the
ETCCDI wet-day convention) in each series. Snow rows give a 2 × 2 table.

## `processed/coverage.csv`

Records expected and present for each source, season and variable.

## `processed/segment_heights.csv`

For each of the 40 segments: its road height (`locations.json`) beside the
height each gridded source stands for, and the difference road minus source.
Open-Meteo's height-adjusted points stand within 245 m of the road; ERA5,
ERA5-Land and MERRA-2 grid cells sit on average 430 to 600 m below it, so their
unadjusted temperatures are too warm for the road.
