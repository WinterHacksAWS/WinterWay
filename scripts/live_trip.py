"""M3 genuine LIVE trip (owner decision E3): python -m scripts.live_trip

Runs one real trip, Shimla to Narkanda and back, on the stored LIVE snapshot,
the real route and terrain, through the private path with the packaged
(approved, rule-free) release. No network use. Checks that:

- the response satisfies the contract and makes no exposure claim;
- the same trip gives identical IDs twice here and once on a clean copy of
  the repository files;
- one segment's entry, passage and exit times match a hand calculation from
  its chainage at 28 km/h, and its forecast inputs match the stored raw
  provider answer (PRD 6.2 lookups, recomputed independently here).

Writes docs/evidence/m3-genuine-live-trip.json and the full response beside it.
"""

import json
import shutil
import subprocess
import sys
import tempfile
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path

from backend.api.context import load_context, packaged_rules
from backend.api.contract import validator
from backend.domain.assess import assess
from backend.domain.models import TripInputs
from backend.domain.timing import iso_utc
from scripts.common import EVIDENCE, ROOT, sha256, write_json

HAND_CHECKED_SEGMENT = "r1.s010"  # chosen before the run: a mid-route NH-5 segment


def run(root: Path, departure: datetime, evaluated_at: datetime) -> dict:
    loaded = load_context(root / "data", "LIVE", packaged_rules())
    context = replace(loaded.context, evaluated_at=evaluated_at)
    result = assess(context, TripInputs("SHIMLA", "NARKANDA", departure, 120, None, "UNSPECIFIED"))
    validator("AssessResponse").validate(result)
    return result


def ids(result: dict) -> dict:
    return {"plan_id": result["plan_id"], "comparison_id": result["comparison_id"],
            "trace_ids": [t["trace_id"] for t in result["traces"]]}


