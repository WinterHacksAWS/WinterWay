"""Store the January 2026 reanalysis candidate: python -m scripts.import_replay

Writes data/replay/<replay_id>/ with the provider's exact answer and a manifest.
The manifest stays CANDIDATE: accepting a replay needs approved exposure rules
and a real run of the trip engine (PRD 6.4).
"""

import json

from backend.io.open_meteo import CONFIG, WeatherError, date_period, normalise, request_url, snapshot_id
from backend.io.replay import FORMAT, current_replay, describe, load_replay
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
    snapshot = normalise(json.loads(body), points, REPLAY, date_period(first, last))
    described = describe(snapshot, REPLAY["local_dates"])
    hours = described["hours_per_local_date"]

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
            **described,
            "route_version_used_for_points": asset.version,
            "points": points,
            "limitations": [
                f"The five points fall in only {described['distinct_grid_cells']} ERA5 grid cells. Points in one cell share the same precipitation.",
                *LIMITATIONS,
            ],
        },
    )
    manifest, again = load_replay(folder)
    if again != snapshot:
        raise SystemExit("stored replay does not load back identically")
    pin = sha256((folder / "manifest.json").read_bytes())
    write_json(ROOT / "data" / "replay" / "current.json", {"replay_id": manifest["replay_id"], "manifest_sha256": pin})
    current_replay(ROOT / "data" / "replay")
    print(replay_id, "stored and verified;", hours)


if __name__ == "__main__":
    try:
        main()
    except WeatherError as error:
        raise SystemExit(f"replay rejected: {error}") from None
