"""M3 stage 11, internal LIVE check (owner decisions D13, E3): python -m scripts.live_check

Fetches ONE live forecast for the five weather points (one batch request and
the two model-run metadata files), stores it with its raw answer under
data/live/, then checks the LIVE path on this PC with the packaged rules:
freshness when checked and beyond the approved limits, the coverage window,
and that past and out-of-coverage departures are refused. Writes
docs/evidence/m3-stage11-live-check.json. Nothing is deployed; the public
gate is not touched.
"""

import json
import sys
from dataclasses import replace
from datetime import UTC, datetime, timedelta

from backend.api.boundary import ApiError, assess_public
from backend.api.context import load_context, packaged_rules
from backend.api.gates import public_not_assessed_allowed
from backend.domain.freshness import MAX_FETCH_AGE, effective_freshness
from backend.domain.timing import IST, iso_utc
from backend.io.open_meteo import CONFIG, WeatherError, request_url
from backend.io.route_asset import current_route, load_mapping
from backend.io.snapshot import build_manifest, publish_snapshot
from scripts.common import EVIDENCE, ROOT, ROUTES, fetch, sha256, write_json
from scripts.probe_weather import run_times

LIVE = CONFIG["live"]


def refusal(call) -> dict:
    try:
        call()
    except ApiError as error:
        return {"status": error.status, "code": error.body["code"], "field": error.body["field"]}
    return {"status": None, "code": "NOT_REFUSED", "field": None}


def request(loaded, when_utc: datetime) -> dict:
    local = when_utc.astimezone(IST)
    return {
        "schema_version": "ww.v1", "context_id": loaded.context.context_id, "mode": "LIVE",
        "origin_waypoint_id": "SHIMLA", "destination_waypoint_id": "NARKANDA",
        "travel_date_local": local.date().isoformat(), "departure_time_local": local.strftime("%H:%M"),
        "timezone": "Asia/Kolkata", "stay_minutes": 120, "selected_delay_min": 0, "vehicle_class": "UNSPECIFIED",
    }


def fetch_once() -> dict:
    """The only network use: one batch forecast and the two run-metadata files (D13)."""
    asset = current_route(ROUTES)
    points = list(load_mapping(ROUTES / asset.version, asset).points)
    url = request_url(LIVE, points, past_hours=LIVE["past_hours"], forecast_hours=LIVE["forecast_hours"])
    body = fetch(url)
    fetched = datetime.now(UTC).replace(microsecond=0)
    runs = run_times()
    manifest, snapshot = build_manifest(body, points, fetched, runs)
    folder = publish_snapshot(ROOT / "data" / "live", body, manifest)  # keeps the raw answer (L10)
    return {"request": url, "fetched_utc": iso_utc(fetched), "model_runs": runs,
            "snapshot_folder": folder.relative_to(ROOT).as_posix(), "raw_payload_sha256": sha256(body),
            "snapshot_id": manifest["snapshot_id"], "model_id": snapshot["model_id"],
            "absent_optional": snapshot["absent_optional"]}


def check(data_dir, rules, now: datetime) -> dict:
    """Stage 11 checks on the stored LIVE snapshot, with no network use."""
    loaded = load_context(data_dir, "LIVE", rules)
    fetched = loaded.context.forecast_fetched
    context = replace(loaded.context, evaluated_at=now)
    stale_at = fetched + MAX_FETCH_AGE + timedelta(seconds=1)
    start, end = loaded.hours[0], loaded.hours[-1]
    next_hour = (now + timedelta(hours=2)).replace(minute=0, second=0, microsecond=0)
    checks = {
        "freshness_when_checked": effective_freshness(context).value,
        "freshness_just_after_7_hours": effective_freshness(replace(loaded.context, evaluated_at=stale_at)).value,
        "past_departure": refusal(lambda: assess_public(request(loaded, now - timedelta(hours=1)), loaded.context, now)),
        "departure_after_coverage": refusal(lambda: assess_public(request(loaded, end + timedelta(days=1)), loaded.context, now)),
        "valid_departure_on_the_public_path": refusal(lambda: assess_public(request(loaded, next_hour), loaded.context, now)),
    }
    expected = {
        "freshness_when_checked": "FRESH",
        "freshness_just_after_7_hours": "STALE",
        "past_departure": "VALIDATION_ERROR",
        "departure_after_coverage": "VALIDATION_ERROR",
        "valid_departure_on_the_public_path": "RULES_NOT_PUBLISHABLE",  # gate closed (E2 condition 5)
    }
    got = {k: (v if isinstance(v, str) else v["code"]) for k, v in checks.items()}
    return {
        "checked_utc": iso_utc(now),
        "context_id": loaded.context.context_id,
        "ruleset_version": rules.version,
        "exposure_assessment": loaded.response["exposure_assessment"],
        "public_gate_open": public_not_assessed_allowed(),
        "coverage": {
            "offered_hours_utc": [iso_utc(start), iso_utc(end)],
            "complete_data_utc": [loaded.response["data_start_utc"], loaded.response["data_end_utc"]],
            "local_dates": loaded.response["local_dates"],
            "gap_flags": loaded.response["gap_flags"],
        },
        "checks": checks,
        "expected": expected,
        "all_as_expected": got == expected,
    }


def main(argv: list[str]) -> None:
    fetched = fetch_once() if "--no-fetch" not in argv else {"note": "checks re-run on the stored snapshot; no fetch"}
    result = check(ROOT / "data", packaged_rules(), datetime.now(UTC))
    report = {"stage": "M3 stage 11, internal LIVE check (E3)", **fetched, **result}
    write_json(EVIDENCE / "m3-stage11-live-check.json", report)
    print(json.dumps({"all_as_expected": result["all_as_expected"], **{k: (v if isinstance(v, str) else v["code"]) for k, v in result["checks"].items()}}))
    if not result["all_as_expected"]:
        raise SystemExit("stage 11: a check did not give the expected result")


if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except WeatherError as error:
        raise SystemExit(f"weather source rejected: {error}") from None