def clean_copy_ids(departure: datetime, evaluated_at: datetime) -> dict:
    """The same trip from a fresh copy of the repository's files and the stored snapshot."""
    with tempfile.TemporaryDirectory(prefix="winterway-trip-") as name:
        copy = Path(name)
        listed = subprocess.run(["git", "ls-files", "-co", "--exclude-standard", "-z"], cwd=ROOT,
                                capture_output=True, check=True).stdout.decode().split("\0")
        for rel in filter(None, listed):
            source = ROOT / rel
            if source.is_file() and not rel.startswith(("data/research/", "data/raw/")):
                (copy / rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(source, copy / rel)
        shutil.copytree(ROOT / "data" / "live", copy / "data" / "live", dirs_exist_ok=True)
        done = subprocess.run(
            [sys.executable, "-m", "scripts.live_trip", "--ids-only", iso_utc(departure), iso_utc(evaluated_at)],
            cwd=copy, capture_output=True, text=True, check=True,
        )
        return json.loads(done.stdout.strip().splitlines()[-1])


def hand_check(result: dict, root: Path = ROOT) -> dict:
    """Recompute one segment's times and forecast inputs without the engine's code."""
    leg = result["outbound"]
    t = next(x for x in leg["traversals"] if x["segment_id"] == HAND_CHECKED_SEGMENT)
    start = datetime.fromisoformat(leg["departure_utc"].replace("Z", "+00:00"))
    at = lambda metres: start + timedelta(microseconds=round(metres * 3600 / 28000 * 1_000_000))
    times = {
        "entry_utc": iso_utc(at(t["start_chainage_m"])),
        "passage_utc": iso_utc(at(t["start_chainage_m"] + t["length_m"] / 2)),
        "exit_utc": iso_utc(at(t["end_chainage_m"])),
    }
    times_match = {k: times[k] == t[k] for k in times}

    pointer = json.loads((root / "data" / "live" / "current.json").read_text(encoding="utf-8"))
    folder = root / "data" / "live" / pointer["folder"]
    raw = json.loads((folder / "payload.json").read_bytes())
    point_ids = [p["weather_point_id"] for p in json.loads((folder / "manifest.json").read_text(encoding="utf-8"))["points"]]
    trace = next(x for x in result["traces"] if x["segment_id"] == HAND_CHECKED_SEGMENT and x["leg"] == "OUTBOUND")
    point = trace["source_point"]["weather_point_id"]
    hourly = raw[point_ids.index(point)]["hourly"]
    passage = datetime.fromisoformat(t["passage_utc"].replace("Z", "+00:00")).timestamp()
    hours = hourly["time"]
    before = max(h for h in hours if h <= passage)
    after = min(h for h in hours if h >= passage)

    def interpolated(name):
        a, b = hourly[name][hours.index(before)], hourly[name][hours.index(after)]
        return a if before == after else a + (b - a) * (passage - before) / (after - before)

    expected = {
        "temperature_2m": interpolated("temperature_2m"),
        "dew_point_2m": interpolated("dew_point_2m"),
        "precipitation": hourly["precipitation"][hours.index(after)],  # sum for the hour ending at or after passage
    }
    if "snowfall" in hourly:
        expected["snowfall"] = hourly["snowfall"][hours.index(after)]
    engine = {i["name"]: i["value"] for i in trace["inputs"]}
    values_match = {k: engine.get(k) is not None and abs(engine[k] - v) < 1e-9 for k, v in expected.items()}
    return {
        "segment_id": HAND_CHECKED_SEGMENT, "leg": "OUTBOUND", "weather_point": point,
        "times_engine": {k: t[k] for k in times}, "times_by_hand": times, "times_match": times_match,
        "raw_hours_used_utc": [iso_utc(datetime.fromtimestamp(before, UTC)), iso_utc(datetime.fromtimestamp(after, UTC))],
        "inputs_engine": {k: engine.get(k) for k in expected}, "inputs_from_raw": expected, "inputs_match": values_match,
        "raw_payload": (folder / "payload.json").relative_to(root).as_posix(),
        "all_match": all(times_match.values()) and all(values_match.values()),
    }


def no_exposure_claims(result: dict) -> bool:
    traversals = result["outbound"]["traversals"] + result["return"]["traversals"]
    return (
        result["exposure_assessment"] == "EXPOSURE_NOT_ASSESSED" and bool(result["exposure_notice"])
        and result["model_pass"] is False and result["status"] in ("INSUFFICIENT_DATA", "NOT_ADVISABLE_OFFICIAL")
        and {t["exposure_tier"] for t in traversals} == {"UNKNOWN"}
        and all(result[f] is None for f in ("distance_by_tier_m", "jrm", "overrun_result", "adjustment"))
    )


def main(argv: list[str]) -> None:
    if argv[:1] == ["--ids-only"]:
        departure, evaluated_at = (datetime.fromisoformat(a.replace("Z", "+00:00")) for a in argv[1:3])
        print(json.dumps(ids(run(ROOT, departure, evaluated_at))))
        return
    evaluated_at = datetime.now(UTC).replace(microsecond=0)
    departure = (evaluated_at + timedelta(hours=2)).replace(minute=0, second=0)
    first = run(ROOT, departure, evaluated_at)
    second = run(ROOT, departure, evaluated_at)
    copy_ids = clean_copy_ids(departure, evaluated_at)
    check = hand_check(first)
    body = (json.dumps(first, indent=1, ensure_ascii=False) + "\n").encode()
    (EVIDENCE / "m3-genuine-live-trip.response.json").write_bytes(body)
    report = {
        "stage": "M3 genuine LIVE trip (E3)",
        "evaluated_at_utc": iso_utc(evaluated_at),
        "departure_utc": iso_utc(departure),
        "trip": "SHIMLA to NARKANDA and back, stay 120 min, no delay",
        "context_id": first["context_id"],
        "ruleset_version": packaged_rules().version,
        "status": first["status"], "model_pass": first["model_pass"], "access_summary": first["access_summary"],
        "destination_arrival_utc": first["destination_arrival_utc"], "home_arrival_utc": first["home_arrival_utc"],
        "segments_per_leg": len(first["outbound"]["traversals"]),
        "no_exposure_claims": no_exposure_claims(first),
        "deterministic": {
            "same_ids_twice": ids(first) == ids(second),
            "same_response_twice": first == second,
            "same_ids_on_clean_copy": ids(first) == copy_ids,
            "plan_id": first["plan_id"], "comparison_id": first["comparison_id"],
        },
        "hand_check": check,
        "response_file": "docs/evidence/m3-genuine-live-trip.response.json",
        "response_sha256": sha256(body),
    }
    write_json(EVIDENCE / "m3-genuine-live-trip.json", report)
    ok = report["no_exposure_claims"] and all(v for k, v in report["deterministic"].items() if k.startswith("same")) and check["all_match"]
    print(json.dumps({"ok": ok, "status": first["status"], **{k: v for k, v in report["deterministic"].items() if k.startswith("same")},
                      "hand_check": check["all_match"]}))
    if not ok:
        raise SystemExit("genuine LIVE trip: a check failed")


if __name__ == "__main__":
    main(sys.argv[1:])
