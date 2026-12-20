"""M3 stage 6: the C1 rule evaluator (R06, T06).

EVERY NUMBER IN THIS FILE IS A TEST VALUE. None is a proposed threshold, and none
may be copied into config/. They exist to exercise the operators and the rules of
PRD 7.1. The owner's packaged rule is tested in tests/test_c1_snowfall_prototype.py.
"""

import copy
import hashlib
import json
from datetime import UTC, datetime, timedelta

import pytest

from backend.api.contract import validator
from backend.domain.assess import assess
from backend.domain.c1 import RulesError, evaluate, load_rules, readings_at
from backend.domain.models import Tier, TripInputs
from backend.domain.weather import PointWeather, Reading
from backend.resources import load_json
from scripts.common import ROOT
from tests.fixtures.two_segment import at, context, fixture_schema

T = 12.5  # TEST VALUE, degrees
P = 3.25  # TEST VALUE, mm
S = 0.5  # TEST VALUE, fraction
NOW = datetime(2026, 1, 1, 6, tzinfo=UTC)


def condition(name, op, threshold, unit=None):
    units = {"temperature_2m": "°C", "dew_point_2m": "°C", "precipitation": "mm", "snowfall": "cm",
             "dew_point_depression": "°C", "temperature_change_3h": "°C", "shade_fraction": "fraction",
             "recent_shade_fraction": "fraction"}
    return {"input": name, "operator": op, "threshold": threshold, "unit": unit or units[name]}


def rule(rule_id, tier, *when):
    return {"rule_id": rule_id, "tier": tier, "explanation": f"TEST rule {rule_id}.", "when": list(when),
            "rationale": "test", "falsified_by": "test"}


def file(*rules, publishable=False, **changes):
    body = {
        "format": "ww.rules.v1", "ruleset_id": "TEST-ONLY", "publishable": publishable, "approval": None,
        "release": ("RULES" if rules else "EXPOSURE_NOT_ASSESSED") if publishable else "DRAFT",
        "required_inputs": ["temperature_2m", "dew_point_2m", "precipitation"],
        "optional_inputs": ["snowfall", "temperature_change_3h", "dew_point_depression", "shade_fraction", "recent_shade_fraction"],
        "rules": list(rules), "default": {"rule_id": "TEST-default", "explanation": "test"}, **changes,
    }
    return json.dumps(body).encode()


COLD = rule("TEST-cold", "MODERATE", condition("temperature_2m", "<=", T))
WET = rule("TEST-wet", "ELEVATED", condition("temperature_2m", "<", T), condition("precipitation", ">", P))
SNOW = rule("TEST-snow", "ELEVATED", condition("snowfall", ">=", P))
SHADE = rule("TEST-shade", "HIGH", condition("shade_fraction", ">=", S), condition("temperature_2m", "<", T),
             condition("precipitation", ">", P))
RULES = load_rules(file(COLD, WET, SNOW, SHADE))


def reading(value, absence=None):
    return Reading(value, NOW - timedelta(hours=1), NOW, absence)


def inputs(temp=20.0, rain=0.0, snow=0.0, shade=0.0, **overrides):
    """Readings for every input. Override any one by its contract name."""
    values = {
        "temperature_2m": reading(temp), "dew_point_2m": reading(temp - 1),
        "precipitation": reading(rain), "snowfall": reading(snow),
        "dew_point_depression": reading(1.0), "temperature_change_3h": reading(0.0),
        "shade_fraction": reading(shade), "recent_shade_fraction": reading(shade),
    }
    values.update(overrides)
    return values


def missing(reason="MISSING_HOUR"):
    return reading(None, reason)


# --- Boundaries of each operator ----------------------------------------------


@pytest.mark.parametrize("temperature, tier", [(T - 0.001, "MODERATE"), (T, "MODERATE"), (T + 0.001, "LOW")])
def test_at_most(temperature, tier):
    assert evaluate(load_rules(file(COLD)), inputs(temperature)).tier is Tier(tier)


