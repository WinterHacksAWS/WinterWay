"""The proposed D11 contract types, checked with the production validator.

The types are not in contracts/ yet. Their cases are shared with
frontend/test/solar-proposal.test.ts, so Python and TypeScript check the same thing.
"""

import json
import re
from pathlib import Path

import pytest

from backend.api.contract import SCHEMA, validator

ROOT = Path(__file__).resolve().parents[1]
PROPOSAL = json.loads((ROOT / "tests/fixtures/solar_terrain.proposal.json").read_text(encoding="utf-8"))
CASES = PROPOSAL["cases"]
NS, ND, TI = "NO_SAMPLE_IN_DAYLIGHT", "NO_DAYLIGHT", "TERRAIN_SAMPLES_INVALID"
GENERIC = ["SOURCE_UNAVAILABLE", "NOT_IMPLEMENTED"]
ASSESSMENT = ROOT / "docs/evidence/m3-readiness-assessment.md"
PROPOSED = ["AbsenceReason", "AbsentValue", "SourcePoint", "ThresholdTest", "SolarTerrain", "EvidenceFreshness",
            "VehicleApplicability", "OfficialRecord", "Trace", "ErrorResponse"]
CHECKS = {}


def valid(case):
    kind = case["type"]
    if kind not in CHECKS:
        CHECKS[kind] = validator(kind, PROPOSAL)
    return not list(CHECKS[kind].iter_errors(case["value"]))


@pytest.mark.skipif(not ASSESSMENT.exists(), reason="the readiness assessment is not in this checkout")
def test_definitions_are_those_in_the_assessment():
    text = ASSESSMENT.read_text(encoding="utf-8")
    text = text[text.index("### 4.2 Final"):text.index("### 4.3 D14")]
    new, changed = (json.loads(block) for block in re.findall(r"```json\n(.*?)\n```", text, re.S)[:2])
    assert {**new, **changed} == {name: PROPOSAL["$defs"][name] for name in PROPOSED}


# Decision E6 (docs/decisions.md) later added exactly these error codes, at the end, and changed nothing else
# in the D11 definitions.
E6_ERROR_CODES = ["OUTSIDE_AREA", "NO_ROAD_NEARBY", "NO_ROUTE_FOUND", "TRIP_LENGTH_UNSUPPORTED", "AREA_UNAVAILABLE"]


def approved(name):
    definition = json.loads(json.dumps(PROPOSAL["$defs"][name]))
    if name == "ErrorResponse":
        definition["properties"]["code"]["enum"] += E6_ERROR_CODES
    return definition


def test_the_contract_now_holds_exactly_the_approved_definitions():
    """M3 stage 1 put the approved D11 definitions into contracts/ww.v1.schema.json; E6 added its error codes."""
    for name in PROPOSED:
        assert SCHEMA["$defs"][name] == approved(name), name

def test_shared_types_are_the_contract_ones():
    for name, definition in PROPOSAL["$defs"].items():
        if name not in PROPOSED:
            assert definition == SCHEMA["$defs"][name], name


def test_the_new_reason_is_in_the_one_canonical_list():
    reasons = PROPOSAL["$defs"]["AbsenceReason"]["enum"]
    assert NS in reasons and len(reasons) == len(set(reasons))
    assert PROPOSAL["$defs"]["AbsentValue"]["properties"]["reason"] == {"$ref": "#/$defs/AbsenceReason"}


def test_every_proposed_type_has_shared_cases():
    covered = {c["type"].split("/")[0] for c in CASES}
    assert covered >= set(PROPOSED) - {"AbsenceReason"}
    assert {c["type"] for c in CASES if not c["valid"]} >= set(PROPOSED) - {"AbsenceReason", "VehicleApplicability", "AbsentValue"}


@pytest.mark.parametrize("case", CASES, ids=lambda c: c["name"])
def test_case(case):
    assert valid(case) is case["valid"]



# Owner decisions N1 to N4, 18 December 2026.
WEATHER_REASONS = ["PROVIDER_VALUE_MISSING", "NOT_PROVIDED_BY_MODEL", "MISSING_HOUR", "OUTSIDE_DATA_COVERAGE", *GENERIC]
SHADE_REASONS = [TI, "SOLAR_CALCULATION_UNAVAILABLE", ND, NS, *GENERIC]
APPROVED_INPUTS = {
    **dict.fromkeys(["temperature_2m", "dew_point_2m", "precipitation", "snowfall", "dew_point_depression", "temperature_change_3h"], WEATHER_REASONS),
    **dict.fromkeys(["shade_fraction", "recent_shade_fraction"], SHADE_REASONS),
}


