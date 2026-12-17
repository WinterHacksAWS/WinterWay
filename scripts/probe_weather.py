"""Check the live forecast source at all five points: python -m scripts.probe_weather

Asks once for all points and once for each point alone, validates both with the
same code the app uses, and records what the provider really returned in
docs/evidence/m2-weather-probe.json.
"""

import json
from datetime import UTC, datetime

from backend.domain.timing import iso_ist, iso_utc
from backend.io.open_meteo import CONFIG, WeatherError, coverage, normalise, request_url, snapshot_id
from backend.io.route_asset import current_route, load_mapping
from backend.io.snapshot import build_manifest, publish_snapshot
from scripts.common import EVIDENCE, ROOT, ROUTES, fetch, sha256, write_json

LIVE = CONFIG["live"]


def run_times() -> list[dict]:
    """When the provider's current model runs started and became available."""
    rows = []
    for url in LIVE["run_metadata"]:
        meta = json.loads(fetch(url))
        at = {k: datetime.fromtimestamp(meta[k], UTC) for k in ("last_run_initialisation_time", "last_run_availability_time")}
        rows.append(
            {
                "source": url,
                "run_started_utc": iso_utc(at["last_run_initialisation_time"]),
                "run_available_utc": iso_utc(at["last_run_availability_time"]),
                "update_interval_hours": meta["update_interval_seconds"] / 3600,
            }
        )
    return rows


def main() -> None:
    asset = current_route(ROUTES)
    mapping = load_mapping(ROUTES / asset.version, asset)
    points = list(mapping.points)
    period = {"past_hours": LIVE["past_hours"], "forecast_hours": LIVE["forecast_hours"]}

    url = request_url(LIVE, points, **period)
    body = fetch(url)
    fetched = datetime.now(UTC).replace(microsecond=0)
    runs = run_times()
    manifest, snapshot = build_manifest(body, points, fetched, runs)
    publish_snapshot(ROOT / "data" / "live", body, manifest)  # Keeps the raw answer.
    retrieved = iso_utc(fetched)
    bounds = coverage(snapshot)

    differences = {}
    for row, point in zip(snapshot["points"], points):
        alone = normalise([json.loads(fetch(request_url(LIVE, [point], **period)))], [point], LIVE)
        single = alone["points"][0]
        differences[point["weather_point_id"]] = {
            "same_grid_cell": single["returned_lon_lat"] == row["returned_lon_lat"],
            "same_hours": alone["times_unix"] == snapshot["times_unix"],
            "differing_values": sum(
                a != b for v in row["values"] for a, b in zip(row["values"][v], single["values"][v])
            ),
        }

    cells = {}
    for row in snapshot["points"]:
        cells.setdefault(str(row["returned_lon_lat"]), []).append(row["weather_point_id"])

    write_json(
        EVIDENCE / "m2-weather-probe.json",
        {
            "retrieved_utc": retrieved,
            "route_version": asset.version,
            "mapping_version": mapping.version,
            "request": url,
            "response_sha256": sha256(body),
            "snapshot_id": snapshot_id(snapshot),
            "model_id": snapshot["model_id"],
            "model_runs": runs,
            "model_run_started_utc": manifest["model_run_started_utc"],
            "units": snapshot["units"],
            "absent_optional": snapshot["absent_optional"],
            "hours_returned": len(snapshot["times_unix"]),
            "first_hour_utc": iso_utc(bounds["start"]),
            "last_hour_utc": iso_utc(bounds["end"]),
            "last_hour_ist": iso_ist(bounds["end"]),
            "holes": [iso_utc(h) for h in bounds["holes"]],
            "points": [{k: v for k, v in row.items() if k != "values"} for row in snapshot["points"]],
            "distinct_grid_cells": len(cells),
            "points_sharing_a_cell": [names for names in cells.values() if len(names) > 1],
            "batch_compared_with_single_requests": differences,
        },
    )
    print(json.dumps(differences))


if __name__ == "__main__":
    try:
        main()
    except WeatherError as error:
        raise SystemExit(f"weather source rejected: {error}") from None
