"""The shared contract, and the wall between fixtures and public modes (T17, T21)."""

from dataclasses import replace
from pathlib import Path

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from jsonschema import Draft202012Validator

from backend.api.boundary import ApiError, assess_public
from backend.api.contract import SCHEMA, validator
from backend.domain import models, trip
from backend.domain.models import Provenance, WeatherFreshness
from backend.io.route_asset import SECTIONS
from tests.fixtures.two_segment import REQUEST, at, context, record

ROOT = Path(__file__).resolve().parents[1]
DEFS = SCHEMA["$defs"]


def refuse(request, ctx=None) -> ApiError:
    with pytest.raises(ApiError) as caught:
        assess_public(request, ctx or context(), at("09:00"))
    validator("ErrorResponse").validate(caught.value.body)
    return caught.value


# --- Contract ---------------------------------------------------------------


def test_schema_is_valid():
    Draft202012Validator.check_schema(SCHEMA)


@pytest.mark.parametrize(
    "definition, enum",
    [
        ("ExposureTier", models.Tier),
        ("Accessibility", models.Accessibility),
        ("EvidenceQuality", models.EvidenceQuality),
        ("SourceBasis", models.SourceBasis),
        ("Provenance", models.Provenance),
        ("WeatherFreshness", models.WeatherFreshness),
        ("TripStatus", models.TripStatus),
        ("JrmState", models.JrmState),
        ("AdjustmentState", models.AdjustmentState),
        ("LegName", models.LegName),
        ("Direction", models.Direction),
        ("RecordKind", models.RecordKind),
        ("SegmentIssue", trip.ISSUE_ORDER),
        ("RoadSection", SECTIONS),
    ],
)
def test_python_enums_match_the_schema(definition, enum):
    assert DEFS[definition]["enum"] == [str(v) for v in enum]


def test_absent_value_needs_a_reason():
    sample = {
        "name": "snowfall", "value": None, "unit": "cm",
        "interval_start_utc": None, "interval_end_utc": None, "absence_reason": None,
    }
    assert not validator("TraceInput").is_valid(sample)
    assert validator("TraceInput").is_valid({**sample, "absence_reason": "NOT_SUPPORTED"})


# --- Isolation --------------------------------------------------------------


def test_public_contract_cannot_express_the_fixture():
    assert DEFS["PublicMode"]["enum"] == ["LIVE", "HISTORICAL_REPLAY"]
    error = refuse(REQUEST)
    assert (error.status, error.body["field"]) == (400, "mode")
    assert error.body["allowed_values"] == ["LIVE", "HISTORICAL_REPLAY"]


@pytest.mark.parametrize("mode", ["LIVE", "HISTORICAL_REPLAY"])
def test_public_request_cannot_reach_a_fixture_context(mode):
    error = refuse({**REQUEST, "mode": mode})
    assert (error.status, error.body["code"]) == (409, "CONTEXT_CHANGED")


@pytest.mark.parametrize(
    "mode, provenance, freshness",
    [
        ("LIVE", Provenance.REAL, WeatherFreshness.FRESH),
        ("HISTORICAL_REPLAY", Provenance.HISTORICAL, WeatherFreshness.HISTORICAL),
    ],
)
def test_mislabelled_fixture_context_is_still_refused(mode, provenance, freshness):
    disguised = replace(context(), mode=mode, provenance=provenance, weather_freshness=freshness)
    error = refuse({**REQUEST, "mode": mode}, disguised)
    assert (error.status, error.body["code"]) == (503, "RULES_NOT_PUBLISHABLE")


def test_live_context_rejects_simulated_input():
    with pytest.raises(ValueError):
        context(mode="LIVE")
    with pytest.raises(ValueError):
        context(mode="LIVE", provenance=Provenance.REAL, records=(record(),))
    with pytest.raises(ValueError):
        context(mode="LIVE", provenance=Provenance.REAL, replay_preset_id="demo")


def test_shipped_code_never_mentions_fixtures():
    shipped = [
        p
        for folder, pattern in (
            ("backend", "*.py"), ("contracts", "*.json"), ("config", "*"), ("frontend/src", "*.ts*"),
        )
        for p in (ROOT / folder).rglob(pattern)
        if p.is_file() and "__pycache__" not in p.parts
    ]
    assert len(shipped) > 8
    for path in shipped:
        text = path.read_text(encoding="utf-8")
        for marker in ("TEST_FIXTURE", "fixture-", "two_segment", "from tests", "import tests"):
            assert marker not in text, f"{marker} found in {path}"


# --- Request validation -----------------------------------------------------

LIVE = {**REQUEST, "mode": "LIVE"}


