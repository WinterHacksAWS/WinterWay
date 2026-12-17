"""The shared contract, and the wall between fixtures and public modes (T17, T21)."""

from dataclasses import replace
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

from backend.api.boundary import ApiError, assess_public
from backend.api.contract import SCHEMA, validator
from backend.domain import models, trip
from backend.domain.models import Provenance
from backend.io.route_asset import SECTIONS
from tests.fixtures.two_segment import REQUEST, context, record

ROOT = Path(__file__).resolve().parents[1]
DEFS = SCHEMA["$defs"]


def refuse(request, ctx=None) -> ApiError:
    with pytest.raises(ApiError) as caught:
        assess_public(request, ctx or context())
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
    "mode, provenance",
    [("LIVE", Provenance.REAL), ("HISTORICAL_REPLAY", Provenance.HISTORICAL)],
)
def test_mislabelled_fixture_context_is_still_refused(mode, provenance):
    disguised = replace(context(), mode=mode, provenance=provenance)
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
        ({"timezone": "UTC"}, "timezone"),
        ({"thresholds": {}}, None),
        ({"official_records": []}, None),
    ],
)
def test_invalid_requests_name_the_field(change, field):
    error = refuse({**LIVE, **change})
    assert (error.status, error.body["code"]) == (400, "VALIDATION_ERROR")
    assert error.body["field"] == field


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
        ruleset_publishable=True,
    )
    response = assess_public({**REQUEST, "mode": "HISTORICAL_REPLAY"}, approved)
    validator("AssessResponse").validate(response)
