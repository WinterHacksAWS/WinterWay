"""M3 stage 8: contexts from stored data, the day outlook and data isolation (R04, R05, R13, T04, T05).

The road and terrain are real. Every weather value on them here is MADE UP, and
so is every threshold, so nothing in this file says anything about the road. The
stored January replay is only ever read with the archived rule-free release.
"""

import copy
import hashlib
import json
import shutil
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta

import pytest

from backend.api.boundary import ApiError, assess_public
from backend.api.context import context_public, load_context, load_public
from backend.api.contract import validator
from backend.domain.assess import assess
from backend.domain.c1 import load_rules, readings_at, evaluate
from backend.domain.models import Tier, TripInputs
from backend.domain.outlook import day_outlook
from backend.domain.timing import IST, iso_utc
from backend.io.open_meteo import CONFIG, series
from backend.io.replay import current_replay
from backend.io.snapshot import build_manifest, current_snapshot, publish_snapshot
from scripts.common import ROOT
from scripts.publish_records import publish
from tests.conftest import not_assessed_rules

DATA = ROOT / "data"
LIVE = CONFIG["live"]
REPLAY_MANIFEST, _ = current_replay(DATA / "replay")
STORED = json.loads((DATA / "replay" / REPLAY_MANIFEST["replay_id"] / "payload.json").read_bytes())
POINTS = REPLAY_MANIFEST["points"]
NAMES = [p["weather_point_id"] for p in POINTS]
FETCHED = datetime(2026, 1, 1, 2, tzinfo=UTC)  # 07:30 in India.


def condition(name, op, threshold, unit):
    return {"input": name, "operator": op, "threshold": threshold, "unit": unit}


def sample_rules(publishable=False, limit=2.5):
    """TEST VALUES ONLY. Point 1 has 1 degree, point 5 has 5, so `limit` splits them."""
    body = {
        "format": "ww.rules.v1", "ruleset_id": "TEST-ONLY", "publishable": publishable,
        "release": "RULES" if publishable else "DRAFT",
        "approval": {"approved_by": "TEST", "approved_utc": "2026-01-01T00:00:00Z"} if publishable else None,
        "required_inputs": ["temperature_2m", "dew_point_2m", "precipitation"], "optional_inputs": ["snowfall"],
        "rules": [{"rule_id": "TEST-cold", "tier": "MODERATE", "explanation": "TEST.", "rationale": "test",
                   "falsified_by": "test", "when": [condition("temperature_2m", "<=", limit, "°C")]}],
        "default": {"rule_id": "TEST-default", "explanation": "TEST."},
    }
    data = json.dumps(body).encode()
    return load_rules(data, (hashlib.sha256(data).hexdigest(),))


def payload(fetched=FETCHED, hours=102, holes=(), snow=()) -> bytes:
    """A made-up answer: constant weather, one temperature per point, and snow every hour at the points in `snow`."""
    first = fetched.replace(minute=0) - timedelta(hours=LIVE["past_hours"])
    body = copy.deepcopy(STORED)
    for index, (name, location) in enumerate(zip(NAMES, body)):
        temperature = [float(index + 1)] * hours
        for point, hour in holes:
            if point == name:
                temperature[int((hour - first) / timedelta(hours=1))] = None
        snowing = name in snow
        location["hourly"] = {
            "time": [int(first.timestamp()) + 3600 * i for i in range(hours)],
            "temperature_2m": temperature, "dew_point_2m": [-1.0] * hours,
            "precipitation": [0.3 if snowing else 0.0] * hours, "snowfall": [0.21 if snowing else 0.0] * hours,
        }
    return json.dumps(body).encode()


def store_weather(data, fetched=FETCHED, run_age_hours=8, **changes):
    runs = [
        {"source": url, "run_started_utc": iso_utc(fetched - timedelta(hours=run_age_hours)),
         "run_available_utc": iso_utc(fetched - timedelta(hours=3))}
        for url in LIVE["run_metadata"]
    ]
    content = payload(fetched, **changes)
    manifest, _ = build_manifest(content, POINTS, fetched, runs)
    publish_snapshot(data / "live", content, manifest)


