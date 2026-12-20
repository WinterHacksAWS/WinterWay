"""The packaged C1 rules: the owner's three winter weather levels (E8, 20 December 2026; T06).

HIGH: 0 °C or colder with at least 1.0 mm of precipitation in the hour passed (PRD 6.2). MODERATE: any snowfall, or
0 °C or colder. LOW: neither, with the note that ice and the road surface were not assessed. Missing required data is
UNKNOWN, never LOW.

The thresholds are the owner's and are read from config/c1_ruleset.json. Every weather value here is
made up (see tests/test_context_build.py), so nothing in this file says anything about the road.
"""

from datetime import UTC, datetime, timedelta

import pytest

from backend.api.boundary import assess_public
from backend.api.context import context_public, load_context, packaged_rules
from backend.api.contract import validator
from backend.domain.c1 import UNITS, evaluate
from backend.domain.models import Tier
from backend.domain.weather import Reading
from tests.test_context_build import FETCHED, data, request, store_weather  # noqa: F401 - `data` is a fixture

T = datetime(2026, 12, 20, 6, tzinfo=UTC)
LATER = FETCHED + timedelta(minutes=10)


def readings(**changes):
    """Every input present (cold and dry), with `changes` applied; None marks a missing hour."""
    values = dict.fromkeys(UNITS, 0.0) | {"temperature_2m": -2.0, "dew_point_2m": -4.0} | changes
    return {n: Reading(v, T - timedelta(hours=1), T, None if v is not None else "MISSING_HOUR") for n, v in values.items()}


def test_the_packaged_rules_are_the_owners_three_levels():
    rules = packaged_rules()
    assert rules.release == "RULES" and rules.publishable and rules.exposure_assessment == "ASSESSED"
    assert [(r.rule_id, r.tier, [(c.input, c.operator, c.threshold, c.unit) for c in r.when]) for r in rules.rules] == [
        ("C1-FREEZING-PRECIPITATION", Tier.HIGH, [("temperature_2m", "<=", 0, "°C"), ("precipitation", ">=", 1, "mm")]),
        ("C1-SNOWFALL-FORECAST", Tier.MODERATE, [("snowfall", ">", 0, "cm")]),
        ("C1-FREEZING-AIR", Tier.MODERATE, [("temperature_2m", "<=", 0, "°C")]),
    ]
    assert rules.default_rule_id == "C1-DEFAULT-NO-WARNING"
    assert any("not assessed" in text for text in rules.limitations)


@pytest.mark.parametrize("temperature, precipitation, snowfall, tier", [
    (0.0, 1.0, 0.0, Tier.HIGH),  # exactly at both limits
    (0.1, 1.0, 0.0, Tier.LOW),  # a tenth of a degree warmer: rain
    (0.0, 0.9, 0.0, Tier.MODERATE),  # a tenth of a millimetre less: freezing air only
    (0.0, 0.0, 0.0, Tier.MODERATE),
    (0.1, 0.0, 0.0, Tier.LOW),
    (3.0, 5.0, 0.01, Tier.MODERATE),  # the smallest snowfall Open-Meteo reports, in warmer air
    (-8.0, 6.7, 4.2, Tier.HIGH),  # the strongest rule wins
])
def test_each_level_starts_exactly_at_its_limit(temperature, precipitation, snowfall, tier):
    exposure = evaluate(packaged_rules(), readings(temperature_2m=temperature, precipitation=precipitation, snowfall=snowfall))
    assert exposure.tier is tier
    assert len(exposure.threshold_tests) == 4  # every condition is shown with its value, never only the verdict


@pytest.mark.parametrize("gone", ["temperature_2m", "dew_point_2m", "precipitation"])
def test_missing_required_data_is_unknown_never_low(gone):
    exposure = evaluate(packaged_rules(), readings(**{gone: None}))
    assert exposure.tier is Tier.UNKNOWN and exposure.missing


def test_missing_snowfall_switches_off_only_its_own_rule():
    """PRD 7.1: snowfall is optional, and a rule that could not be checked is named."""
    exposure = evaluate(packaged_rules(), readings(snowfall=None))
    assert exposure.tier is Tier.MODERATE and exposure.omitted_rules == ("C1-SNOWFALL-FORECAST",)


def test_a_dry_trip_is_lower_everywhere_and_passes_with_access_unverified(data):
    loaded = load_context(data, "LIVE", packaged_rules())
    result = assess_public(request(loaded), loaded.context, FETCHED)
    validator("AssessResponse").validate(result)
    tiers = {t["exposure_tier"] for leg in ("outbound", "return") for t in result[leg]["traversals"]}
    assert tiers == {"LOW"} and result["exposure_assessment"] == "ASSESSED" and result["exposure_notice"] is None
    # No official source covers the road (D12): the model checks pass, and access stays unverified.
    assert result["status"] == "MODEL_CHECKS_PASS_ACCESS_UNVERIFIED" and result["access_summary"] == "UNKNOWN"
    assert result["distance_by_tier_m"] is not None and result["delay_cases"]
    assert result["source_limitations"][0] == packaged_rules().limitations[0]


def test_snow_at_one_point_raises_only_the_stretches_it_serves(data):
    store_weather(data, LATER, snow=("NARKANDA",))
    loaded = load_context(data, "LIVE", packaged_rules())
    result = assess_public(request(loaded), loaded.context, LATER)
    validator("AssessResponse").validate(result)
    point_of = {s["segment_id"]: s["weather_point_id"] for s in loaded.response["segments"]}
    for leg in ("outbound", "return"):
        for t in result[leg]["traversals"]:
            assert t["exposure_tier"] == ("MODERATE" if point_of[t["segment_id"]] == "NARKANDA" else "LOW")
    moderate = sum(result["distance_by_tier_m"][leg]["MODERATE"] for leg in ("outbound", "return"))
    assert moderate > 0
    # MODERATE is a warning, not a failure: the trip still passes the model checks.
    assert result["status"] == "MODEL_CHECKS_PASS_ACCESS_UNVERIFIED"
    assert any(w["code"] == "MODERATE_EXPOSURE" for w in result["warnings"])


def test_the_assessed_release_is_public_whatever_the_not_assessed_gate_says(data, closed_gate):
    """The gate of E5 holds back only a release that assesses nothing."""
    response = context_public(data, "LIVE")
    validator("ContextResponse").validate(response)
    assert response["exposure_notice"] is None and response["exposure_assessment"] == "ASSESSED"
