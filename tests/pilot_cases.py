"""AP-02: the stored Shimla-Narkanda trip, fixed so that any change to its answers is seen (AT-01).

The cases run the public path on the real stored road, terrain, notices and LIVE forecast in data/,
with a fixed server clock. tests/update_pilot.py writes their answers to tests/fixtures/pilot/;
tests/test_pilot_unchanged.py checks that the code still gives them.

Only fields added by exception E6, all optional, may appear in a newer answer. Nothing else may change,
the context ID included.
"""

import copy
import json
import shutil
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = Path(__file__).resolve().parent / "fixtures" / "pilot"
# 21:30 in India on 18 December 2026, 35 minutes after the stored forecast was fetched. The forecast
# covers 18 December 15:00 UTC to 20 December 15:00 UTC.
CLOCK = datetime(2026, 12, 18, 16, 0, tzinfo=UTC)
# That forecast, which stays in data/live. The answers were recorded with it, so a newer forecast
# stored later must not change them.
PILOT_FORECAST = {
    "folder": "gfs_global-20261218T11Z-d56f89d1d4df/2026-12-18T152514Z",
    "manifest_sha256": "e6d6aef110933860468b692485dc4fccb4f798cfbcde700a4350a2612baa7a71",
}
STORED = ("route", "terrain", "evidence", "live", "replay")


def stored_data(data: Path) -> Path:
    """A copy of the stored data in `data`, with data/live pointing at the forecast the answers were recorded with."""
    for folder in STORED:
        shutil.copytree(ROOT / "data" / folder, data / folder)
    (data / "live" / "current.json").write_text(json.dumps(PILOT_FORECAST, indent=2) + "\n", encoding="utf-8")
    return data


def _trip(origin, destination, day, at, stay, delay=0, minimum=None):
    request = {
        "schema_version": "ww.v1", "context_id": None, "mode": "LIVE",
        "origin_waypoint_id": origin, "destination_waypoint_id": destination,
        "travel_date_local": day, "departure_time_local": at, "timezone": "Asia/Kolkata",
        "stay_minutes": stay, "vehicle_class": "UNSPECIFIED", "selected_delay_min": delay,
    }
    if minimum is not None:
        request["minimum_stay_minutes"] = minimum
    return request


CASES = {
    "outbound-full": _trip("SHIMLA", "NARKANDA", "2026-12-19", "09:00", 120),
    "reverse-direction": _trip("NARKANDA", "SHIMLA", "2026-12-19", "10:00", 120),
    "part-of-the-road": _trip("KUFRI", "THEOG", "2026-12-19", "08:30", 60),
    "short-stay": _trip("SHIMLA", "NARKANDA", "2026-12-19", "12:00", 15),
    "long-stay": _trip("SHIMLA", "MATIANA", "2026-12-19", "07:00", 240, minimum=60),
    "delayed": _trip("DHALLI", "NARKANDA", "2026-12-19", "09:00", 90, delay=60),
    "past-the-forecast": _trip("SHIMLA", "NARKANDA", "2026-12-20", "18:00", 120),
}

# Optional fields that exception E6 adds to existing shapes (ANY_ROUTE_PRD section 9). An older answer
# lacks them; a newer one may have them. Nothing else is allowed to differ.
E6_FIELDS = {
    "context": {"route_summary"},
    "capabilities": {"any_route"},
    "segment": {"road_label", "tunnel_m"},
    "weather_point": {"name"},
}


def without_e6_fields(kind: str, answer: dict) -> dict:
    """A copy of an answer with only the fields that existed before E6."""
    out = copy.deepcopy(answer)
    if kind == "context":
        for name in E6_FIELDS["context"]:
            out.pop(name, None)
        for name in E6_FIELDS["capabilities"]:
            out.get("capabilities", {}).pop(name, None)
        for segment in out.get("segments", []):
            for name in E6_FIELDS["segment"]:
                segment.pop(name, None)
        for point in out.get("weather_points", []):
            for name in E6_FIELDS["weather_point"]:
                point.pop(name, None)
    return out


# The same limitation in the words of E9.
REWORDED = {
    "No official road source is connected, so road access is unverified.":
        "No road notice is on record for this road. Himachal Pradesh publishes no live feed of closures.",
}


def comparable(kind: str, answer: dict) -> dict:
    """An answer as the reference check compares it: without E6 fields, numbers to 9 decimal places, and
    each trace ID replaced by its order of appearance, so traversals must still point at the same traces.

    The sun's position comes from the system's maths library, so its last digit differs between
    computers (Windows here, Linux and Windows Server on CI), and so do the trace IDs, which hash it.
    """
    ids: dict[str, str] = {}

    def walk(value, key=None):
        if isinstance(value, float):
            return round(value, 9)
        if isinstance(value, dict):
            return {k: walk(value[k], k) for k in sorted(value)}
        if isinstance(value, list):
            return [walk(v) for v in value]
        if key == "trace_id":
            return ids.setdefault(value, f"trace-{len(ids)}")
        return REWORDED.get(value, value) if isinstance(value, str) else value

    return walk(without_e6_fields(kind, answer))


def run(data: Path, handle) -> dict[str, tuple[int, dict]]:
    """Every answer for the cases, by name, through `handle` (backend.api.handler.handle)."""
    status, context = handle("GET", "/v1/context", {"mode": "LIVE"}, b"", data)
    answers = {"context": (status, context)}
    for name, request in CASES.items():
        body = dict(request, context_id=context["context_id"])
        answers[name] = handle("POST", "/v1/assess", {}, json.dumps(body).encode(), data, now=CLOCK)
    return answers


def render(answer: tuple[int, dict]) -> str:
    status, body = answer
    return json.dumps({"status": status, "body": body}, indent=1, sort_keys=True, ensure_ascii=False) + "\n"