@pytest.mark.parametrize(
    "temperature, precipitation, tier",
    [(T - 0.001, P + 0.001, "ELEVATED"), (T, P + 0.001, "MODERATE"), (T - 0.001, P, "MODERATE"), (T + 1, P + 1, "LOW")],
)
def test_strictly_below_and_strictly_above(temperature, precipitation, tier):
    assert evaluate(load_rules(file(COLD, WET)), inputs(temperature, precipitation)).tier is Tier(tier)


@pytest.mark.parametrize("snow, tier", [(P - 0.001, "LOW"), (P, "ELEVATED"), (P + 0.001, "ELEVATED")])
def test_at_least(snow, tier):
    assert evaluate(load_rules(file(SNOW)), inputs(snowfall=reading(snow))).tier is Tier(tier)


def test_the_strongest_tier_wins_and_nothing_is_added_up():
    """Precipitation and snowfall are two views of one event: two ELEVATED rules stay ELEVATED."""
    result = evaluate(RULES, inputs(T - 1, P + 1, snow=P + 1))
    assert result.tier is Tier.ELEVATED
    assert set(result.rule_ids) == {"TEST-cold", "TEST-wet", "TEST-snow"}


def test_every_warning_states_its_tests():
    result = evaluate(RULES, inputs(T - 1, P + 1, shade=S))
    assert result.tier is Tier.HIGH
    assert [t["met"] for t in result.threshold_tests if t["rule_id"] == "TEST-shade"] == [True, True, True]
    assert result.factors == tuple(f"TEST rule {r}." for r in result.rule_ids)


def test_high_disappears_when_shade_is_removed_or_just_short():
    assert evaluate(RULES, inputs(T - 1, P + 1, shade=S - 0.001)).tier is Tier.ELEVATED
    assert evaluate(RULES, inputs(T - 1, P + 1, shade=0)).tier is Tier.ELEVATED


def test_night_is_not_missing_data():
    night = inputs(T - 1, P + 1, shade=S, shade_fraction=missing("NO_DAYLIGHT"), recent_shade_fraction=missing("NO_DAYLIGHT"))
    result = evaluate(RULES, night)
    assert result.tier is Tier.ELEVATED and result.omitted_rules == ()
    shade_test = [t for t in result.threshold_tests if t["input"] == "shade_fraction"][0]
    assert (shade_test["value"], shade_test["met"], shade_test["absence_reason"]) == (None, None, "NO_DAYLIGHT")


# --- Missing data ---------------------------------------------------------------


@pytest.mark.parametrize("name", ["temperature_2m", "dew_point_2m", "precipitation"])
def test_a_missing_required_input_is_unknown_and_keeps_known_warnings(name):
    result = evaluate(RULES, inputs(T - 1, P + 1, **{name: missing()}))
    assert result.tier is Tier.UNKNOWN and result.missing == (f"MISSING_HOUR:{name}",)
    if name == "dew_point_2m":
        assert "TEST-cold" in result.rule_ids  # Independently supported, so still shown.


def test_a_missing_optional_input_disables_only_its_rules():
    result = evaluate(RULES, inputs(T - 1, P + 1, shade=S, snowfall=missing("NOT_PROVIDED_BY_MODEL")))
    assert result.tier is Tier.HIGH and result.omitted_rules == ("TEST-snow",)


def test_missing_shade_terrain_disables_the_shade_rule():
    gap = inputs(T - 1, P + 1, shade_fraction=missing("TERRAIN_SAMPLES_INVALID"), recent_shade_fraction=missing("TERRAIN_SAMPLES_INVALID"))
    result = evaluate(RULES, gap)
    assert result.tier is Tier.ELEVATED and result.omitted_rules == ("TEST-shade",)
    required = load_rules(file(COLD, SHADE, required_inputs=["temperature_2m", "dew_point_2m", "precipitation", "shade_fraction"],
                               optional_inputs=["snowfall"]))
    assert evaluate(required, gap).tier is Tier.UNKNOWN


def test_nothing_falls_through_to_low():
    only_snow = load_rules(file(SNOW))
    result = evaluate(only_snow, inputs(snowfall=missing()))
    assert result.tier is Tier.UNKNOWN and result.missing == ("NO_RULE_COULD_BE_EVALUATED",)
    draft = evaluate(load_rules(file()), inputs())
    assert draft.tier is Tier.UNKNOWN and draft.missing == ("NO_RULES_CONFIGURED",)


