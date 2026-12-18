# Historical winter dataset for Shimla–Narkanda

**Research only.** Nothing here is read by the backend, the exposure evaluator
or `config/`. No exposure threshold is proposed, invented or activated.
Final build 18 December 2026. Column definitions:
[data-dictionary.md](data-dictionary.md). Full audit: `data/research/audit.json`.

## 1. What was built

Ten winters, 1 December to 28/29 February, 2016-17 to 2025-26, from nine free
sources that need no account. January 2026 IST is absent from every source
(section 8).

| What | Where |
|---|---|
| 140 raw files exactly as sent (MODIS: the exact pixel windows, unaltered), 281 MB | `data/raw/research/` (not committed; git-ignored) |
| Provenance of every raw file: request, retrieval time, SHA-256, period, locations; MODIS: every granule, asset, original URL, and its pixel grid (stored once per file) with the pixel under each road sample. 4.5 MB | `data/research/raw-manifest.json` |
| Sampling locations: 5 weather points, 40 segment midpoints with road heights, 5 ERA5-Land cells, 242 road samples | `data/research/locations.json` |
| Processed tables (9 files) | `data/research/processed/` |
| Checks, build record, audit | `data/research/quality.json`, `processed-manifest.json`, `audit.json` |
| Scripts | `scripts/research/`: `sources.json`, `common.py`, `locations.py`, `fetch.py`, `build.py`, `audit.py` |
| Tests | `tests/test_research_holdout.py` (no extra libraries), `tests/test_research_build.py` |

Reproduce, with the `gis` extra installed:

```
python -m scripts.research.fetch all
python -m scripts.research.build
python -m scripts.research.audit
```

`fetch` skips any file already recorded with a matching checksum and retries
network failures; a season it cannot fetch stops the run (nothing is skipped
silently). Two consecutive builds gave byte-identical outputs.

## 2. Inventory

Independence matters more than volume: several sources share a model.

