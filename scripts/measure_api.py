"""Measure the API on this computer (PRD 15.1): python -m scripts.measure_api

Times the two operations on the stored LIVE data, in a new process (cold) and
repeated in one process (warm), and records answer sizes. Any attempt to use
the network fails the run, which proves an assessment calls no provider.
Writes docs/evidence/m6-local-measurements.json. It says nothing about Lambda.

python -m scripts.measure_api --area measures trips on other roads (E6, AP-20) the same way, on the built
area in data/areas: finding a road, its context and a trip result for the longest of a few known trips
up to 150 km, answer sizes, the largest memory the process used and the size of the Lambda bundles.
The area forecast is INVENTED (tests/area_testing.py) and lives in a temporary folder that is deleted
afterwards: the times do not depend on the forecast's values, and no number from it is reported.
Writes docs/evidence/area-local-measurements-<system>.json (windows, or linux in the Lambda container).
"""

import gzip
import json
import os
import platform
import socket
import statistics
import subprocess
import sys
import tempfile
import time
from datetime import timedelta
from pathlib import Path

from scripts.common import EVIDENCE, ROOT, write_json

STARTED = time.perf_counter()  # Before the API is imported (importing it is part of a cold start)
COLD_RUNS, WARM_RUNS = 5, 50


def no_network(*_args, **_kwargs):
    raise AssertionError("the API tried to use the network")


def measure(runs: int) -> dict:
    started = time.perf_counter()
    from backend.api.context import load_context, packaged_rules  # Importing is part of a cold start.
    from backend.api.handler import handle
    from backend.domain.timing import IST
    from scripts.local_api import PREVIEW

    data = ROOT / "data"
    fetched = load_context(data, "LIVE", packaged_rules()).context.forecast_fetched if runs > 1 else None
    times: dict[str, list[float]] = {"context": [], "assess": []}
    for _ in range(runs):
        begin = started if runs == 1 else time.perf_counter()
        status, context = handle("GET", "/v1/context", {"mode": "LIVE"}, b"", data, PREVIEW)
        times["context"].append((time.perf_counter() - begin) * 1000)
        assert status == 200, context
        if fetched is None:
            fetched = load_context(data, "LIVE", packaged_rules()).context.forecast_fetched
        leave = (fetched + timedelta(hours=2)).astimezone(IST)
        body = json.dumps({
            "schema_version": "ww.v1", "context_id": context["context_id"], "mode": "LIVE",
            "origin_waypoint_id": "SHIMLA", "destination_waypoint_id": "NARKANDA",
            "travel_date_local": leave.date().isoformat(), "departure_time_local": leave.strftime("%H:%M"),
            "timezone": "Asia/Kolkata", "stay_minutes": 120, "vehicle_class": "UNSPECIFIED", "selected_delay_min": 0,
        }).encode()
        begin = time.perf_counter()
        status, result = handle("POST", "/v1/assess", {}, body, data, PREVIEW, fetched + timedelta(minutes=30))
        times["assess"].append((time.perf_counter() - begin) * 1000)
        assert status == 200, result
    sizes = {}
    for name, answer in (("context", context), ("assess", result)):
        raw = json.dumps(answer, separators=(",", ":"), ensure_ascii=False).encode()
        sizes[name] = {"bytes": len(raw), "gzip_bytes": len(gzip.compress(raw))}
    return {"ms": times, "sizes": sizes}


def summary(values: list[float]) -> dict:
    ordered = sorted(values)
    return {"runs": len(ordered), "median_ms": round(statistics.median(ordered), 1), "slowest_ms": round(ordered[-1], 1)}


# Known places (docs/ANY_ROUTE_PLAN.md section 10, as tests/test_area_real.py) and trips to try for the
# longest one within the 150 km limit (AD-4).
PLACES = {
    "Shimla": (77.1734, 31.1048), "Narkanda": (77.4606, 31.2549), "Rampur": (77.6300, 31.4490),
    "Mandi": (76.9318, 31.7080), "Manali": (77.1887, 32.2432), "Kasauli": (76.9650, 30.8988), "Solan": (77.0967, 30.9045),
}
# Parwanoo comes from the area's own place list: Mandi to Parwanoo is 149.6 km (tests/test_area_real.py).
TRIPS = (("Shimla", "Narkanda"), ("Mandi", "Manali"), ("Shimla", "Rampur"), ("Kasauli", "Narkanda"),
         ("Mandi", "Parwanoo"), ("Solan", "Rampur"))
