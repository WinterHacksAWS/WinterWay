"""PRD 14: every stated outcome of the two-segment journey (T08, T09, T15, T16)."""

import json

import pytest

from backend.domain.models import RecordKind, Tier
from tests import update_golden
from tests.fixtures import two_segment as fx
from tests.fixtures.two_segment import HIGH_ON_B, at, context, record, run

PASS = "MODEL_CHECKS_PASS_ACCESS_UNVERIFIED"


def ist(clock: str) -> str:
    from backend.domain.timing import iso_utc

    return iso_utc(at(clock))


def passages(response, leg):
    return {t["segment_id"]: t["passage_utc"] for t in response[leg]["traversals"]}


def test_baseline_times():
    r = run()
    assert passages(r, "outbound") == {"A": ist("09:31:30"), "B": ist("09:34:30")}
    assert r["destination_arrival_utc"] == ist("09:36")
    assert r["return_departure_utc"] == ist("11:36")
    assert passages(r, "return") == {"B": ist("11:37:30"), "A": ist("11:40:30")}
    assert [t["segment_id"] for t in r["return"]["traversals"]] == ["B", "A"]
    assert r["home_arrival_utc"] == ist("11:42")


@pytest.mark.parametrize(
    "stay, leave, b_mid, home, high_m, status, margin, state, late_status",
    [
        (120, "11:36", "11:37:30", "11:42", 1400, "HIGH_EXPOSURE",
         None, "INFEASIBLE_AT_BASELINE", "HIGH_EXPOSURE"),
        (105, "11:21", "11:22:30", "11:27", 0, PASS, 0, "ZERO_SLACK", "HIGH_EXPOSURE"),
        (90, "11:06", "11:07:30", "11:12", 0, PASS, 15, "LIMITED", PASS),
    ],
)
def test_stay_table(stay, leave, b_mid, home, high_m, status, margin, state, late_status):
    r = run(stay_minutes=stay)
    assert r["return_departure_utc"] == ist(leave)
    assert passages(r, "return")["B"] == ist(b_mid)
    assert r["home_arrival_utc"] == ist(home)
    assert r["distance_by_tier_m"]["return"]["HIGH"] == high_m
    assert r["status"] == status
    assert (r["jrm"]["margin_min"], r["jrm"]["state"]) == (margin, state)
    assert r["overrun_result"]["status"] == late_status
    assert r["access_summary"] == "UNKNOWN"


def assert_contains(actual, expected, path="$"):
    if isinstance(expected, dict):
        for key, value in expected.items():
            assert_contains(actual[key], value, f"{path}.{key}")
    else:
        assert actual == expected, path


def test_prd_expected_partial_response():
    """Copied verbatim from PRD 14."""
    assert_contains(run(), json.loads("""
    {
      "status": "HIGH_EXPOSURE",
      "model_pass": false,
      "complete": true,
      "access_summary": "UNKNOWN",
      "jrm": {"margin_min": null, "state": "INFEASIBLE_AT_BASELINE"},
      "adjustment": {
        "state": "CHANGE_FOUND",
        "minimum_stay_min": 90,
        "step_min": 15,
        "stay_reduction_min": 15,
        "candidate": {"stay_minutes": 105, "status": "MODEL_CHECKS_PASS_ACCESS_UNVERIFIED"},
        "overrun_result": {"extra_stay_min": 15, "status": "HIGH_EXPOSURE"},
        "earlier_option": {"stay_minutes": 90, "overrun_model_pass": true}
      }
    }"""))


def test_adjustment_explains_what_changed():
    a = run()["adjustment"]
    assert a["changed_segment_ids"] == ["B"]
    assert a["tier_delta_m"] == {
        "LOW": 1400, "MODERATE": 0, "ELEVATED": 0, "HIGH": -1400, "UNKNOWN": 0,
    }
    assert a["limitations"] == ["OVERRUN_REINTRODUCES_HIGH", "ACCESS_UNVERIFIED"]
    assert a["tested_stays"] == [{"stay_minutes": 105, "status": PASS}]


def test_same_stretch_is_paired_across_legs():
    r = run()
    b = next(p for p in r["segment_pairs"] if p["segment_id"] == "B")
    assert (b["outbound_tier"], b["return_tier"]) == ("LOW", "HIGH")
    assert b["change"] == "WORSE_ON_RETURN" and b["new_high_on_return"]
    assert b["rules_added"] == ["fixture-high"] and b["rules_removed"] == ["fixture-low"]
    assert r["comparison_segment_id"] == "B"
    assert r["new_high_on_return_m"] == 1400


def test_initial_delay_and_overrun_are_different_questions():
    """Disambiguation test: the hazard sits on the outbound leg only."""
    ctx = context(("A", "09:45", "10:00", Tier.HIGH))
    r = run(ctx, stay_minutes=90)
    assert r["status"] == PASS
    assert (r["jrm"]["margin_min"], r["jrm"]["state"]) == (0, "ZERO_SLACK")
    assert r["jrm"]["limiting_segment"] == {
        "segment_id": "A", "leg": "OUTBOUND", "issue": "HIGH_EXPOSURE",
        "passage_utc": ist("09:46:30"),
    }
    assert r["overrun_result"]["model_pass"] is True


