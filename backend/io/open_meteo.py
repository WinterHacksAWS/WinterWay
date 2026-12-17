"""Open-Meteo requests and strict validation of what comes back (PRD 6.1).

Used for both the live forecast and historical replay, so the two can only
differ in their data. Bad shape, order or units reject the whole batch. A
single missing value is kept as a gap, never filled in.
"""

import hashlib
import json
import math
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urlencode

from backend.domain.weather import HOUR, PointWeather

FORMAT = "ww.weather.v1"
CONFIG = json.loads(
    (Path(__file__).resolve().parents[2] / "config" / "weather.json").read_text(encoding="utf-8")
)
UNITS = CONFIG["units"]
REQUIRED = tuple(v for v in UNITS if v not in CONFIG["optional"])
_PLAUSIBLE = {
    "temperature_2m": (-60, 60),
    "dew_point_2m": (-80, 60),
    "precipitation": (0, 500),
    "snowfall": (0, 500),
}


class WeatherError(ValueError):
    """The provider's answer cannot be used. `code` is safe to log and show."""

    def __init__(self, code: str, detail: str):
        super().__init__(f"{code}: {detail}")
        self.code = code


def request_url(source: dict, points: list[dict], **period) -> str:
    """One batch for all points, in order, from one named model."""
    query = {
        "latitude": ",".join(f"{p['lat']:.7f}" for p in points),
        "longitude": ",".join(f"{p['lon']:.7f}" for p in points),
        "models": source["model"],
        "hourly": ",".join(UNITS),
        "timezone": "GMT",
        "timeformat": "unixtime",
        "temperature_unit": "celsius",
        "precipitation_unit": "mm",
        **period,
    }
    return f"{source['endpoint']}?{urlencode(query, safe=',')}"


def normalise(payload: object, points: list[dict], source: dict) -> dict:
    """Check a batch against the request and return the snapshot content.

    The provider does not echo the model name, so the snapshot records the
    requested one and the returned grid position is checked instead.
    """
    if isinstance(payload, dict) and payload.get("error"):
        raise WeatherError("PROVIDER_ERROR", str(payload.get("reason")))
    if not isinstance(payload, list) or len(payload) != len(points):
        raise WeatherError("WRONG_LOCATION_COUNT", f"expected {len(points)} locations")

    times = payload[0].get("hourly", {}).get("time")
    _check_times(times)
    absent = [v for v in CONFIG["optional"] if all(_is_absent(p, v) for p in payload)]
    units = {name: unit for name, unit in UNITS.items() if name not in absent}

    rows = []
    for index, (location, point) in enumerate(zip(payload, points)):
        name = point["weather_point_id"]
        if location.get("location_id", 0) != index:
            raise WeatherError("WRONG_ORDER", f"{name} is not at position {index}")
        if location.get("utc_offset_seconds") != 0:
            raise WeatherError("WRONG_TIMEZONE", f"{name} is not in UTC")
        hourly, returned_units = location["hourly"], location["hourly_units"]
        if hourly["time"] != times:
            raise WeatherError("BAD_TIMES", f"{name} has different hours")
        if returned_units.get("time") != "unixtime":
            raise WeatherError("WRONG_UNITS", f"{name} time is {returned_units.get('time')}")

        values = {}
        for variable, unit in units.items():
            column = hourly.get(variable)
            if _is_absent(location, variable):
                raise WeatherError("MISSING_REQUIRED", f"{variable} has no data at {name}")
            if returned_units.get(variable) != unit:
                raise WeatherError("WRONG_UNITS", f"{variable} is {returned_units.get(variable)}")
            _check_column(variable, column, len(times), name)
            values[variable] = column

        offset = distance_km(point["lon"], point["lat"], location["longitude"], location["latitude"])
        if offset > source["max_grid_offset_km"]:
            raise WeatherError("GRID_TOO_FAR", f"{name} was answered from {offset:.0f} km away")
        rows.append(
            {
                "weather_point_id": name,
                "requested_lon_lat": [point["lon"], point["lat"]],
                "returned_lon_lat": [location["longitude"], location["latitude"]],
                "grid_offset_km": round(offset, 1),
                "elevation_m": location["elevation"],
                "values": values,
            }
        )

    snapshot = {
        "format": FORMAT,
        "provider": CONFIG["provider"],
        "model_id": source["model"],
        "units": units,
        "absent_optional": absent,
        "times_unix": times,
        "points": rows,
    }
    coverage(snapshot)  # Raises when no hour is usable everywhere.
    return snapshot


def snapshot_id(snapshot: dict) -> str:
    """Name a snapshot by its content, so identical data always has the same ID."""
    canonical = json.dumps(snapshot, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    first = datetime.fromtimestamp(snapshot["times_unix"][0], UTC)
    digest = hashlib.sha256(canonical.encode()).hexdigest()
    return f"{snapshot['model_id']}-{first:%Y%m%dT%H}Z-{digest[:12]}"


def series(snapshot: dict) -> dict[str, PointWeather]:
    times = [datetime.fromtimestamp(t, UTC) for t in snapshot["times_unix"]]
    return {
        p["weather_point_id"]: PointWeather(p["weather_point_id"], times, p["values"])
        for p in snapshot["points"]
    }


def coverage(snapshot: dict) -> dict:
    """First and last hour with every required value at every point, plus holes between."""
    usable = [
        datetime.fromtimestamp(t, UTC)
        for i, t in enumerate(snapshot["times_unix"])
        if all(p["values"][v][i] is not None for p in snapshot["points"] for v in REQUIRED)
    ]
    if not usable:
        raise WeatherError("NO_COMMON_COVERAGE", "no hour has every required value")
    holes, expected = [], usable[0]
    for hour in usable:
        while expected < hour:
            holes.append(expected)
            expected += HOUR
        expected = hour + HOUR
    return {"start": usable[0], "end": usable[-1], "holes": holes}


def distance_km(lon1: float, lat1: float, lon2: float, lat2: float) -> float:
    """Great-circle distance, precise enough to judge a grid cell."""
    a, b = math.radians(lat1), math.radians(lat2)
    h = (
        math.sin((b - a) / 2) ** 2
        + math.cos(a) * math.cos(b) * math.sin(math.radians(lon2 - lon1) / 2) ** 2
    )
    return 2 * 6371.0088 * math.asin(math.sqrt(h))


def _is_absent(location: dict, variable: str) -> bool:
    column = location.get("hourly", {}).get(variable)
    return not column or all(v is None for v in column)


def _check_times(times: object) -> None:
    if not isinstance(times, list) or not times:
        raise WeatherError("BAD_TIMES", "no hours returned")
    if any(type(t) is not int or t % 3600 for t in times):
        raise WeatherError("BAD_TIMES", "timestamps are not whole UTC hours")
    if any(b <= a for a, b in zip(times, times[1:])):
        raise WeatherError("BAD_TIMES", "timestamps repeat or go backwards")


def _check_column(variable: str, column: list, expected: int, point: str) -> None:
    if len(column) != expected:
        raise WeatherError("LENGTH_MISMATCH", f"{variable} at {point} has {len(column)} values")
    low, high = _PLAUSIBLE[variable]
    for value in column:
        if value is None:
            continue
        if type(value) not in (int, float) or not low <= value <= high:
            raise WeatherError("BAD_VALUE", f"{variable} at {point} is {value!r}")