def test_input_names_and_their_reasons_are_the_approved_ones():
    by_input = {}
    for rule in PROPOSAL["$defs"]["ThresholdTest"]["allOf"]:
        names = rule["if"]["properties"]["input"]
        reasons = rule["then"]["properties"]["absence_reason"]["anyOf"][0]["enum"]
        if "enum" in names:
            by_input.update(dict.fromkeys(names["enum"], reasons))
        else:
            assert sorted(names["not"]["enum"]) == sorted(APPROVED_INPUTS)
            other = reasons
    assert by_input == APPROVED_INPUTS
    assert other == GENERIC
    assert "recent_daylight_support" not in by_input  # Deferred to D1 (N4): a gate only.


# --- Expected answers, written separately from the schema -----------------------


def solar_reasons_ok(v):
    why = {a["field"]: a["reason"] for a in v["absent_values"]}
    for field, reason in why.items():
        if reason == ND and not (v["light"] == "NIGHT" and field in ("shade_fraction", "recent_shade_fraction")):
            return False
        if reason == NS and not (
            v["light"] == "DAYLIGHT"
            and field in ("shade_fraction", "recent_shade_fraction", "daylight_length_m")
            and v["samples_total"] is not None
        ):
            return False
    if v["light"] == "NIGHT" and why.get("shade_fraction") != ND:
        return False
    if v["samples_valid"] == 0 and why.get("weak_terrain_fraction") != TI:
        return False
    if (why.get("shade_fraction") == NS) != (why.get("daylight_length_m") == NS):
        return False
    return not (why.get("recent_shade_fraction") == NS and why.get("shade_fraction") != NS)


def point_reason_ok(v):
    allowed = {"weather_point_id": GENERIC, "grid_lon_lat": ["PROVIDER_VALUE_MISSING", *GENERIC],
               "provider_height_m": ["PROVIDER_VALUE_MISSING", *GENERIC], "road_height_m": [TI, *GENERIC]}
    return all(a["reason"] in allowed[a["field"]] for a in v["absent_values"])


def threshold_reason_ok(v):
    weather = {"temperature_2m", "dew_point_2m", "precipitation", "snowfall", "dew_point_depression", "temperature_change_3h"}
    if v["input"] in weather:
        allowed = ["PROVIDER_VALUE_MISSING", "NOT_PROVIDED_BY_MODEL", "MISSING_HOUR", "OUTSIDE_DATA_COVERAGE", *GENERIC]
    elif v["input"] in {"shade_fraction", "recent_shade_fraction"}:
        allowed = [TI, "SOLAR_CALCULATION_UNAVAILABLE", ND, NS, *GENERIC]
    else:
        allowed = GENERIC
    return v["absence_reason"] in allowed


def record_ok(v):
    weak = v["verification"] == "UNVERIFIED" or v["spatial_match"] == "UNCERTAIN"
    if v["kind"] != "RESTRICTED":
        effect_ok = v["vehicle_effect"] == "NOT_APPLICABLE"
    elif not v["vehicle_applicability"]:
        effect_ok = v["vehicle_effect"] == "UNRESOLVED"
    else:
        effect_ok = v["vehicle_effect"] != "NOT_APPLICABLE"
    return (
        effect_ok
        and (v["quality"] == "INSUFFICIENT") == weak
        and not (v["quality"] == "FRESH" and v["stale"])
        and not (v["quality"] == "STALE" and not v["stale"])
        and (v["directions_stated"] or len(v["directions"]) == 2)
    )


RULES = {
    "solar-reasons": solar_reasons_ok,
    "point-reasons": point_reason_ok,
    "test-reasons": threshold_reason_ok,
    "record-vehicle": record_ok,
    "record-quality": record_ok,
    "record-direction": record_ok,
    "freshness": lambda v: not (v["stale_at_request"] and not v["stale_at_entry"]),
    "error-codes": lambda v: v["code"] != "OTHER",
}


@pytest.mark.parametrize("group", sorted(RULES))
def test_cases_follow_the_written_rules(group):
    chosen = [c for c in CASES if c["group"] == group]
    assert chosen
    assert [c["name"] for c in chosen if RULES[group](c["value"]) is not c["valid"]] == []
    if group in ("point-reasons", "test-reasons", "solar-reasons"):
        used = {a["reason"] for c in chosen for a in c["value"].get("absent_values", [])} | {
            c["value"].get("absence_reason") for c in chosen
        }
        assert used >= set(PROPOSAL["$defs"]["AbsenceReason"]["enum"])


def test_the_midpoint_never_changes_the_result():
    groups = {}
    for c in CASES:
        if "midpoint_group" in c:
            groups.setdefault(c["midpoint_group"], set()).add(valid(c))
    assert len(groups) == 18 and all(len(results) == 1 for results in groups.values())