AREA_WARM_RUNS = 20
BUNDLES = ("build/lambda", ".aws-sam/build/CoreApiFn", ".aws-sam/build/ForecastIngestionFn", ".aws-sam/build/AreaForecastFn")


def peak_memory_mb() -> float:
    """The most memory this process has held so far (peak resident set), in MB."""
    try:
        import resource  # Linux, as on Lambda: kilobytes

        return round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1)
    except ImportError:
        import ctypes
        from ctypes import wintypes

        class Counters(ctypes.Structure):
            _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD)] + [
                (name, ctypes.c_size_t) for name in (
                    "PeakWorkingSetSize", "WorkingSetSize", "QuotaPeakPagedPoolUsage", "QuotaPagedPoolUsage",
                    "QuotaPeakNonPagedPoolUsage", "QuotaNonPagedPoolUsage", "PagefileUsage", "PeakPagefileUsage")]

        counters = Counters()
        counters.cb = ctypes.sizeof(counters)
        current = ctypes.windll.kernel32.GetCurrentProcess
        current.restype = wintypes.HANDLE
        info = ctypes.windll.psapi.GetProcessMemoryInfo
        info.argtypes = [wintypes.HANDLE, ctypes.POINTER(Counters), wintypes.DWORD]
        if not info(current(), ctypes.byref(counters), counters.cb):
            raise OSError("GetProcessMemoryInfo failed")
        return round(counters.PeakWorkingSetSize / 2**20, 1)


def sized(answer: dict) -> dict:
    raw = json.dumps(answer, separators=(",", ":"), ensure_ascii=False).encode()
    return {"bytes": len(raw), "gzip_bytes": len(gzip.compress(raw))}


class Refused(Exception):
    """The API refused the trip; carries its code (for example TRIP_LENGTH_UNSUPPORTED over 150 km)."""


def known_length(data: Path, origin: str, destination: str, now) -> float | str:
    try:
        return area_trip(data, origin, destination, now)["km"]
    except Refused as refused:
        return str(refused)


def position(data: Path, name: str) -> tuple[float, float]:
    if name in PLACES:
        return PLACES[name]
    from backend.io.area_asset import current_area, load_settings

    area = current_area(data / "areas", tuple(load_settings()["road"]["classes"]))
    found = [p for p in area.places if p["name"] == name]
    assert len(found) == 1, name
    return found[0]["lon_e7"] / 1e7, found[0]["lat_e7"] / 1e7


def area_trip(data: Path, origin: str, destination: str, now, timed: dict | None = None, started: float | None = None) -> dict:
    """Find the road, get its context and the trip result, as the website does; times in ms."""
    from backend.api.handler import handle
    from backend.domain.timing import IST
    from scripts.local_api import PREVIEW

    first = [started]  # The first request of a new process counts from the start, imports included.

    def call(name: str, path: str, body: dict) -> dict:
        begin = first.pop() if first and first[0] is not None else time.perf_counter()
        first.clear()
        status, answer = handle("POST", path, {}, json.dumps(body).encode(), data, PREVIEW, now)
        if timed is not None:
            timed.setdefault(name, []).append((time.perf_counter() - begin) * 1000)
        if status != 200:
            raise Refused(answer.get("code"))
        return answer

    found = call("routes", "/v1/routes", {
        "schema_version": "ww.v1", "mode": "LIVE",
        "origin": dict(zip(("lon", "lat"), position(data, origin))),
        "destination": dict(zip(("lon", "lat"), position(data, destination)))})
    option = next(o for o in found["options"] if o["selected"])
    context = call("context", "/v1/context", {"schema_version": "ww.v1", "mode": "LIVE", "route_key": option["route_key"]})
    ends = sorted(context["waypoints"], key=lambda w: w["chainage_m"])
    leave = (now + timedelta(hours=1, minutes=30)).astimezone(IST)
    result = call("assess", "/v1/assess", {
        "schema_version": "ww.v1", "context_id": context["context_id"], "mode": "LIVE",
        "origin_waypoint_id": ends[0]["waypoint_id"], "destination_waypoint_id": ends[-1]["waypoint_id"],
        "travel_date_local": leave.date().isoformat(), "departure_time_local": leave.strftime("%H:%M"),
        "timezone": "Asia/Kolkata", "stay_minutes": 120, "vehicle_class": "UNSPECIFIED", "selected_delay_min": 0,
        "route_key": option["route_key"]})
    return {"km": round(option["length_m"] / 1000, 1), "sizes": {"routes": sized(found), "context": sized(context), "assess": sized(result)}}