@pytest.fixture
def data(tmp_path):
    for part in ("route", "terrain", "evidence", "replay"):
        shutil.copytree(DATA / part, tmp_path / part)
    store_weather(tmp_path)
    return tmp_path


def request(loaded, **changes):
    return {
        "schema_version": "ww.v1", "context_id": loaded.context.context_id, "mode": loaded.context.mode,
        "origin_waypoint_id": "SHIMLA", "destination_waypoint_id": "NARKANDA",
        "travel_date_local": "2026-01-01", "departure_time_local": "09:30", "timezone": "Asia/Kolkata",
        "stay_minutes": 120, "selected_delay_min": 0, "vehicle_class": "UNSPECIFIED", **changes,
    }


def refused(call):
    with pytest.raises(ApiError) as caught:
        call()
    return caught.value.status, caught.value.body["code"]


def run(data, rules=None, now=FETCHED, **changes):
    loaded = load_context(data, "LIVE", rules or sample_rules(publishable=True))
    return loaded, assess_public(request(loaded, **changes), loaded.context, now)


# --- The LIVE context ----------------------------------------------------------


def test_a_live_context_describes_exactly_what_was_loaded(data):
    loaded = load_context(data, "LIVE", sample_rules())
    response = loaded.response
    validator("ContextResponse").validate(response)
    manifest, _ = current_snapshot(data / "live")
    assert response["snapshot_id"] == manifest["snapshot_id"]
    assert (response["model_id"], response["reference_time_utc"]) == ("gfs_global", iso_utc(FETCHED))
    # The retrieval buffer is never offered: from the fetch hour to 96 hours on (E9).
    assert response["data_start_utc"] == "2026-01-01T02:00:00Z"
    assert response["data_end_utc"] == "2026-01-05T02:00:00Z"
    assert response["local_dates"] == [f"2026-01-0{d}" for d in range(1, 6)]
    assert response["gap_flags"] == [] and response["historical_manifest"] is None
    assert response["live_pipeline_health"]["status"] == "UNAVAILABLE"
    assert set(response["live_pipeline_health"].values()) == {"UNAVAILABLE", None}
    assert len(response["segments"]) == 40 and response["route_length_m"] == 60639.623
    assert [w["waypoint_id"] for w in response["waypoints"]][::6] == ["SHIMLA", "NARKANDA"]
    assert any("No road notice is on record" in text for text in loaded.context.source_limitations)
    assert any("grid cells" in text for text in loaded.context.source_limitations)


def test_each_segment_reads_its_own_weather_point_and_says_where_it_is(data):
    loaded, result = run(data)
    validator("AssessResponse").validate(result)
    mapped = {s["segment_id"]: s["weather_point_id"] for s in loaded.response["segments"]}
    for trace in result["traces"]:
        point = mapped[trace["segment_id"]]
        temperature = [i["value"] for i in trace["inputs"] if i["name"] == "temperature_2m"]
        assert temperature == [NAMES.index(point) + 1]
        assert trace["source_point"]["weather_point_id"] == point
        assert trace["source_point"]["road_height_m"] is not None
        assert trace["solar_terrain"]["light"] == "DAYLIGHT"
        assert trace["solar_terrain"]["terrain_version"] == loaded.response["terrain_version"]
        assert trace["effect"] == ("MODERATE" if temperature[0] <= 2.5 else "LOW")
    assert result["access_summary"] == "UNKNOWN"


def test_the_public_path_refuses_rules_that_are_not_approved(data, closed_gate, not_assessed_release):
    draft = sample_rules()  # a draft with rules, never approved
    assert not draft.publishable
    loaded = load_context(data, "LIVE", draft)
    assert refused(lambda: assess_public(request(loaded), loaded.context, FETCHED)) == (503, "RULES_NOT_PUBLISHABLE")
    # The archived rule-free release (E2, E3) is approved, but its public gate is closed.
    assert not_assessed_release.publishable and not_assessed_release.rules == ()
    assert refused(lambda: context_public(data, "LIVE")) == (503, "RULES_NOT_PUBLISHABLE")
    assert refused(lambda: context_public(data, "HISTORICAL_REPLAY")) == (503, "RULES_NOT_PUBLISHABLE")
    assert refused(lambda: context_public(data, "TEST_FIXTURE")) == (400, "VALIDATION_ERROR")