@pytest.mark.parametrize(
    "change, field",
    [
        ({"stay_minutes": 241}, "stay_minutes"),
        ({"stay_minutes": -1}, "stay_minutes"),
        ({"stay_minutes": 90.5}, "stay_minutes"),
        ({"stay_minutes": True}, "stay_minutes"),
        ({"selected_delay_min": 15}, "selected_delay_min"),
        ({"vehicle_class": "FOUR_WHEEL_DRIVE"}, "vehicle_class"),
        ({"travel_date_local": "2026-02-30"}, "travel_date_local"),
        ({"departure_time_local": "24:00"}, "departure_time_local"),
        ({"departure_time_local": "09:30\n"}, "departure_time_local"),
        ({"departure_time_local": "0\u0669:30"}, "departure_time_local"),  # Arabic-Indic nine
        ({"departure_time_local": "0\uff19:30"}, "departure_time_local"),  # full-width nine
        ({"travel_date_local": "2026-01-01\n"}, "travel_date_local"),
        ({"origin_waypoint_id": "START\n"}, "origin_waypoint_id"),
        ({"context_id": "A" * 100_000}, "context_id"),
        ({"stay_minutes": float("nan")}, "stay_minutes"),
        ({"stay_minutes": float("inf")}, "stay_minutes"),
        ({"stay_minutes": 10**5000}, None),  # too long for Python to print
        ({"timezone": "UTC"}, "timezone"),
        ({"thresholds": {}}, None),
        ({"official_records": []}, None),
    ],
)
def test_invalid_requests_name_the_field(change, field):
    error = refuse({**LIVE, **change})
    assert (error.status, error.body["code"]) == (400, "VALIDATION_ERROR")
    assert error.body["field"] == field
    assert len(error.body["message"]) < 250  # Never echoes a huge value.


def test_non_object_request_is_rejected():
    assert refuse([]).status == 400


def test_preset_is_rejected_in_live():
    error = refuse({**LIVE, "replay_preset_id": "closure-demo"})
    assert error.body["code"] == "SIMULATION_NOT_ALLOWED"


@pytest.mark.parametrize(
    "change, field",
    [
        ({"origin_waypoint_id": "NOWHERE"}, "origin_waypoint_id"),
        ({"destination_waypoint_id": "START"}, "destination_waypoint_id"),
        ({"minimum_stay_minutes": 121}, "minimum_stay_minutes"),
    ],
)
def test_requests_are_checked_against_the_context(change, field):
    live = replace(context(), mode="LIVE", provenance=Provenance.REAL)
    error = refuse({**LIVE, **change}, live)
    assert (error.body["code"], error.body["field"]) == ("VALIDATION_ERROR", field)


def test_public_boundary_serves_an_approved_context():
    """Shows the guards above are specific and do not simply refuse everything."""
    approved = replace(
        context(),
        mode="HISTORICAL_REPLAY",
        provenance=Provenance.HISTORICAL,
        weather_freshness=WeatherFreshness.HISTORICAL,
        ruleset_publishable=True,
    )
    response = assess_public({**REQUEST, "mode": "HISTORICAL_REPLAY"}, approved)
    validator("AssessResponse").validate(response)


# --- Departures the data cannot cover ---------------------------------------


def publishable(**changes):
    """An approved-looking LIVE context whose forecast was fetched at 09:00."""
    return replace(
        context(), mode="LIVE", provenance=Provenance.REAL, ruleset_publishable=True,
        forecast_fetched=at("09:00"), model_run_started=at("09:00"), **changes,
    )


@pytest.mark.parametrize(
    "day, clock",
    [("0001-01-01", "00:00"), ("9999-12-31", "23:59"), ("1999-12-31", "09:30"), ("2100-06-01", "09:30")],
)
def test_departures_without_data_are_refused_not_crashed(day, clock):
    error = refuse({**LIVE, "travel_date_local": day, "departure_time_local": clock}, publishable())
    assert (error.status, error.body["code"], error.body["field"]) == (400, "VALIDATION_ERROR", "travel_date_local")


def test_departure_limits_are_inclusive_and_use_the_selected_delay():
    ctx = publishable(coverage_start=at("09:30"), coverage_end=at("10:00"))
    partial = assess_public(LIVE, ctx, at("09:00"))
    assert partial["complete"] is False  # The return is outside, so a partial result.
    # And not because the forecast is unusable: the outbound is still assessed.
    assert partial["outbound"]["traversals"][0]["exposure_tier"] != "UNKNOWN"
    assert assess_public({**LIVE, "selected_delay_min": 30}, ctx, at("09:00"))["status"] == "INSUFFICIENT_DATA"
    assert refuse({**LIVE, "selected_delay_min": 60}, ctx).body["field"] == "travel_date_local"
    assert refuse({**LIVE, "departure_time_local": "09:29"}, ctx).body["field"] == "travel_date_local"


JUNK = st.one_of(
    st.none(), st.booleans(), st.integers(), st.floats(), st.text(max_size=12), st.just([]), st.just({}),
    st.sampled_from(["START", "END", "LIVE", "09:30", "09:30\n", "0001-01-01", "9999-12-31", "23:59", "0\u0669:30"]),
)


@settings(max_examples=400)
@given(st.dictionaries(st.sampled_from([*REQUEST, "replay_preset_id", "extra"]), JUNK, max_size=4), st.data())
def test_any_request_gets_an_answer_or_a_structured_refusal(changes, data):
    request = {**LIVE, **changes}
    for key in data.draw(st.sets(st.sampled_from(list(REQUEST)), max_size=2)):
        request.pop(key, None)
    try:
        validator("AssessResponse").validate(assess_public(request, publishable(), at("09:00")))
    except ApiError as error:
        assert error.status in (400, 409)
        validator("ErrorResponse").validate(error.body)