def area_cold(data: Path, origin: str, destination: str) -> dict:
    """In a new process: the first trip's three requests, the first counting the imports and loading the area."""
    from tests.area_testing import FETCHED

    timed: dict = {}
    trip = area_trip(data, origin, destination, FETCHED + timedelta(minutes=30), timed, started=STARTED)
    return {"ms": {name: values[0] for name, values in timed.items()}, "peak_memory_mb": peak_memory_mb(), "km": trip["km"]}


def folder_mb(folder: Path) -> float | None:
    if not folder.is_dir():
        return None
    return round(sum(f.stat().st_size for f in folder.rglob("*") if f.is_file()) / 2**20, 1)


def measure_area() -> dict:
    from backend.api import area_context
    from tests.area_testing import FETCHED, area_data

    with tempfile.TemporaryDirectory(prefix="winterway-measure-") as name:
        data = area_data(Path(name), fixture=ROOT / "data" / "areas")  # The real area; an invented forecast
        now = FETCHED + timedelta(minutes=30)
        lengths = {f"{a} to {b}": known_length(data, a, b, now) for a, b in TRIPS}
        allowed = [trip for trip in TRIPS if isinstance(lengths[f"{trip[0]} to {trip[1]}"], float)]
        longest = max(allowed,
                      key=lambda trip: lengths[f"{trip[0]} to {trip[1]}"])
        cold = [
            json.loads(subprocess.run(
                [sys.executable, "-m", "scripts.measure_api", "--area-cold", str(data), *longest],
                cwd=ROOT, capture_output=True, text=True, check=True).stdout)
            for _ in range(COLD_RUNS)
        ]
        area_context._contexts.clear()
        timed: dict = {}
        for _ in range(AREA_WARM_RUNS):
            trip = area_trip(data, *longest, now, timed)
        searches: list[float] = []
        for a, b in allowed:
            area_trip(data, a, b, now, (found := {}))
            searches += found["routes"]
    return {
        "what": "Trips on other roads (E6), the API called directly on one computer, without HTTP or Lambda. "
                "The area forecast was invented for timing only and deleted; no number from it is reported.",
        "system": f"{platform.system()}, Python {platform.python_version()}, {os.cpu_count()} logical processors",
        "provider_calls": 0,
        "trip_lengths_km": lengths,
        "measured_trip": {"from": longest[0], "to": longest[1], "km": lengths[f"{longest[0]} to {longest[1]}"]},
        "first_trip_in_a_new_process_ms": {
            step: summary([run["ms"][step] for run in cold]) for step in ("routes", "context", "assess")},
        "peak_memory_mb_new_process": max(run["peak_memory_mb"] for run in cold),
        "warm_ms": {step: summary(values) for step, values in timed.items()},
        "find_a_road_warm_all_trips_ms": summary(searches),
        "answer_sizes": trip["sizes"],
        "peak_memory_mb_after_all": peak_memory_mb(),
        "bundle_unpacked_mb": {folder: folder_mb(ROOT / folder) for folder in BUNDLES},
    }


def main(argv: list[str]) -> None:
    socket.socket.connect = no_network  # type: ignore[method-assign]
    socket.getaddrinfo = no_network
    if argv == ["--cold"]:
        print(json.dumps(measure(1)))
        return
    if argv[:1] == ["--area-cold"]:
        print(json.dumps(area_cold(Path(argv[1]), argv[2], argv[3])))
        return
    if argv == ["--area"]:
        report = measure_area()
        write_json(EVIDENCE / f"area-local-measurements-{platform.system().lower()}.json", report)
        print(json.dumps(report, indent=1))
        return
    cold = [
        json.loads(subprocess.run([sys.executable, "-m", "scripts.measure_api", "--cold"], cwd=ROOT, capture_output=True, text=True, check=True).stdout)
        for _ in range(COLD_RUNS)
    ]
    warm = measure(WARM_RUNS)
    report = {
        "what": "The API operations called directly on one Windows or Linux computer, without HTTP. Not a Lambda measurement.",
        "system": f"{platform.system()}, Python {platform.python_version()}",
        "provider_calls": 0,
        "first_context_in_a_new_process": summary([run["ms"]["context"][0] for run in cold]),
        "context": summary(warm["ms"]["context"]),
        "assess": summary(warm["ms"]["assess"]),
        "answer_sizes": warm["sizes"],
    }
    write_json(EVIDENCE / "m6-local-measurements.json", report)
    print(json.dumps(report, indent=1))


if __name__ == "__main__":
    main(sys.argv[1:])
