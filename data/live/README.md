# Live forecast snapshots

Each folder under here is one LIVE forecast fetch, stored exactly as received
(`payload.json`) with its manifest (request, points, model, model-run times,
payload SHA-256, fetch time). `current.json` pins the snapshot the app reads.

`python -m scripts.refresh_forecast` stores a new one and moves the pointer
(three requests, with the owner's approval). Older folders are kept.

`gfs_global-20261218T04Z-9b25bec8819f` is the one fetched by `python -m scripts.live_check` on
18 December 2026 for the M3 stage 11 check and the genuine LIVE trip
(`docs/evidence/m3-stage11-live-check.json`,
`docs/evidence/m3-genuine-live-trip.json`). Reproducing that trip needs these
exact bytes, and `current.json` pointing at them; do not edit them.

Weather data by [Open-Meteo.com](https://open-meteo.com/), CC BY 4.0, model
`gfs_global` (NOAA GFS). Fetched through Open-Meteo's free API, which is for
non-commercial use.
