"""Store the January 2026 reanalysis candidate: python -m scripts.import_replay

Writes data/replay/<replay_id>/ with the provider's exact answer and a manifest.
The manifest stays CANDIDATE: accepting a replay needs approved exposure rules
and a real run of the trip engine (PRD 6.4).
"""

import json
from datetime import date, datetime

from backend.domain.timing import iso_utc, local_to_utc
from backend.domain.weather import HOUR, hours_in_local_day
from backend.io.open_meteo import CONFIG, WeatherError, coverage, normalise, request_url, series, snapshot_id
from backend.io.replay import FORMAT, load_replay
from backend.io.route_asset import current_route, load_mapping
from scripts.common import ROOT, ROUTES, fetch, now_utc, sha256, write_json

REPLAY = CONFIG["replay"]
PROCESSING = "Not raw ERA5. Open-Meteo adjusts temperature, and with it snowfall, to the height of each point. Precipitation is unchanged."
LIMITATIONS = [
    "Precipitation and snowfall amounts are uncertain. NASA MERRA-2 also puts the storm on 23 January 2026 but with only 46 to 70% of the precipitation, depending on the point. See docs/evidence/m2-replay-crosscheck.json.",
    "Reanalysis reconstructs past weather. It does not show forecast skill, road conditions or road access.",
]


def main() -> None:
    asset = current_route(ROUTES)
    mapping = load_mapping(ROUTES / asset.version, asset)
    points = list(mapping.points)
    first, last = REPLAY["fetch_utc_dates"]
    url = request_url(REPLAY, points, start_date=first, end_date=last)
    body = fetch(url)
    snapshot = normalise(json.loads(body), points, REPLAY)
    bounds, readings = coverage(snapshot), series(snapshot)

    days = [date.fromisoformat(d) for d in REPLAY["local_dates"]]
    start = local_to_utc(days[0], datetime.min.time())
    end = local_to_utc(days[-1], datetime.min.time()) + 24 * HOUR
    hours = {d.isoformat(): len(hours_in_local_day(next(iter(readings.values())).times, d)) for d in days}

    cells = {}
    for row in snapshot["points"]:
        cells.setdefault(str(row["returned_lon_lat"]), []).append(row["weather_point_id"])

    replay_id = snapshot_id(snapshot)
    folder = ROOT / "data" / "replay" / replay_id
    if folder.exists():
        load_replay(folder)
        print(replay_id, "already stored and verified")  # A pinned replay is never overwritten.
        return
    folder.mkdir(parents=True)
    (folder / "payload.json").write_bytes(body)
    write_json(
        folder / "manifest.json",
        {
            "format": FORMAT,
            "mode": "HISTORICAL_REPLAY",
            "status": "CANDIDATE",
            "not_accepted_because": [
                "No approved exposure rules exist, so no real trip has been evaluated on it.",
            ],
            "replay_id": replay_id,
            "label": "Historical reanalysis",
            "provider": CONFIG["provider"],
            "model_id": REPLAY["model"],
            "dataset": "ERA5 global reanalysis, Copernicus Climate Change Service, via Open-Meteo",
            "processing": PROCESSING,
            "licence": "Open-Meteo data: CC BY 4.0. Contains modified Copernicus Climate Change Service information.",
            "request": url,
            "retrieved_utc": now_utc(),
            "payload_sha256": sha256(body),
            "timezone": "Asia/Kolkata",
            "local_dates": REPLAY["local_dates"],
            "analysis_start_utc": iso_utc(start),
            "analysis_end_utc": iso_utc(end),
            "coverage_start_utc": iso_utc(bounds["start"]),
            "coverage_end_utc": iso_utc(bounds["end"]),
            "holes": [iso_utc(h) for h in bounds["holes"]],
            "hours_per_local_date": hours,
            "units": snapshot["units"],
            "absent_optional": snapshot["absent_optional"],
            "route_version_used_for_points": asset.version,
            "points": points,
            "grid": [{k: v for k, v in row.items() if k != "values"} for row in snapshot["points"]],
            "distinct_grid_cells": len(cells),
            "limitations": [
                f"The five points fall in only {len(cells)} ERA5 grid cells. Points in one cell share the same precipitation.",
                *LIMITATIONS,
            ],
        },
    )
    manifest, again = load_replay(folder)
    if again != snapshot:
        raise SystemExit("stored replay does not load back identically")
    write_json(ROOT / "data" / "replay" / "current.json", {"replay_id": manifest["replay_id"]})
    print(replay_id, "stored and verified;", hours)


if __name__ == "__main__":
    try:
        main()
    except WeatherError as error:
        raise SystemExit(f"replay rejected: {error}") from None
