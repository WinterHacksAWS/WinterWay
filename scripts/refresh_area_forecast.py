"""Store one forecast for every forecast point of the current area and switch the local app to it:
python -m scripts.refresh_area_forecast

The same free Open-Meteo requests as the AWS job AreaForecastFn (backend/jobs/area_ingest.py), with its own
helpers: the model's two run-metadata files, every batch of at most 50 points with the pause that keeps under
the provider's points a minute (config/areas.json), then the run metadata again. If a run changed meanwhile it
starts again once; if it changes again nothing is stored. Every batch is checked and joined
(backend/io/area_snapshot.build_manifest), stored with its raw answer under data/area-forecasts/<area>/, and the
app switches to it only when all of it is good. Earlier forecasts are kept.

Needs the owner's yes each time (AD-13). It is not the AWS schedule, deploys nothing and opens no gate.
"""

import time
from datetime import UTC, datetime

from backend.domain.timing import IST
from backend.io import area_snapshot
from backend.io.area_asset import current_area, load_settings
from backend.io.open_meteo import CONFIG, WeatherError, coverage, request_url
from backend.jobs.area_ingest import area_points, pause_seconds
from backend.jobs.ingest import DEFAULT_ATTEMPTS, FetchError, fetch_with_retries, http_fetch, parse_model_runs
from scripts.common import ROOT

LIVE = CONFIG["live"]


def fetch(url: str) -> bytes:
    body, _ = fetch_with_retries(http_fetch, url, DEFAULT_ATTEMPTS, time.sleep, {"job": "refresh_area_forecast"})
    return body


def run_times() -> list[dict]:
    return parse_model_runs({url: fetch(url) for url in LIVE["run_metadata"]})


def main() -> None:
    settings = load_settings()
    area = current_area(ROOT / "data" / "areas", tuple(settings["road"]["classes"]))
    points = area_points(area)
    groups = area_snapshot.batches(points)
    wait = pause_seconds(settings)
    print(f"{area.version}: {len(points)} forecast points in {len(groups)} batches, {wait:.0f} s apart", flush=True)
    for round_ in (1, 2):
        before = run_times()
        payloads = []
        for i, group in enumerate(groups):
            if i:
                time.sleep(wait)
            url = request_url(LIVE, group, past_hours=LIVE["past_hours"], forecast_hours=LIVE["forecast_hours"])
            payloads.append(fetch(url))
            print(f"  batch {i + 1} of {len(groups)}: {len(group)} points", flush=True)
        fetched = datetime.now(UTC).replace(microsecond=0)
        after = run_times()
        if [r["run_started_utc"] for r in before] == [r["run_started_utc"] for r in after]:
            break
        if round_ == 2:
            raise SystemExit("the model run changed twice while fetching; nothing was stored")
        print("the model run changed while fetching; starting again once", flush=True)
    manifest, snapshot = area_snapshot.build_manifest(area.area_id, area.version, points, payloads, fetched, after, LIVE)
    root = ROOT / "data" / area_snapshot.FOLDER / area.area_id
    folder = area_snapshot.publish(root, payloads, manifest)
    pinned, _ = area_snapshot.current(root)  # Reads it back and checks it as the app does.
    bounds = coverage(snapshot)
    print(f"stored {folder.relative_to(ROOT).as_posix()} ({manifest['model_id']}, run {manifest['model_run_started_utc']})")
    print(f"forecast hours {bounds['start'].astimezone(IST):%d %b %H:%M} to {bounds['end'].astimezone(IST):%d %b %H:%M} India time")
    if pinned["snapshot_id"] != manifest["snapshot_id"]:
        print("a newer area forecast was already pinned; the app keeps that one")


if __name__ == "__main__":
    try:
        main()
    except (WeatherError, FetchError) as error:
        raise SystemExit(f"area forecast refused, nothing changed for the app: {getattr(error, 'code', error)}") from None