# --- Negative cases ---------------------------------------------------------


def test_minimum_110_leaves_no_grid_point():
    a = run(minimum_stay_minutes=110)["adjustment"]
    assert (a["state"], a["candidate"], a["tested_count"]) == ("NO_GRID_POINT", None, 0)


@pytest.mark.parametrize("minimum, tested", [(104, [105]), (105, [105]), (106, []), (90, [105, 90]), (91, [105])])
def test_search_never_goes_below_the_minimum(minimum, tested):
    ctx = context(("B", "10:50", "12:30", Tier.HIGH))  # Nothing in range passes.
    a = run(ctx, minimum_stay_minutes=minimum)["adjustment"]
    assert [t["stay_minutes"] for t in a["tested_stays"]] == tested


def test_minimum_105_has_no_earlier_option():
    a = run(minimum_stay_minutes=105)["adjustment"]
    assert a["state"] == "CHANGE_FOUND"
    assert a["candidate"]["stay_minutes"] == 105
    assert a["earlier_option"] is None
    assert "NO_EARLIER_OPTION_WITHIN_MINIMUM" in a["limitations"]


def test_unknown_at_nearest_stay_stops_the_claim():
    ctx = context(HIGH_ON_B, ("B", "11:20", "11:25", Tier.UNKNOWN))
    a = run(ctx)["adjustment"]
    assert a["state"] == "INSUFFICIENT_DATA"
    assert a["candidate"] is None and a["earlier_option"] is None
    assert a["tested_stays"] == [{"stay_minutes": 105, "status": "INSUFFICIENT_DATA"}]


def test_closure_suppresses_the_suggestion_and_keeps_the_high():
    r = run(context(records=(record(),)))
    assert r["status"] == "NOT_ADVISABLE_OFFICIAL"
    assert r["adjustment"]["state"] == "OFFICIAL_BLOCK"
    assert r["adjustment"]["candidate"] is None
    assert r["access_summary"] == "CLOSED"
    assert r["simulated_evidence"] is True
    assert {"OFFICIAL_BLOCK", "HIGH_EXPOSURE"} <= {w["code"] for w in r["warnings"]}


def test_high_outbound_cannot_be_repaired():
    r = run(context(HIGH_ON_B, ("A", "09:30", "09:40", Tier.HIGH)))
    assert r["adjustment"]["state"] == "OUTBOUND_UNRESOLVED"
    assert r["adjustment"]["reasons"] == ["OUTBOUND_HIGH", "RETURN_HIGH"]
    assert r["adjustment"]["candidate"] is None


def test_jrm_never_crosses_an_earlier_failure():
    """Passes at 0, fails at +15, passes again at +30."""
    ctx = context(("B", "11:30", "11:45", Tier.HIGH))
    r = run(ctx, stay_minutes=105)
    assert (r["jrm"]["margin_min"], r["jrm"]["tested_offsets_min"]) == (0, [0, 15])
    later = r["delay_cases"][1]
    assert later["delay_min"] == 30 and later["model_pass"] is True


# --- Remaining adjustment states and constraints ----------------------------


def test_passing_plan_is_kept():
    a = run(stay_minutes=90, minimum_stay_minutes=60)["adjustment"]
    assert (a["state"], a["tested_count"]) == ("KEEP_PLAN", 0)


def test_minimum_stay_must_be_supplied():
    assert run(minimum_stay_minutes=None)["adjustment"]["state"] == "MINIMUM_REQUIRED"


def test_no_passing_time_found():
    a = run(context(("B", "10:00", "12:30", Tier.HIGH)))["adjustment"]
    assert (a["state"], a["tested_count"]) == ("NO_PASSING_TIME_FOUND", 2)


def test_missing_return_data_is_insufficient_not_low():
    r = run(context(("B", "11:30", "12:30", Tier.UNKNOWN)))
    assert r["status"] == "INSUFFICIENT_DATA" and r["complete"] is False
    assert r["adjustment"]["state"] == "INSUFFICIENT_DATA"
    assert r["distance_by_tier_m"]["return"]["UNKNOWN"] == 1400
    assert r["unknown_pair_m"] == 1400
    assert {p["change"] for p in r["segment_pairs"]} == {"UNKNOWN_PAIR", "SAME"}


def test_high_and_unknown_together_keep_both():
    r = run(context(HIGH_ON_B, ("A", "11:30", "12:30", Tier.UNKNOWN)))
    assert (r["status"], r["complete"]) == ("HIGH_EXPOSURE", False)
    assert r["missing"] == [{"segment_id": "A", "leg": "RETURN", "reasons": ["FIXTURE_GAP"]}]
    assert r["jrm"]["state"] == "INFEASIBLE_AT_BASELINE"
    assert r["adjustment"]["state"] == "INSUFFICIENT_DATA"


