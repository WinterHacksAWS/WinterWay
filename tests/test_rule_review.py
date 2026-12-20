"""The rule review tool (PRD 7.1 review evidence). EVERY NUMBER HERE IS A TEST VALUE."""

import json

from scripts import rule_review
from scripts.common import ROOT
from tests.test_c1_rules import COLD, SHADE, SNOW, WET, condition, file, rule


def test_the_packaged_snowfall_rule_reviews_clean():
    """The owner's prototype fires at the smallest reported snowfall, not at none, and a missing
    snowfall hour gives UNKNOWN because no rule could then be evaluated."""
    result = rule_review.review((ROOT / "config" / "c1_ruleset.json").read_bytes())
    assert result["problems"] == [] and result["publishable"] is True
    (rule,) = result["rules"]
    assert (rule["rule_id"], rule["tier"], rule["conditions"]) == ("C1-SNOWFALL-FORECAST", "MODERATE", ["snowfall > 0 cm"])
    cases = {c["case"]: c for c in rule["cases"]}
    assert cases["fires"]["tier"] == "MODERATE" and cases["just outside"]["tier"] == "LOW"
    assert cases["missing input"]["tier"] == "UNKNOWN" and cases["missing input"]["rule_omitted"]
    assert rule["rationale"] and rule["falsified_by"]


def test_the_archived_rule_free_release_has_nothing_to_review():
    result = rule_review.review((ROOT / "tests" / "fixtures" / "rules" / "exposure_not_assessed.json").read_bytes())
    assert result["rules"] == [] and result["problems"] == [] and result["publishable"] is True
    assert "NO_RULES_CONFIGURED" in rule_review.markdown(result)


def test_every_rule_fires_at_its_boundary_and_not_one_step_past_it():
    result = rule_review.review(file(COLD, WET, SNOW, SHADE))
    assert result["problems"] == []
    for r in result["rules"]:
        cases = {c["case"]: c for c in r["cases"]}
        assert cases["fires"]["rule_fired"] is True
        assert all(not c["rule_fired"] for c in r["cases"] if c["case"] == "just outside")
        assert all(c["rule_omitted"] for c in r["cases"] if c["case"] == "missing input")


def test_a_high_rule_shows_what_removing_shade_changes():
    result = rule_review.review(file(SHADE))
    shade = next(c for c in result["rules"][0]["cases"] if c["case"] == "shade removed")
    assert shade["rule_fired"] is False and shade["tier"] != "HIGH"


def test_missing_required_input_is_unknown():
    result = rule_review.review(file(COLD))
    case = next(c for c in result["rules"][0]["cases"] if c["case"] == "missing input")
    assert case["tier"] == "UNKNOWN"


def test_a_rule_that_can_never_fire_is_reported():
    impossible = rule("TEST-never", "MODERATE", condition("temperature_2m", "<", 1.0), condition("temperature_2m", ">", 2.0))
    result = rule_review.review(file(impossible))
    assert any("does not fire" in p for p in result["problems"])


def test_a_high_rule_without_rationale_is_reported():
    bare = rule("TEST-bare", "HIGH", condition("temperature_2m", "<", 1.0), condition("precipitation", ">", 1.0))
    bare["rationale"] = ""
    result = rule_review.review(file(bare))
    assert any("no dated rationale" in p for p in result["problems"])
