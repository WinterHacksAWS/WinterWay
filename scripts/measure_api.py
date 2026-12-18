"""Measure the API on this computer (PRD 15.1): python -m scripts.measure_api

Times the two operations on the stored LIVE data, in a new process (cold) and
repeated in one process (warm), and records answer sizes. Any attempt to use
the network fails the run, which proves an assessment calls no provider.
Writes docs/evidence/m6-local-measurements.json. It says nothing about Lambda.
"""

import gzip
import json
import platform
import socket
import statistics
import subprocess
import sys
import time
from datetime import timedelta

from scripts.common import EVIDENCE, ROOT, write_json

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


def main(argv: list[str]) -> None:
    socket.socket.connect = no_network  # type: ignore[method-assign]
    socket.getaddrinfo = no_network
    if argv == ["--cold"]:
        print(json.dumps(measure(1)))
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
