# E10: sensitivity and local measurements (PRD 15.1)

19 December 2026, about 18:25 IST. Run by the `qa` agent with scratch scripts; no production code or threshold changed. Stored forecast, clock 30 minutes after its fetch, base departure 19 December 09:00, 120-minute stay.

## Sensitivity
Every variant stayed `UNKNOWN` / `INSUFFICIENT_DATA`, so no verdict can flip. **Precipitation and snowfall are zero everywhere in this forecast, so their sensitivity is untested.**

| Perturbation (80 passages) | Times | Source hours changed | Largest change: temperature / dew point / shade |
|---|---|---|---|
| Second-nearest weather point | none | 0 | 2.65 / 2.3 °C / 0 |
| Whole road from any one point | none | 0 | up to 4.56 / 2.45 °C / 0 |
| 25 or 31 km/h (real pace 28) | home 15:51 or 14:55 (base 15:20) | 21 or 15 | 1.07 / 1.08 °C / 33 points |
| 20 or 35 km/h | home 17:04 or 14:28 | 57 or 36 | 4.42 / 3.12 °C / 67 points |
| Departure +15 or +30 min | same shift | 20 or 43 | 1.82 / 1.03 °C / 33 points |
| Departure ±60 min | ±60 min | 80 | 3.79 / 2.43 °C / 67 points |
| 09:29 to 09:31, 10:29 to 10:31 | +2 min | 3 | 0.1 / 0.09 °C / 33 points |

- The weather point matters more than a 30-minute shift. Five points fall in three grid cells.
- Temperature moves smoothly across an hour boundary. **Shade jumps**: 2 minutes can change a stretch by 33 points, probably because each stretch has few shade samples. Consider this before any rule uses shade.

## Local measurements
Direct `handle()` calls with network blocked. Not HTTP, not Lambda. Windows 11, Python 3.14.2, i7-1255U with about 38% other load.

| Operation | Median (slowest) |
|---|---|
| Cold context, new process with imports (n=7) | 507 ms (595) |
| Cold first assessment (n=7) | 46 ms (55) |
| Warm context (n=50) | 19 ms (29) |
| Warm assessment (n=50) | 50 ms (72) |

Payloads: context 66,735 bytes (19,352 gzipped); assessment 223,267 bytes (20,017 gzipped), so compression would save about 90%. No cloud latency or cost has been measured.