def test_approved_rules_serve_the_public_context(data):
    response = context_public(data, "LIVE", rules=sample_rules(publishable=True))
    validator("ContextResponse").validate(response)


def make_candidate(data):
    """The stored replay as it was before the owner accepted it (E8)."""
    pin = json.loads((data / "replay" / "current.json").read_text(encoding="utf-8"))
    path = data / "replay" / pin["replay_id"] / "manifest.json"
    manifest = json.loads(path.read_text(encoding="utf-8")) | {"status": "CANDIDATE", "not_accepted_because": ["Test."]}
    manifest.pop("accepted", None)
    path.write_text(json.dumps(manifest), encoding="utf-8")
    pin["manifest_sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
    (data / "replay" / "current.json").write_text(json.dumps(pin), encoding="utf-8")


def test_the_accepted_storm_is_served_publicly_as_history(data):
    response = context_public(data, "HISTORICAL_REPLAY")
    validator("ContextResponse").validate(response)
    assert response["mode"] == "HISTORICAL_REPLAY" and response["local_dates"] == ["2026-01-22", "2026-01-23", "2026-01-24"]


def test_a_candidate_replay_is_never_served_publicly(data):
    make_candidate(data)
    call = lambda: context_public(data, "HISTORICAL_REPLAY", rules=sample_rules(publishable=True))
    assert refused(call) == (503, "REPLAY_UNAVAILABLE")
    assessing = lambda: load_public(data, "HISTORICAL_REPLAY", rules=sample_rules(publishable=True))
    assert refused(assessing) == (503, "REPLAY_UNAVAILABLE")


# --- Identity ------------------------------------------------------------------


def test_the_context_id_follows_every_input(data):
    def identity(rules=None):
        return load_context(data, "LIVE", rules or sample_rules()).context.context_id

    base = identity()
    assert identity() == base
    assert identity(sample_rules(limit=3.5)) != base
    # Other weather fetched at the very same moment.
    shutil.rmtree(data / "live")
    store_weather(data, holes=[("THEOG", datetime(2026, 1, 1, 9, tzinfo=UTC))])
    assert identity() != base
    shutil.rmtree(data / "live")
    store_weather(data)
    assert identity() == base
    # The same weather from an older model run.
    shutil.rmtree(data / "live")
    store_weather(data, run_age_hours=9)
    assert identity() != base
    shutil.rmtree(data / "live")
    store_weather(data)
    store_weather(data, FETCHED + timedelta(minutes=10))
    later = identity()
    assert later != base  # Same hours and values, fetched again.
    record = notice(data)
    publish(encode(record), data / "evidence", segment_ids(data))
    assert identity() != later


def test_a_newer_snapshot_makes_the_old_context_stale(data):
    old = load_context(data, "LIVE", sample_rules(publishable=True))
    store_weather(data, FETCHED + timedelta(hours=1))
    new = load_context(data, "LIVE", sample_rules(publishable=True))
    call = lambda: assess_public(request(old), new.context, FETCHED + timedelta(hours=1))
    assert refused(call) == (409, "CONTEXT_CHANGED")


def test_plan_ids_differ_between_contexts(data):
    first = run(data)[1]
    store_weather(data, FETCHED + timedelta(minutes=10))
    second = run(data, now=FETCHED + timedelta(minutes=10))[1]
    assert first["plan_id"] != second["plan_id"]


# --- Time, coverage and gaps (T04) ----------------------------------------------


def test_a_journey_over_midnight_keeps_reading_the_right_hours(data):
    _, result = run(data, departure_time_local="23:30")
    assert result["complete"] and result["home_arrival_utc"].startswith("2026-01-02T00")
    assert {t["solar_terrain"]["light"] for t in result["traces"]} == {"NIGHT"}


def test_a_departure_beyond_the_window_is_refused(data):
    loaded = load_context(data, "LIVE", sample_rules(publishable=True))
    call = lambda: assess_public(request(loaded, travel_date_local="2026-01-05"), loaded.context, FETCHED)
    assert refused(call) == (400, "VALIDATION_ERROR")


def test_a_return_beyond_the_window_is_partial_not_low(data):
    _, result = run(data, travel_date_local="2026-01-05", departure_time_local="05:00")
    out = {t["exposure_tier"] for t in result["outbound"]["traversals"]}
    back = [t["exposure_tier"] for t in result["return"]["traversals"]]
    assert "UNKNOWN" not in out and back[-1] == "UNKNOWN" and not result["complete"]
    assert result["status"] == "INSUFFICIENT_DATA"
    reasons = {reason for m in result["missing"] for reason in m["reasons"]}
    assert reasons == {"OUTSIDE_DATA_COVERAGE"}


def test_a_gap_at_one_point_stays_at_that_point(data):
    hour = datetime(2026, 1, 1, 4, tzinfo=UTC)
    store_weather(data, FETCHED + timedelta(minutes=10), holes=[("NARKANDA", hour)])
    loaded, result = run(data, now=FETCHED + timedelta(minutes=10))
    assert loaded.response["gap_flags"] == ["GAP:NARKANDA:2026-01-01T04:00:00Z"]
    mapped = {s["segment_id"]: s["weather_point_id"] for s in loaded.response["segments"]}
    unknown = {m["segment_id"] for m in result["missing"]}
    assert unknown <= {s for s, point in mapped.items() if point == "NARKANDA"}
    # A trip that never goes there is complete.
    _, short = run(data, now=FETCHED + timedelta(minutes=10), destination_waypoint_id="KUFRI")
    assert short["complete"]


def test_old_live_weather_withholds_the_tier_but_still_shows_place_and_sun(data):
    _, result = run(data, now=FETCHED + timedelta(hours=8), departure_time_local="15:30", stay_minutes=30)
    assert {t["effect"] for t in result["traces"]} == {"UNKNOWN"}
    trace = result["traces"][0]
    assert trace["source_point"]["weather_point_id"] == "SHIMLA" and trace["solar_terrain"]["light"] == "DAYLIGHT"
    assert {r for m in result["missing"] for r in m["reasons"]} == {"WEATHER_NOT_FRESH"}


# --- Missing and damaged data ----------------------------------------------------


@pytest.mark.parametrize(
    "path, code",
    [
        ("route", "ROUTE_UNAVAILABLE"),
        ("terrain", "TERRAIN_UNAVAILABLE"),
        ("evidence", "ROUTE_UNAVAILABLE"),  # Never carry on without the notices.
        ("live", "WEATHER_UNAVAILABLE"),
    ],
)
def test_missing_data_is_refused_by_name(data, path, code):
    shutil.rmtree(data / path)
    assert refused(lambda: load_context(data, "LIVE", sample_rules())) == (503, code)


def test_damaged_weather_is_refused(data):
    stored = next((data / "live").rglob("payload.json"))
    stored.write_bytes(stored.read_bytes() + b" ")
    assert refused(lambda: load_context(data, "LIVE", sample_rules())) == (503, "WEATHER_UNAVAILABLE")


def test_weather_for_other_points_is_refused(data):
    moved = [{**POINTS[0], "lon": POINTS[0]["lon"] + 0.001}, *POINTS[1:]]
    content = payload(FETCHED + timedelta(minutes=10))
    manifest, _ = build_manifest(content, moved, FETCHED + timedelta(minutes=10), [])
    publish_snapshot(data / "live", content, manifest)
    assert refused(lambda: load_context(data, "LIVE", sample_rules())) == (503, "WEATHER_UNAVAILABLE")


# --- Replay, and keeping the two apart (R13) --------------------------------------


def test_each_mode_reads_only_its_own_data(data):
    shutil.rmtree(data / "live")
    replayed = load_context(data, "HISTORICAL_REPLAY", not_assessed_rules())
    store_weather(data)
    shutil.rmtree(data / "replay")
    current = load_context(data, "LIVE", not_assessed_rules())
    assert replayed.context.context_id != current.context.context_id
    assert refused(lambda: load_context(data, "HISTORICAL_REPLAY", not_assessed_rules())) == (503, "REPLAY_UNAVAILABLE")


def test_the_stored_replay_with_draft_rules_classifies_nothing(closed_gate):
    loaded = load_context(DATA, "HISTORICAL_REPLAY", not_assessed_rules())
    validator("ContextResponse").validate(loaded.response)
    assert loaded.response["historical_manifest"]["manifest_id"] == REPLAY_MANIFEST["replay_id"]
    assert loaded.response["local_dates"] == ["2026-01-22", "2026-01-23", "2026-01-24"]
    assert loaded.response["live_pipeline_health"]["status"] == "UNAVAILABLE"
    trip = request(loaded, travel_date_local="2026-01-23")
    inputs = TripInputs("SHIMLA", "NARKANDA", datetime(2026, 1, 23, 4, tzinfo=UTC), 120, None, "UNSPECIFIED")
    result = assess(loaded.context, inputs)
    validator("AssessResponse").validate(result)
    assert {t["effect"] for t in result["traces"]} == {"UNKNOWN"}
    # No rule exists, so exposure is reported as not assessed; the reason stays in every trace.
    assert result["exposure_assessment"] == "EXPOSURE_NOT_ASSESSED" and result["missing"] == []
    assert all("NO_RULES_CONFIGURED" in t["missing"] for t in result["traces"])
    assert all(t["solar_terrain"]["light"] == "DAYLIGHT" for t in result["traces"])
    assert refused(lambda: assess_public(trip, loaded.context)) == (503, "RULES_NOT_PUBLISHABLE")


def test_replay_preset_and_mode_rules(data):
    name = REPLAY_MANIFEST["replay_id"]
    plain = load_context(data, "HISTORICAL_REPLAY", not_assessed_rules())
    chosen = load_context(data, "HISTORICAL_REPLAY", not_assessed_rules(), name)
    assert plain.context.context_id != chosen.context.context_id and chosen.context.replay_preset_id == name
    wrong = lambda: load_context(data, "HISTORICAL_REPLAY", not_assessed_rules(), "other")
    assert refused(wrong) == (400, "VALIDATION_ERROR")
    live = lambda: load_context(data, "LIVE", not_assessed_rules(), name)
    assert refused(live) == (400, "SIMULATION_NOT_ALLOWED")


def notice(data, record_id="test-closure", provenance="REAL"):
    """A made-up notice. REAL here only tests which mode may see it."""
    return {
        "record_id": record_id, "kind": "CLOSED", "authority": "TEST", "reference": "test://n", "text": "TEST",
        "published_utc": "2026-01-01T00:00:00Z", "confirmed_utc": "2026-01-01T00:00:00Z",
        "start_utc": "2026-01-01T00:00:00Z", "end_utc": "2026-01-05T00:00:00Z", "provenance": provenance,
        "ingested_utc": "2026-01-01T00:00:00Z", "segment_ids": ["r1.s001"], "direction": None,
        "vehicle_applicability": [], "vehicle_effects": {}, "superseded_by": [], "spatial_match": "CERTAIN",
        "verification": "VERIFIED" if provenance != "SIMULATED" else "UNVERIFIED", "time_interpretation": "TEST.",
    }


def encode(*records):
    return json.dumps({"format": "ww.records.v1", "records": list(records)}).encode()


def segment_ids(_):
    return {f"r1.s{n:03}" for n in range(1, 41)}


def test_current_notices_stay_out_of_replay_and_simulated_ones_out_of_both(data):
    records = encode(notice(data), notice(data, "history", "HISTORICAL"), notice(data, "made-up", "SIMULATED"))
    publish(records, data / "evidence", segment_ids(data))
    live = load_context(data, "LIVE", not_assessed_rules()).context
    past = load_context(data, "HISTORICAL_REPLAY", not_assessed_rules()).context
    assert [r.record_id for r in live.records] == ["test-closure"]
    assert [r.record_id for r in past.records] == ["history"]


# --- What a response says and keeps ------------------------------------------------


def test_a_rule_that_could_not_be_checked_is_named_beside_the_summary(data):
    loaded, whole = run(data)
    assert not [t for t in whole["source_limitations"] if t.startswith("RULE_NOT_EVALUATED")]
    store_weather(data, FETCHED + timedelta(minutes=10),
                  holes=[("NARKANDA", datetime(2026, 1, 1, h, tzinfo=UTC)) for h in range(2, 10)])
    _, result = run(data, now=FETCHED + timedelta(minutes=10))
    assert "RULE_NOT_EVALUATED:TEST-cold" in result["source_limitations"]


def test_changing_a_response_does_not_change_the_next_one(data):
    loaded = load_context(data, "LIVE", sample_rules(publishable=True))
    ask = lambda: assess_public(request(loaded), loaded.context, FETCHED)
    first = ask()
    untouched = copy.deepcopy(first)
    for trace in first["traces"]:
        trace["solar_terrain"]["light"] = "NIGHT"
        trace["source_point"]["absent_values"].append("edited")
    assert ask() == untouched


# --- Day outlook (T05) ------------------------------------------------------------


def test_the_outlook_is_the_same_evaluation_hour_by_hour(data):
    rules = sample_rules()
    loaded = load_context(data, "LIVE", rules)
    context = replace(loaded.context, evaluated_at=FETCHED)
    cells = day_outlook(context, date(2026, 1, 2), loaded.hours)
    assert len(cells) == 24 and all(c.time.astimezone(IST).date() == date(2026, 1, 2) for c in cells)
    weather = series(current_snapshot(data / "live")[1])
    point_of = {s["segment_id"]: s["weather_point_id"] for s in loaded.response["segments"]}
    for cell in cells[::7]:
        for segment, exposure in cell.exposures:
            solar = context.place_evidence(segment, cell.time)["solar_terrain"]
            direct = evaluate(rules, readings_at(weather[point_of[segment.segment_id]], cell.time, solar))
            assert (exposure.tier, exposure.threshold_tests) == (direct.tier, direct.threshold_tests)
        assert sum(cell.tier_mm.values()) == loaded.context.route.segments[-1].end_mm
        assert cell.tier_mm[Tier.MODERATE] == sum(span.end_mm - span.start_mm for span in cell.flagged)


def test_flagged_spans_join_neighbours_and_cover_the_cold_end(data):
    loaded = load_context(data, "LIVE", sample_rules())
    context = replace(loaded.context, evaluated_at=FETCHED)
    cell = day_outlook(context, date(2026, 1, 1), loaded.hours)[0]
    (span,) = cell.flagged
    assert (span.tier, span.start_mm) == (Tier.MODERATE, 0)
    point_of = {s["segment_id"]: s["weather_point_id"] for s in loaded.response["segments"]}
    cold = [s for s in loaded.context.route.segments if point_of[s.segment_id] in ("SHIMLA", "KUFRI")]
    assert span.end_mm == cold[-1].end_mm


def test_a_partial_day_has_only_its_available_hours(data):
    loaded = load_context(data, "LIVE", sample_rules())
    context = replace(loaded.context, evaluated_at=FETCHED)
    first = day_outlook(context, date(2026, 1, 1), loaded.hours)
    assert first[0].time == FETCHED and len(first) == 17  # 07:30 to 23:30 in India.
    assert day_outlook(context, date(2026, 1, 7), loaded.hours) == ()


def test_a_stale_outlook_is_all_unknown(data):
    loaded = load_context(data, "LIVE", sample_rules())
    context = replace(loaded.context, evaluated_at=FETCHED + timedelta(hours=8))
    cells = day_outlook(context, date(2026, 1, 2), loaded.hours)
    assert {e.tier for c in cells for _, e in c.exposures} == {Tier.UNKNOWN}