def test_readings_name_why_an_input_is_missing():
    point = PointWeather("X", [NOW], {"temperature_2m": [1.0], "dew_point_2m": [None], "precipitation": [0.0]})
    found = readings_at(point, NOW, None)
    assert found["snowfall"].absence == "NOT_PROVIDED_BY_MODEL"
    assert found["dew_point_2m"].absence == "MISSING_HOUR"
    assert found["temperature_change_3h"].absence == "OUTSIDE_DATA_COVERAGE"
    assert found["shade_fraction"].absence == "SOURCE_UNAVAILABLE"


# --- The file itself ----------------------------------------------------------


def test_the_approved_files_are_the_owners_three_releases():
    """D1, E2 and E3 (18 December 2026): a rule-free release, now archived as a test fixture.
    E7 (20 December 2026): the snowfall prototype, archived too. E8 (the same day): the three weather
    levels, packaged. Nothing else is approved."""
    packaged = (ROOT / "config" / "c1_ruleset.json").read_bytes()
    archived = (ROOT / "tests" / "fixtures" / "rules" / "exposure_not_assessed.json").read_bytes()
    snowfall = (ROOT / "tests" / "fixtures" / "rules" / "snowfall_prototype.json").read_bytes()
    listed = load_json("config", "approved_rulesets.json")
    assert listed["approved_sha256"] == [hashlib.sha256(f).hexdigest() for f in (archived, snowfall, packaged)] == [
        "1fc9406677325baed0b5258da91138c2e81bd557b0a4dbe473cd79d4a3155869",
        "cf0719109aacd111459cc2a6c676d9197fadbe0eeb00bf63ee56c3e4d22a5a29",
        "143166d1f8e8dd4473e46a016ac9b127823d92dc90edf7b343cdff46e5415926",
    ]
    approved = tuple(listed["approved_sha256"])
    released = load_rules(packaged, approved)
    assert released.publishable and released.release == "RULES" and len(released.rules) == 3
    old = load_rules(archived, approved)
    assert old.publishable and old.rules == () and old.release == "EXPOSURE_NOT_ASSESSED"
    for data in (packaged, archived, snowfall):
        with pytest.raises(RulesError, match="approved list"):
            load_rules(data)  # without the list neither is approved
    # Every approved hash has a readable release record, and nothing else is recorded.
    assert sorted(r["sha256"] for r in listed["records"]) == sorted(listed["approved_sha256"])
    records = {r["file"]: r for r in listed["records"]}
    now = records["config/c1_ruleset.json"]
    assert now["release"] == "RULES" and now["public"] is True and now["packaged"] is True
    assert now["decisions"] == ["E8"]
    before = records["tests/fixtures/rules/exposure_not_assessed.json"]
    assert before["release"] == "EXPOSURE_NOT_ASSESSED" and before["public"] is False and before["packaged"] is False
    assert {"D1", "E2", "E3"} <= set(before["decisions"])


def approved(**changes):
    body = {"approval": {"approved_by": "TEST", "approved_utc": "2026-01-01T00:00:00Z"}, **changes}
    return file(COLD, publishable=True, **body)


def test_publishable_needs_the_exact_file_on_the_approved_list():
    data = approved()
    digest = hashlib.sha256(data).hexdigest()
    assert load_rules(data, (digest,)).publishable
    with pytest.raises(RulesError, match="approved list"):
        load_rules(data)
    with pytest.raises(RulesError, match="approved list"):
        load_rules(data + b" ", (digest,))


@pytest.mark.parametrize(
    "data",
    [
        file(COLD, publishable=True),  # No approval.
        approved(approval={"approved_by": "TEST"}),
        file(publishable=True, release="RULES", approval={"approved_by": "TEST", "approved_utc": "x"}),  # No rules.
        file({**COLD, "rationale": ""}, publishable=True, approval={"approved_by": "TEST", "approved_utc": "x"}),
        file({**COLD, "falsified_by": None}, publishable=True, approval={"approved_by": "TEST", "approved_utc": "x"}),
    ],
    ids=["no-approval", "no-date", "no-rules", "no-rationale", "no-falsification"],
)
def test_incomplete_approvals_are_refused(data):
    with pytest.raises(RulesError):
        load_rules(data, (hashlib.sha256(data).hexdigest(),))


