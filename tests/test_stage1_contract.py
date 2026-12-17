"""M3 stage 1: the approved D11 contract in the engine, and evidence in a fixed order."""

import itertools
import re
from dataclasses import replace
from datetime import datetime, timedelta

import pytest

from backend.api.boundary import ApiError, assess_public
from backend.api.contract import SCHEMA, validator
from backend.domain import models
from backend.domain import assess as assess_module
from backend.domain.access import is_stale
from backend.domain.assess import assess
from backend.domain.models import (
    Direction,
    Provenance,
    RecordKind,
    SpatialMatch,
    Tier,
    TripInputs,
    VehicleEffect,
    Verification,
)
from tests.fixtures.two_segment import REQUEST, at, context, record, run

DEFS = SCHEMA["$defs"]
CALM = ("B", "20:00", "20:01", Tier.HIGH)

# Four notices on segment A at once: support, contradiction and two restrictions.
NOTICES = (
    record(RecordKind.CLOSED, record_id="d-closure", segments="A", end="09:31"),
    record(RecordKind.OPEN, record_id="b-opening", end="23:00", verification=Verification.VERIFIED),
    record(RecordKind.RESTRICTED, record_id="c-restriction", end="23:00", vehicle_effects={"UNSPECIFIED": VehicleEffect.PERMITS}),
    record(RecordKind.RESTRICTED, record_id="a-ended", end="09:00", vehicle_effects={"UNSPECIFIED": VehicleEffect.BLOCKS}),
)


def first_trace(result):
    return result["traces"][0]


# --- Evidence order never depends on load order ---------------------------------


def test_every_load_order_gives_the_same_response():
    results = [run(context(CALM, records=order)) for order in itertools.permutations(NOTICES)]
    assert len(results) == 24
    assert all(r == results[0] for r in results)


def test_evidence_lists_are_sorted_by_record_id():
    result = run(context(CALM, records=tuple(reversed(NOTICES))))
    trace = first_trace(result)
    assert trace["evidence_record_ids"] == ["a-ended", "b-opening", "c-restriction", "d-closure"]
    assert [e["record_id"] for e in trace["evidence_freshness"]] == trace["evidence_record_ids"]
    assert result["outbound"]["traversals"][0]["restrictions"] == ["c-restriction", "d-closure"]
    assert [r["record_id"] for r in result["official_records"]] == sorted(r.record_id for r in NOTICES)


def test_supporting_and_contradicting_notices_are_all_kept():
    trace = first_trace(run(context(CALM, records=NOTICES)))
    kinds = {r.record_id: r.kind for r in NOTICES}
    assert {kinds[i] for i in trace["evidence_record_ids"]} == {RecordKind.OPEN, RecordKind.CLOSED, RecordKind.RESTRICTED}


def test_record_ids_must_be_unique():
    with pytest.raises(ValueError, match="unique"):
        context(records=(record(), record()))


# --- Notice fields (D11) ---------------------------------------------------------


def notice(result, record_id):
    return next(r for r in result["official_records"] if r["record_id"] == record_id)


def test_a_notice_carries_every_approved_field():
    shown = notice(run(context(CALM, records=NOTICES)), "c-restriction")
    assert set(shown) == set(DEFS["OfficialRecord"]["properties"])
    assert shown["ingested_utc"] == "2026-01-01T01:30:00Z"
    assert shown["time_interpretation"] == "Synthetic times, used as written."
    assert shown["stale_from_utc"] == "2026-01-01T13:30:00Z"  # Confirmed at 07:00 IST, plus 12 hours.
    assert shown["superseded_by"] == []


def test_vehicle_groups_are_kept_and_answered_for_the_request():
    result = run(context(CALM, records=NOTICES))
    restriction = notice(result, "c-restriction")
    assert restriction["vehicle_applicability"] == [{"vehicle_class": "fixture group for UNSPECIFIED", "effect": "PERMITS"}]
    assert restriction["vehicle_effect"] == "PERMITS"
    assert notice(result, "d-closure")["vehicle_effect"] == "NOT_APPLICABLE"
    named = record(RecordKind.RESTRICTED, record_id="named", vehicle_groups=(("heavy vehicles", VehicleEffect.BLOCKS),))
    shown = notice(run(context(CALM, records=(named,))), "named")
    assert (shown["vehicle_applicability"], shown["vehicle_effect"]) == ([{"vehicle_class": "heavy vehicles", "effect": "BLOCKS"}], "UNRESOLVED")


@pytest.mark.parametrize(
    "direction, stated, shown",
    [
        (None, None, (["INCREASING_CHAINAGE", "DECREASING_CHAINAGE"], False)),
        (Direction.DECREASING_CHAINAGE, None, (["DECREASING_CHAINAGE"], True)),
    ],
)
def test_directions_keep_what_the_source_said(direction, stated, shown):
    r = notice(run(context(CALM, records=(record(direction=direction, direction_stated=stated),))), "fixture-record")
    assert (r["directions"], r["directions_stated"]) == shown


def test_segments_follow_the_road_and_replacements_are_sorted():
    r = record(segments="BA", superseded_by=("z-new", "m-new"))
    shown = notice(run(context(CALM, records=(r,))), "fixture-record")
    assert (shown["segment_ids"], shown["superseded_by"]) == (["A", "B"], ["m-new", "z-new"])


@pytest.mark.parametrize(
    "changes, quality",
    [
        ({}, "INSUFFICIENT"),  # The fixture's notices are unverified.
        ({"verification": Verification.VERIFIED}, "FRESH"),
        ({"verification": Verification.VERIFIED, "spatial_match": SpatialMatch.UNCERTAIN}, "INSUFFICIENT"),
        ({"verification": Verification.VERIFIED, "confirmed": at("07:00") - timedelta(hours=12)}, "STALE"),
    ],
)
def test_quality_labels_follow_the_approved_order(changes, quality):
    assert notice(run(context(CALM, records=(record(**changes),))), "fixture-record")["quality"] == quality