def test_jrm_unknown_before_failure_is_not_a_margin():
    ctx = context(("B", "11:30", "11:45", Tier.UNKNOWN), ("B", "11:45", "12:30", Tier.HIGH))
    jrm = run(ctx, stay_minutes=90)["jrm"]
    assert (jrm["state"], jrm["margin_min"]) == ("INSUFFICIENT_DATA", None)
    assert jrm["observed_lower_bound_min"] == 15


def test_jrm_caps_at_120():
    jrm = run(context(("B", "20:00", "20:01", Tier.HIGH)))["jrm"]
    assert (jrm["state"], jrm["margin_min"]) == ("CAPPED", 120)
    assert jrm["tested_offsets_min"] == list(range(0, 121, 15))


def test_remaining_and_increased_warnings_are_disclosed():
    ctx = context(HIGH_ON_B, ("B", "11:20", "11:25", Tier.ELEVATED))
    a = run(ctx)["adjustment"]
    assert a["candidate"]["distance_by_tier_m"]["return"]["ELEVATED"] == 1400
    assert {"WARNINGS_REMAIN", "WARNING_TIER_INCREASED"} <= set(a["limitations"])


def test_overrun_into_a_closure_is_not_called_weather():
    """The 105-minute stay is closed, the 90-minute one is before the closure."""
    ctx = context(HIGH_ON_B, records=(record(segments="B", start="11:20", end="11:30"),))
    a = run(ctx)["adjustment"]
    assert a["candidate"]["stay_minutes"] == 90
    assert a["exclusions"] == [{"stay_minutes": 105, "status": "NOT_ADVISABLE_OFFICIAL"}]
    assert "OVERRUN_HITS_OFFICIAL_BLOCK" in a["limitations"]
    assert "OVERRUN_REINTRODUCES_HIGH" not in a["limitations"]


def test_selected_delay_is_applied_once():
    r = run(selected_delay_min=30, stay_minutes=90)
    assert r["normalized_inputs"]["effective_departure_utc"] == ist("10:00")
    assert [c["effective_departure_utc"] for c in r["delay_cases"]] == [
        ist("09:30"), ist("10:00"), ist("10:30"),
    ]
    assert r["jrm"] == r["delay_cases"][1]["jrm"]


def test_same_itinerary_has_same_plan_however_requested():
    delayed = run(selected_delay_min=30)
    direct = run(departure_time_local="10:00")
    assert delayed["plan_id"] == direct["plan_id"]
    assert delayed["outbound"] == direct["outbound"] and delayed["return"] == direct["return"]
    assert delayed["comparison_id"] != direct["comparison_id"]


def test_using_the_suggestion_matches_its_preview_and_can_be_undone():
    before = run()
    preview = before["adjustment"]["candidate"]
    applied = run(stay_minutes=preview["stay_minutes"])
    for key in ("plan_id", "status", "home_arrival_utc", "distance_by_tier_m", "access_summary"):
        assert applied[key] == preview[key]
    assert applied["overrun_result"] == before["adjustment"]["overrun_result"]
    assert run() == before


def test_open_record_verifies_access():
    opening = record(RecordKind.OPEN, end="23:00")
    r = run(context(records=(opening,)), stay_minutes=90)
    assert r["status"] == "MODEL_CHECKS_PASS_ACCESS_VERIFIED"


def test_golden_response_is_current():
    """The TypeScript contract test reads this same file."""
    assert json.loads(update_golden.REQUEST.read_text("utf-8")) == fx.REQUEST
    assert json.loads(update_golden.RESPONSE.read_text("utf-8")) == run()
    assert json.loads(update_golden.NOT_ASSESSED.read_text("utf-8")) == update_golden.not_assessed()


def test_closure_after_the_midpoint_still_blocks_the_trip():
    """Return B is driven 11:36-11:39, with its midpoint at 11:37:30."""
    r = run(context(records=(record(segments="B", start="11:38"),)))
    assert r["status"] == "NOT_ADVISABLE_OFFICIAL"
    assert r["critical_segment"]["issue"] == "OFFICIAL_BLOCK"
    assert r["critical_segment"]["leg"] == "RETURN"


def test_stay_suggestion_is_relative_to_the_selected_delay():
    """A 90-minute stay passes at 09:30 but not when leaving home at 10:00."""
    shorter = {"stay_minutes": 90, "minimum_stay_minutes": 60}
    assert run(**shorter)["adjustment"]["state"] == "KEEP_PLAN"
    a = run(**shorter, selected_delay_min=30)["adjustment"]
    assert (a["state"], a["candidate"]["stay_minutes"]) == ("CHANGE_FOUND", 75)
    assert a["return_departure_utc"] == ist("11:21")