def broken(edit):
    rule_ = copy.deepcopy(COLD)
    edit(rule_)
    return file(rule_)


@pytest.mark.parametrize(
    "data",
    [
        broken(lambda r: r["when"][0].update(operator="==")),
        broken(lambda r: r["when"][0].update(threshold="cold")),
        broken(lambda r: r["when"][0].update(threshold=float("nan"))),
        broken(lambda r: r["when"][0].update(threshold=True)),
        broken(lambda r: r["when"][0].update(unit="F")),
        broken(lambda r: r["when"][0].update(input="wind_speed")),
        broken(lambda r: r["when"][0].update(input="recent_daylight_support")),
        broken(lambda r: r.update(when=[])),
        broken(lambda r: r.update(tier="LOW")),
        broken(lambda r: r.update(tier="UNKNOWN")),
        broken(lambda r: r.update(explanation=" ")),
        file(COLD, COLD),
        file(COLD, default={"rule_id": "TEST-cold", "explanation": "x"}),
        file(rule("x", "HIGH", condition("shade_fraction", ">=", S))),  # Shade alone.
        file(rule("x", "HIGH", condition("shade_fraction", ">=", S), condition("temperature_2m", "<", T))),
        file(rule("x", "HIGH", condition("shade_fraction", ">=", S), condition("precipitation", ">", P))),
        file(COLD, required_inputs=["temperature_2m", "precipitation"]),
        file(COLD, optional_inputs=["temperature_2m"]),
        file(SNOW, optional_inputs=[]),
        file(COLD, format="ww.rules.v2"),
        file(COLD, publishable="yes"),
        b"not json",
        b"[]",
    ],
)
def test_invalid_files_are_refused(data):
    with pytest.raises(RulesError):
        load_rules(data)


# --- Through the engine, with traces the contract accepts ------------------------


def synthetic_point(temperature, precipitation):
    hours = [datetime(2026, 1, 1, h, tzinfo=UTC) for h in range(0, 12)]
    return PointWeather("TEST", hours, {
        "temperature_2m": [temperature] * 12, "dew_point_2m": [temperature - 1] * 12,
        "precipitation": [precipitation] * 12, "snowfall": [0.0] * 12,
    })


def test_a_synthetic_trip_uses_the_rules_and_explains_them():
    ruleset = load_rules(file(COLD, WET, SNOW))
    point = synthetic_point(T - 1, P + 1)

    def exposure(segment, passage):
        return evaluate(ruleset, readings_at(point, passage, None))

    result = assess(context(exposure=exposure), TripInputs("START", "END", at("09:30"), 60, None, "UNSPECIFIED"))
    validator("AssessResponse", fixture_schema()).validate(result)
    trace = result["traces"][0]
    assert trace["effect"] == "ELEVATED"
    assert {t["rule_id"] for t in trace["threshold_tests"]} == {"TEST-cold", "TEST-wet", "TEST-snow"}
    assert {i["name"] for i in trace["inputs"]} >= {"temperature_2m", "precipitation"}
    assert result["outbound"]["traversals"][0]["data_timestamp"] is not None
    assert result["outbound"]["traversals"][0]["contributing_factors"]
    assert result["access_summary"] == "UNKNOWN"  # Exposure says nothing about access.


def test_changed_rules_or_weather_change_the_trace_identity():
    trip = TripInputs("START", "END", at("09:30"), 60, None, "UNSPECIFIED")

    def ids(rules, temperature):
        point = synthetic_point(temperature, P + 1)
        result = assess(context(exposure=lambda s, t: evaluate(rules, readings_at(point, t, None))), trip)
        return {t["trace_id"] for t in result["traces"]}

    base = ids(load_rules(file(COLD)), T - 1)
    assert base == ids(load_rules(file(COLD)), T - 1)
    assert base.isdisjoint(ids(load_rules(file(rule("TEST-cold", "MODERATE", condition("temperature_2m", "<=", T + 1)))), T - 1))
    assert base.isdisjoint(ids(load_rules(file(COLD)), T - 2))
