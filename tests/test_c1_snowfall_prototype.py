"""The packaged C1 rules: the owner's snowfall prototype (D1 revisited, 20 December 2026; T06).

One rule: a stretch is MODERATE when the forecast shows snowfall (more than 0 cm) in the hour it is
passed (PRD 6.2). Nothing is ever ELEVATED or HIGH (P5). With every required input present and no
snowfall, the stretch is LOW, with the note that ice, frost and the road surface were not assessed
(P6 option a). Missing data is UNKNOWN, never LOW.

The threshold is the owner's and is read from config/c1_ruleset.json. Every weather value here is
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


def test_the_packaged_rule_is_the_owners_snowfall_prototype():
    rules = packaged_rules()
    assert rules.release == "RULES" and rules.publishable and rules.exposure_assessment == "ASSESSED"
    (rule,) = rules.rules
    assert (rule.rule_id, rule.tier) == ("C1-SNOWFALL-FORECAST", Tier.MODERATE)
    assert [(c.input, c.operator, c.threshold, c.unit) for c in rule.when] == [("snowfall", ">", 0, "cm")]
    assert rules.default_rule_id == "C1-DEFAULT-NO-SNOWFALL"
    assert any("not assessed" in text for text in rules.limitations)


@pytest.mark.parametrize("snowfall, tier, rule_id", [
    (0.0, Tier.LOW, "C1-DEFAULT-NO-SNOWFALL"),
    (0.01, Tier.MODERATE, "C1-SNOWFALL-FORECAST"),  # the smallest amount Open-Meteo reports
    (12.0, Tier.MODERATE, "C1-SNOWFALL-FORECAST"),  # never more than MODERATE
])
def test_snowfall_in_the_hour_decides(snowfall, tier, rule_id):
    exposure = evaluate(packaged_rules(), readings(snowfall=snowfall))
    assert (exposure.tier, exposure.rule_ids) == (tier, (rule_id,))
    (test,) = exposure.threshold_tests  # the reason is shown with its value, never only the verdict
    assert (test["input"], test["value"], test["met"]) == ("snowfall", snowfall, tier is Tier.MODERATE)


@pytest.mark.parametrize("gone", ["snowfall", "temperature_2m", "dew_point_2m", "precipitation"])
def test_missing_data_is_unknown_never_low(gone):
    exposure = evaluate(packaged_rules(), readings(**{gone: None}))
    assert exposure.tier is Tier.UNKNOWN and exposure.missing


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