def test_an_opening_and_a_closure_together_are_contested():
    closure = record(verification=Verification.VERIFIED)
    opening = record(RecordKind.OPEN, record_id="opening", end="23:00", verification=Verification.VERIFIED)
    result = run(context(CALM, records=(closure, opening)))
    assert [r["quality"] for r in result["official_records"]] == ["CONTESTED", "CONTESTED"]


@pytest.mark.parametrize("kind", [RecordKind.CLOSED, RecordKind.OPEN, RecordKind.RESTRICTED])
def test_the_quality_label_decides_nothing(kind, monkeypatch):
    """Forcing every possible label changes nothing but the label, trace IDs included."""
    effects = {"UNSPECIFIED": VehicleEffect.BLOCKS} if kind is RecordKind.RESTRICTED else {}
    notice_ = record(kind, end="23:00", vehicle_effects=effects)
    answers = []
    for label in DEFS["EvidenceQuality"]["enum"]:
        monkeypatch.setattr(assess_module, "_quality", lambda *_, label=label: label)
        # The contract ties a label to verification, so ask the engine directly.
        result = assess(context(CALM, records=(notice_,)), TripInputs("START", "END", at("09:30"), 120, 90, "UNSPECIFIED"))
        assert {r.pop("quality") for r in result["official_records"]} == {label}
        answers.append(result)
    assert all(a == answers[0] for a in answers)


# --- Freshness at the request and on entry --------------------------------------


def test_freshness_is_given_both_when_asked_and_on_entry():
    live = {"mode": "LIVE", "provenance": Provenance.REAL, "ruleset_publishable": True}
    opening = record(RecordKind.OPEN, end="23:00", provenance=Provenance.REAL, confirmed=at("06:00"))
    ctx = context(("B", "01:00", "01:01", Tier.HIGH), **live, records=(opening,))
    result = assess_public({**REQUEST, "mode": "LIVE", "departure_time_local": "19:00"}, ctx, at("17:00"))
    entry = result["traces"][0]["evidence_freshness"][0]
    assert (entry["stale_at_request"], entry["stale_at_entry"]) == (False, True)
    assert result["official_records"][0]["stale"] is entry["stale_at_request"]
    validator("Trace").validate(result["traces"][0])
    validator("OfficialRecord").validate(result["official_records"][0])


@pytest.mark.parametrize("confirmed", ["07:00", "06:00", "00:00"])
def test_every_freshness_entry_matches_the_age_rules(confirmed):
    """With the request clock at the fixture's 08:00, entry ages run from 1.5 to 11.7 hours."""
    notices = tuple(replace(n, confirmed=at(confirmed)) for n in NOTICES)
    ctx = context(CALM, records=notices)
    result = run(ctx, departure_time_local="17:30", stay_minutes=60, minimum_stay_minutes=None)
    seen = 0
    for trace in result["traces"]:
        entry = datetime.fromisoformat(trace["entry_utc"].replace("Z", "+00:00"))
        for item in trace["evidence_freshness"]:
            r = next(n for n in notices if n.record_id == item["record_id"])
            assert item["stale_at_request"] is is_stale(r, ctx)
            assert item["stale_at_entry"] is is_stale(r, ctx, entry)
            seen += 1
    assert seen


# --- Fields later stages fill ----------------------------------------------------


def test_unfilled_trace_fields_say_why():
    trace = first_trace(run())
    assert trace["threshold_tests"] == []
    assert trace["solar_terrain"]["light"] == "UNKNOWN"
    for part in ("source_point", "solar_terrain"):
        missing = [k for k, v in trace[part].items() if v is None]
        assert [a["field"] for a in trace[part]["absent_values"]] == missing
        assert {a["reason"] for a in trace[part]["absent_values"]} == {"NOT_IMPLEMENTED"}


# --- Notices the domain refuses ---------------------------------------------------


@pytest.mark.parametrize(
    "changes, message",
    [
        ({"kind": RecordKind.RESTRICTED, "vehicle_effects": {"UNSPECIFIED": VehicleEffect.BLOCKS}, "vehicle_groups": ()}, "vehicle groups"),
        ({"superseded_by": ("fixture-record",)}, "replace itself"),
        ({"direction": None, "direction_stated": True}, "direction"),
        ({"direction": Direction.INCREASING_CHAINAGE, "direction_stated": False}, "direction"),
        ({"time_interpretation": "  "}, "times"),
    ],
)
def test_inconsistent_notices_are_refused(changes, message):
    with pytest.raises(ValueError, match=message):
        record(**changes)


# --- Errors and enums --------------------------------------------------------------


def test_every_error_has_its_own_correlation_id():
    ids = set()
    for _ in range(3):
        with pytest.raises(ApiError) as caught:
            assess_public({"stay_minutes": "long"}, context())
        validator("ErrorResponse").validate(caught.value.body)
        ids.add(caught.value.body["correlation_id"])
    assert len(ids) == 3 and all(re.fullmatch(r"err-[0-9a-f]{32}", i) for i in ids)


def test_python_enums_match_the_new_contract_enums():
    assert DEFS["AbsenceReason"]["enum"] == [str(v) for v in models.AbsenceReason]
    properties = DEFS["OfficialRecord"]["properties"]
    assert properties["spatial_match"]["enum"] == [str(v) for v in SpatialMatch]
    assert properties["verification"]["enum"] == [str(v) for v in Verification]
    assert DEFS["VehicleApplicability"]["properties"]["effect"]["enum"] == [str(v) for v in VehicleEffect]
