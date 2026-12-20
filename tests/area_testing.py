"""Helpers for testing trips on other roads (E6): a data folder with the tiny MADE-UP area and an
INVENTED area forecast. The forecast numbers are made up for tests and never leave tests/ or a temporary
folder; nothing here fetches anything.
"""

import json
import shutil
from datetime import UTC, datetime, timedelta
from pathlib import Path

from backend.io import area_snapshot
from backend.io.open_meteo import CONFIG
from tests.make_tiny_area import FIXTURE
from tests.pilot_cases import ROOT

HOUR = timedelta(hours=1)
FETCHED = datetime(2026, 12, 18, 15, 25, 14, tzinfo=UTC)  # the stored live forecast's fetch time
STORED = ("route", "terrain", "evidence", "live", "replay")
SOURCE = CONFIG["live"]


def invented_payload(points: list[dict], fetched: datetime, temperature: float = -2.0, gap: tuple[int, int] | None = None) -> bytes:
    """An answer shaped like Open-Meteo's for these points, with made-up, steady values.

    `gap` = (location index, hour index) leaves one temperature missing.
    """
    first = fetched.replace(minute=0, second=0, microsecond=0) - SOURCE["past_hours"] * HOUR
    times = [int((first + k * HOUR).timestamp()) for k in range(SOURCE["past_hours"] + SOURCE["forecast_hours"])]
    answer = []
    for index, point in enumerate(points):
        temperatures = [round(temperature - 0.1 * (k % 5), 1) for k in range(len(times))]
        if gap and gap[0] == index:
            temperatures[gap[1]] = None
        answer.append({
            "latitude": round(point["lat"], 2), "longitude": round(point["lon"], 2), "elevation": 2000.0,
            "location_id": index, "utc_offset_seconds": 0,
            "hourly_units": {"time": "unixtime", "temperature_2m": "°C", "dew_point_2m": "°C", "precipitation": "mm", "snowfall": "cm"},
            "hourly": {
                "time": times, "temperature_2m": temperatures, "dew_point_2m": [-6.0] * len(times),
                "precipitation": [0.0] * len(times), "snowfall": [0.0] * len(times),
            },
        })
    return json.dumps(answer).encode()


def model_runs(fetched: datetime) -> list[dict]:
    started = fetched.replace(hour=fetched.hour - fetched.hour % 6, minute=0, second=0, microsecond=0) - 6 * HOUR
    return [
        {"source": url, "run_started_utc": started.strftime("%Y-%m-%dT%H:%M:%SZ"),
         "run_available_utc": (started + 5 * HOUR).strftime("%Y-%m-%dT%H:%M:%SZ"), "update_interval_hours": 6.0}
        for url in SOURCE["run_metadata"]
    ]


def area_points(area) -> list[dict]:
    return [{"weather_point_id": p["weather_point_id"], "lon": p["lon_e7"] / 1e7, "lat": p["lat_e7"] / 1e7} for p in area.points]


def publish_invented_forecast(data: Path, area, fetched: datetime = FETCHED, **values) -> Path:
    points = area_points(area)
    payloads = [invented_payload(group, fetched, **values) for group in area_snapshot.batches(points)]
    manifest, _ = area_snapshot.build_manifest(area.area_id, area.version, points, payloads, fetched, model_runs(fetched))
    return area_snapshot.publish(data / area_snapshot.FOLDER / area.area_id, payloads, manifest)


def area_data(tmp_path: Path, forecast: bool = True, fixture: Path = FIXTURE) -> Path:
    """A data folder: the stored road as it is, the tiny made-up area as data/areas, and an invented forecast."""
    from backend.io.area_asset import current_area, load_settings

    data = tmp_path / "data"
    for folder in STORED:
        shutil.copytree(ROOT / "data" / folder, data / folder)
    shutil.copytree(fixture, data / "areas")
    if forecast:
        area = current_area(data / "areas", tuple(load_settings()["road"]["classes"]))
        publish_invented_forecast(data, area)
    return data


def open_area_gate(monkeypatch) -> None:
    """Open the any-route gate for one test only. The file in config/ stays closed."""
    from backend.api import gates

    real = gates.load_json("config", "release_gates.json")
    opened = {**real, "any_route_public": {**real["any_route_public"], "open": True}}
    monkeypatch.setattr(gates, "load_json", lambda *a: opened)