| # | Source | Class | Variables | Resolution | Coverage obtained | Licence | Independent of ERA5? |
|---|---|---|---|---|---|---|---|
| 1 | [ERA5 via Open-Meteo](https://open-meteo.com/en/docs/historical-weather-api), 5 points, height-adjusted | MODELLED (reanalysis) | air, dew point, humidity, precipitation, rain, snowfall, cloud, wind, solar radiation, soil 0–7 cm | 0.25°, hourly | 10 winters, complete | CC BY 4.0, "Weather data by Open-Meteo.com"; contains modified Copernicus information; free API non-commercial | It is ERA5 (the replay's own source) |
| 2 | ERA5 grid cells, `elevation=nan` | MODELLED | air, dew point, precipitation, snowfall | 0.25°, hourly | 10 winters | as 1 | No: same data, without height adjustment |
| 3 | ERA5-Land via Open-Meteo, `elevation=nan` | MODELLED (land reanalysis) | air, dew point, soil 0–7 cm, snow depth | 0.1°, hourly | 10 winters | as 1 | No: driven by ERA5 weather |
| 4 | ECMWF IFS analysis archive via Open-Meteo | MODELLED (operational analysis) | air, dew point, precipitation, snowfall, soil 0–7 cm | about 9 km, hourly | from 1 Jan 2017 | CC BY 4.0, ECMWF open data | Partly: same modelling centre and many of the same observations |
| 5 | [Archived GFS forecasts](https://open-meteo.com/en/docs/historical-forecast-api) | MODELLED (forecast) | air, dew point, precipitation, snowfall | hourly | from 2021-22; snowfall gaps | CC BY 4.0, NOAA data | Different model (the live one); shares global observations |
| 6 | [NASA POWER](https://power.larc.nasa.gov/docs/) daily (MERRA-2) | MODELLED (reanalysis) | air (mean, min, max), dew point, precipitation, snowfall, snow depth, skin temperature | 0.5 × 0.625°, daily (local solar day) | 10 winters | free; cite NASA Langley POWER | Different model; shares global observations |
| 7 | [IMD gridded rainfall 0.25°](https://imdpune.gov.in/cmpg/Griddata/Rainfall_25_Bin.html) | OBSERVED (rain-gauge interpolation) | daily rainfall | 0.25°, daily | Dec 2016 to 30 Dec 2025 | free; cite Pai et al. (2014) MAUSAM 65:1–18; no reuse licence stated | **Yes**: Indian gauges, not assimilated as rainfall by ERA5 |
| 8 | [MODIS MOD10A1/MYD10A1 v6.1](https://planetarycomputer.microsoft.com/dataset/modis-10A1-061) via Microsoft Planetary Computer | OBSERVED (satellite retrieval) | NDSI snow cover, QA | 500 m, daily, clear sky | 10 winters, Terra and Aqua | NASA, no restrictions; cite DOIs 10.5067/MODIS/MOD10A1.061 and MYD10A1.061 | **Yes** |
| 9 | [MODIS MOD11A1 v6.1](https://planetarycomputer.microsoft.com/dataset/modis-11A1-061) (Terra) | OBSERVED (satellite retrieval) | land surface temperature day and night, QC, view time | 1 km, clear sky | 10 winters | NASA, no restrictions; cite 10.5067/MODIS/MOD11A1.061 | **Yes** |

**GPM IMERG: not available.** It needs a NASA Earthdata login, and the copy on
Planetary Computer ends in May 2021 and is stored as Zarr, which this
environment cannot read. No IMERG comparison exists here.

**Not used because they need an account, registration or payment:** Copernicus
CDS, IMDAA (NCMRWF), IMD station data, NASA Earthdata. NASA GIBS map images
were tested and rejected: cloud, night and "no snow" are all transparent.

**Not found anywhere free:** road closures, road condition, road surface
temperature or icing records for this corridor. None is included, and none was
invented.

## 3. Winter-by-winter coverage

Percent of expected values present (`processed/coverage.csv`; MODIS: segment
days with at least one usable pixel).

| Winter | ERA5 | ERA5-Land | IFS | GFS precip. | GFS snowfall | MERRA-2 | IMD | MODIS Terra snow | MODIS Aqua snow | LST day | LST night |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 2016-17 | 100 | 100 | 66 | 0 | 0 | 100 | 100 | 69 | 58 | 71 | 66 |
| 2017-18 | 100 | 100 | 100 | 0 | 0 | 100 | 100 | 77 | 69 | 77 | 75 |
| 2018-19 | 100 | 100 | 100 | 0 | 0 | 100 | 100 | 58 | 48 | 59 | 61 |
| 2019-20 | 100 | 100 | 100 | 0 | 0 | 100 | 100 | 64 | 59 | 65 | 71 |
| 2020-21 | 100 | 100 | 100 | 0 | 0 | 100 | 100 | 85 | 78 | 86 | 80 |
| 2021-22 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 63 | 57 | 67 | 66 |
| 2022-23 | 100 | 100 | 100 | 85 | 0 | 100 | 100 | 75 | 65 | 75 | 73 |
| 2023-24 | 100 | 100 | 100 | 100 | 0 | 100 | 100 | 75 | 68 | 75 | 81 |
| 2024-25 | 100 | 100 | 100 | 100 | 95 | 100 | 100 | 69 | 62 | 69 | 72 |
| 2025-26 (Dec, Feb only) | 100 | 100 | 100 | 100 | 100 | 100 | Dec only | 75 | 68 | 73 | 65 |

Notes: IMD publishes no 2026 data, so February 2026 has none; 31 December 2025
was dropped by the January guard. MODIS satellite gaps (granule absent):
Terra snow 6 days, Aqua snow 1 day, LST 7 days, all listed in `audit.json`.
MODIS gaps below 100% are otherwise cloud (31% of Terra and 38% of Aqua
pixels) and a few night or unusable pixels (1–3%).

## 4. Data-quality audit (`audit.json`: no hard failures)

| Check | Result |
|---|---|
| Raw files | 140 files, every checksum matches, every file readable (JSON parsed, MODIS arrays reloaded, IMD sizes exact). No failed requests outstanding. One MODIS file (LST 2024-25) was **replaced**: the first download was empty because the catalogue stopped labelling satellites in late 2024; the fetch now picks products by name and refuses an empty season. Recorded under `replaced` in the manifest. |
| Duplicates | None in any processed table. The catalogue holds some granules twice (reprocessed); the build keeps the latest production of each product and day. |
| Missing timestamps | Hourly: none missing or unexpected in any source, location or winter. Daily: listed per source in `audit.json`. |
| First and last IST day | Each winter's 1 December (IST) lacks its first five and a half hours and its 1 March IST holds only the last hours of 28/29 February UTC. Their daily statistics are missing by design (24 hours required). |
| Spatial coverage | All 40 segments present in both MODIS tables (2–6 snow pixels, 1–3 LST pixels each). Every segment is mapped to a weather point, an ERA5-Land cell and an IMD grid point. |
| Units | One unit per variable, checked against expected units; the build stops on a mismatch. Only MODIS integers are converted (LST × 0.02 − 273.15; view time × 0.1). No negative amounts. |
| IMD time boundary | IMD's value for a date matches ERA5's 24 hours **ending 08:30 IST on that date**: correlation 0.82, against 0.32 for the next 24 hours and 0.57 for the IST calendar day. This window is used in the comparisons. Not stated on IMD's page; inferred from data. |
| Snowfall semantics | Open-Meteo snowfall is a preceding-hour sum in cm of snow. Its documentation says "divide by 7" for water equivalent; its own example (7 cm = 10 mm) and the data (ERA5 and IFS: median exactly 0.70 cm per mm in hours at or below −5 °C) show the factor is **0.7**. Snowfall is already part of precipitation and is never added to it. |
| Missing values | Kept missing. Flags agree with values everywhere. Nothing interpolated, filled or substituted. |
| Provenance | Every processed row cites a raw file listed in the manifest, its retrieval time, original variable, transformation, resolution and quality flag. Derived features cite their source and keys. |
| Cloud | MODIS snow: 71% (Terra) and 63% (Aqua) of segment days have a clear view; cloud covers 31% and 38% of pixels. LST: 72% (day) and 71% (night) of segment days valid. Missing satellite values are cloud or night, not absence of snow. |
| Resolution | The 60.6 km route crosses 2 ERA5 cells, 5 ERA5-Land cells, 2 IMD grid points and 3 MERRA-2 cells. Segments are about 1.5 km; MODIS snow pixels are 0.5 km and LST pixels 1 km; the road is 7–10 m wide. **No source resolves the road itself.** |
| Heights | Road minus source height: Open-Meteo adjusted points −245 to +142 m; ERA5 cells +341 to +890 m; ERA5-Land +244 to +708 m; MERRA-2 +32 to +1,363 m. |

## 5. Cross-source disagreement (never averaged)

`processed/source_comparisons.csv`, ten winters, daily values.

**Precipitation, ERA5 minus the other** (mm/day; correlation; wet days ≥ 1 mm only in ERA5 / only in the other):

| Other | Shimla cell | Narkanda cell |
|---|---|---|
| IMD gauges (window ending 08:30 IST) | +0.70; r 0.82; 86 / 6 | +0.41; r 0.82; 66 / 9 |
| MERRA-2 | +0.86; r 0.86; 73 / 3 | +0.94; r 0.86; 59 / 15 |
| IFS | +0.06; r 0.88; 38 / 29 | +0.47; r 0.89; 49 / 32 |
| Archived GFS (4 winters) | +0.67; r 0.83; 32 / 0 | +0.68; r 0.84; 27 / 6 |

ERA5 is the wettest source everywhere. Against the only independent
observations (IMD), it reports rain or snow on many days the gauges call dry.

**Air temperature, daily mean, ERA5 (height-adjusted) minus the other** (°C):
IFS −2.0 to +0.8; archived GFS −0.7 to −0.2; MERRA-2 −1.4 to −7.0 (MERRA-2's
cells lie far below the road); ERA5 unadjusted cells −2.5 to −5.6 (the size of
Open-Meteo's height adjustment). ERA5-Land cells are 1.2 to 3.5 °C warmer than
the adjusted ERA5 points, because they are not height-adjusted.

**Archived GFS snowfall** is missing for all of 2022-23 and 2023-24, and where
present behaves differently from ERA5: below −2 °C its snowfall is a median of
0.07 cm per mm of precipitation, against 0.70 for ERA5. Rules derived from
ERA5 snowfall would not transfer to the live model unchanged.

**Snow on the ground**, ERA5-Land (snow depth > 0) against MODIS (any snow
pixel near the road), clear days, per ERA5-Land cell:

| Cell | n (Terra) | both snow | ERA5-Land only | MODIS only | neither |
|---|---|---|---|---|---|
| 31.1N 77.2E (Shimla) | 656 | 74 | 22 | 147 | 413 |
| 31.1N 77.3E (Kufri) | 671 | 128 | 24 | 169 | 350 |
| 31.1N 77.4E (Theog) | 652 | 71 | 129 | 44 | 408 |
| 31.2N 77.4E (Matiana) | 676 | 138 | 52 | 94 | 392 |
| 31.3N 77.5E (Narkanda) | 584 | 134 | 74 | 64 | 312 |

They disagree on 22–29% of clear Terra days. Aqua reports snow on 31% of clear
segment days against Terra's 17%; Aqua's 1.6 µm band partly failed early in
its mission and its snow retrieval differs, so Terra is the more conservative.
A pixel with snow means snow somewhere within 500 m of the road, not on it.

**MODIS land surface temperature against ERA5** (clear sky, nearest hour,
24,773 day and 24,573 night segment-overpasses): day LST minus air temperature
median +5.5 °C (5–95%: −0.3 to +11.7); night LST minus air +2.0 °C (−2.6 to
+6.3); night LST minus model soil +1.9 °C (−2.8 to +5.9). A 1 km pixel mixes
forest, slope, roofs and road, and is seen only under clear sky. **This is not
road surface temperature.**

## 6. Derived features (all MODELLED)

`daily_features_modelled.csv.gz`, per hourly source, location and IST day:
air temperature minimum, maximum and mean; lowest dew point, dew-point
depression and wet-bulb temperature (Stull 2011); precipitation and snowfall
totals and hours; hours at or below 0 °C; hours with precipitation at or below
0 °C; air and soil freeze–thaw days (crossing 0 °C); ERA5-Land snow depth; the
provider's snow fraction; runs of consecutive snowfall and snow-on-ground days.
0 °C is used only as water's freezing point to describe what happened, never
as an exposure threshold.

Ten-winter picture (ERA5 at the weather points): air crosses 0 °C on 44% of
days at Shimla and 90% at Narkanda; hours with precipitation at or below 0 °C
range from 207 (Shimla) to 1,738 (Narkanda). ERA5-Land has snow on the ground
on 18% (Shimla cell) to 43% (Narkanda cell) of days, in runs of up to 56 days.

## 7. Road surface temperature: not modelled

A physically based road surface model (energy balance, as in METRo or Chapman
and Thornes) could be written from ERA5 radiation, cloud, wind and
temperature. It was **not** built, because nothing can validate it: there is
no measured road temperature on or near the corridor, MODIS LST is a 1 km
clear-sky mix, and published comparisons find model soil temperatures 1–7 °C
(up to 14 °C) below measured road temperatures (Handler et al. 2020, Weather
and Forecasting 35:1845). The spread in section 5 already spans several
degrees either side of air temperature, too wide to decide anything near
freezing.

## 8. January 2026

- No source was asked for any hour or day in January 2026 IST. The guards in
  `scripts/research/common.py` refuse such a request, and tests capture every
  outgoing Open-Meteo and POWER request to prove it.
- The build and the audit stop if any record from January 2026 appears; the
  audit found none in any table.
- Also dropped: IMD's and POWER's 31 December 2025 values, whose windows might
  reach into 1 January IST. (IMD's window was later found to end 08:30 IST on
  its date, so that drop was cautious rather than necessary.)
- Earlier exposure to January 2026 is disclosed in
  `docs/evidence/d1-calibration-protocol.md` section 2. Nothing new was seen.

## 9. What the data supports, and what it does not

**Supported:**
- How often and how much precipitation and snowfall the models give along the
  corridor, and how strongly they disagree with each other and with gauges.
- That ERA5 is wetter than IMD gauges here, and that archived GFS differs from
  ERA5 in snowfall.
- How often snow is seen near the road from space, on clear days.
- Freeze–thaw frequency of air and model soil temperature by location.

**Not supported:**
- Any statement about ice, snow or water **on the road**, pavement
  temperature, black ice or traction. No source measures the road, and no
  road outcome exists to test against.
- Any numeric exposure threshold. Thresholds need outcome labels (closures,
  road condition, accidents) and there are none in free data.
- Treating MODIS LST, ERA5 skin or soil temperature as road temperature.
- Treating ERA5-Land or ERA5 cells as independent checks of ERA5.

**Rule families:**

| Family | Evidence here | Further consideration? |
|---|---|---|
| Forecast snowfall | Rich inputs; independent checks of precipitation (IMD) and snow on ground (MODIS) | **Yes, as the strongest candidate**, but a cutoff still needs road outcomes. The data shows the input's uncertainty, including the ERA5/GFS snowfall mismatch. |
| Cold and moisture | Inputs well covered | No threshold possible: nothing links them to road ice here. |
| Snow persistence | ERA5-Land and MODIS disagree on 22–29% of clear days | Descriptive only. |
| Three-hour trend | Computable | Nothing to test against. |
| Terrain shade | Nothing at road scale | No. |

## 10. What D1 can legitimately proceed with

1. Keep every exposure category `UNKNOWN` or unsupported until outcome labels
   exist; this dataset does not change that.
2. If the owner wants a snowfall rule considered, the next evidence must be
   dated NH-5 closure or road-condition records for winters other than
   January 2026. With them, the calibration protocol can run on these inputs,
   using IMD to bound precipitation uncertainty and the archived GFS to test
   transfer to the live model.
3. Any cutoff that is nevertheless set must be labelled an owner prototype
   assumption (PRD §7.1), with the uncertainties in sections 4 and 5 attached.
