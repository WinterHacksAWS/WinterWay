"""Engine rules beyond the PRD 14 example, checked against a naive reference."""

from dataclasses import replace
from datetime import timedelta
from fractions import Fraction

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from backend.domain.access import resolve_access
from backend.domain.assess import assess
from backend.domain.comparisons import compare_stays, journey_resilience
from backend.domain.models import (
    Accessibility,
    Direction,
    Exposure,
    LegName,
    Provenance,
    RecordKind,
    Route,
    RouteError,
    Segment,
    Tier,
    TripInputs,
    VehicleEffect,
    WeatherFreshness,
)
from backend.domain.trip import Evaluator
from tests.fixtures.two_segment import HIGH_ON_B, ROUTE, A, B, at, context, record, run

START = at("09:30")
MINUTE = timedelta(minutes=1)


def make_route(lengths):
    segments, position = [], 0
    for i, length in enumerate(lengths):
        segments.append(Segment(f"S{i}", position, position + length))
        position += length
    return Route(tuple(segments), {"START": 0, "END": position})


lengths = st.lists(st.integers(1, 2_500_000), min_size=1, max_size=12)


# --- Timing (T08) -----------------------------------------------------------


@given(lengths, st.integers(0, 240))
def test_timing_matches_exact_arithmetic(values, stay):
    trip = Evaluator(context(route=make_route(values)), "START", "END", "UNSPECIFIED").trip(
        START, stay
    )
    for leg in (trip.outbound, trip.return_):
        travelled = 0
        for t in leg.traversals:
            for actual, half_mm in (
                (t.entry, 2 * travelled),
                (t.passage, 2 * travelled + t.segment.length_mm),
                (t.exit, 2 * (travelled + t.segment.length_mm)),
            ):
                exact_us = Fraction(half_mm, 2) * 3600 * 1_000_000 / 28_000_000
                actual_us = (actual - leg.departure) // timedelta(microseconds=1)
                assert abs(actual_us - exact_us) <= Fraction(1, 2)
            travelled += t.segment.length_mm
        for before, after in zip(leg.traversals, leg.traversals[1:]):
            assert before.exit == after.entry
        assert leg.arrival == leg.traversals[-1].exit
    assert trip.return_.departure == trip.outbound.arrival + stay * MINUTE
    assert (
        trip.return_.arrival - trip.return_.departure
        == trip.outbound.arrival - trip.outbound.departure
    )


@given(lengths, st.data())
def test_tier_distances_conserve_leg_length(values, data):
    tiers = {f"S{i}": data.draw(st.sampled_from(list(Tier))) for i in range(len(values))}

    def exposure(segment, _):
        tier = tiers[segment.segment_id]
        return Exposure(tier, missing=("GAP",) if tier is Tier.UNKNOWN else ())

    trip = Evaluator(
        context(route=make_route(values), exposure=exposure), "START", "END", "UNSPECIFIED"
    ).trip(START, 60)
    for leg in (trip.outbound, trip.return_):
        assert sum(leg.tier_mm.values()) == sum(values)


def test_reversed_request_keeps_chainage():
    r = run(origin_waypoint_id="END", destination_waypoint_id="START")
    assert r["outbound"]["direction"] == "DECREASING_CHAINAGE"
    assert [t["segment_id"] for t in r["outbound"]["traversals"]] == ["B", "A"]
    assert r["outbound"]["traversals"][0]["start_chainage_m"] == 1400
    assert [p["segment_id"] for p in r["segment_pairs"]] == ["A", "B"]


def test_subroute_uses_only_its_own_segments():
    route = Route((A, B), {"START": 0, "MID": 1_400_000, "END": 2_800_000})
    r = run(context(route=route), origin_waypoint_id="MID")
    assert [t["segment_id"] for t in r["outbound"]["traversals"]] == ["B"]
    assert r["outbound"]["length_m"] == 1400


@pytest.mark.parametrize(
    "segments, waypoints",
    [
        ((), {}),
        ((A, Segment("B", 1_500_000, 2_800_000)), {}),
        ((A, Segment("A", 1_400_000, 2_800_000)), {}),
        ((A, B), {"MID": 1_000_000}),
        ((Segment("Z", 5, 5),), {}),
    ],
)
def test_bad_route_assets_are_rejected(segments, waypoints):
    with pytest.raises(RouteError):
        Route(segments, waypoints)


# --- Ranges -----------------------------------------------------------------


def test_ranges_merge_only_neighbours_of_the_same_tier():
    tiers = dict(zip("abcde", [Tier.HIGH, Tier.HIGH, Tier.UNKNOWN, Tier.HIGH, Tier.LOW]))
    segments = tuple(Segment(k, i * 1000, (i + 1) * 1000) for i, k in enumerate(tiers))

    def exposure(segment, _):
        tier = tiers[segment.segment_id]
        return Exposure(tier, missing=("GAP",) if tier is Tier.UNKNOWN else ())

    route = Route(segments, {"START": 0, "END": 5000})
    ranges = run(context(route=route, exposure=exposure))["contiguous_ranges"]
    assert [(r["leg"], r["tier"], r["segment_ids"]) for r in ranges] == [
        ("OUTBOUND", "HIGH", ["a", "b"]),
        ("OUTBOUND", "UNKNOWN", ["c"]),
        ("OUTBOUND", "HIGH", ["d"]),
        ("RETURN", "HIGH", ["d"]),
        ("RETURN", "UNKNOWN", ["c"]),
        ("RETURN", "HIGH", ["b", "a"]),
    ]


@pytest.mark.parametrize(
    "out, back, change",
    [
        (Tier.ELEVATED, Tier.LOW, "BETTER_ON_RETURN"),
        (Tier.ELEVATED, Tier.MODERATE, "BETTER_ON_RETURN"),
        (Tier.MODERATE, Tier.ELEVATED, "WORSE_ON_RETURN"),
        (Tier.LOW, Tier.MODERATE, "WORSE_ON_RETURN"),
        (Tier.HIGH, Tier.HIGH, "SAME"),
        (Tier.UNKNOWN, Tier.LOW, "UNKNOWN_PAIR"),
    ],
)
def test_change_between_legs(out, back, change):
    def exposure(_, passage):
        tier = out if passage < at("10:00") else back
        return Exposure(tier, missing=("GAP",) if tier is Tier.UNKNOWN else ())

    pairs = run(context(exposure=exposure))["segment_pairs"]
    assert {p["change"] for p in pairs} == {change}
    assert not any(p["new_high_on_return"] for p in pairs)


# --- Comparisons against brute force (T09, T16) -----------------------------

# One outcome per 15-minute block of the fixture day for each segment.
outcomes = st.sampled_from([Tier.LOW, Tier.LOW, Tier.ELEVATED, Tier.HIGH, Tier.UNKNOWN])
schedules = st.fixed_dictionaries(
    {"A": st.lists(outcomes, min_size=40, max_size=40),
     "B": st.lists(outcomes, min_size=40, max_size=40)}
)


def scheduled_context(schedule):
    def exposure(segment, passage):
        block = (passage - START) // (15 * MINUTE)
        tier = schedule[segment.segment_id][block]
        return Exposure(tier, missing=("GAP",) if tier is Tier.UNKNOWN else ())

    return context(exposure=exposure)


def fresh_trip(ctx, departure, stay):
    """No reuse: a new evaluator for every trip."""
    return Evaluator(ctx, "START", "END", "UNSPECIFIED").trip(departure, stay)


@settings(max_examples=300)
@given(schedules, st.sampled_from([0, 30, 60]), st.integers(0, 240))
def test_jrm_matches_naive_sweep(schedule, delay, stay):
    ctx = scheduled_context(schedule)
    departure = START + delay * MINUTE
    trips = [fresh_trip(ctx, departure + o * MINUTE, stay) for o in range(0, 121, 15)]
    first_bad = next((i for i, t in enumerate(trips) if not t.model_pass), None)
    if first_bad is None:
        expected = ("CAPPED", 120)
    elif trips[first_bad].known_failure:
        expected = (
            ("INFEASIBLE_AT_BASELINE", None) if first_bad == 0
            else ("ZERO_SLACK", 0) if first_bad == 1
            else ("LIMITED", (first_bad - 1) * 15)
        )
    else:
        expected = ("INSUFFICIENT_DATA", None)

    evaluator = Evaluator(ctx, "START", "END", "UNSPECIFIED")
    jrm = journey_resilience(evaluator, departure, stay)
    assert (jrm.state.value, jrm.margin_min) == expected
    # Work, not time: one trip per tested offset and nothing after the sweep stops.
    assert evaluator.trips_computed == len(jrm.tested_offsets) <= 9
    assert evaluator.legs_computed <= 18


@settings(max_examples=300)
@given(schedules, st.integers(0, 240), st.integers(0, 240))
def test_stay_search_matches_naive_scan(schedule, planned, other):
    minimum = min(planned, other)
    ctx = scheduled_context(schedule)
    evaluator = Evaluator(ctx, "START", "END", "UNSPECIFIED")
    original = evaluator.trip(START, planned)
    result = compare_stays(evaluator, original, minimum)

    assert len(result.tested) <= 16
    # The original, the tested stays, and at most one earlier option. The outbound is reused.
    assert evaluator.trips_computed <= 1 + len(result.tested) + 1
    assert evaluator.legs_computed == evaluator.trips_computed + 1
    if not original.outbound.model_pass:
        assert result.state == "OUTBOUND_UNRESOLVED"
        return
    if not original.complete:
        assert result.state == "INSUFFICIENT_DATA"
        return
    if original.model_pass:
        assert result.state == "KEEP_PLAN"
        return

    grid = []
    stay = planned - 15
    while stay >= minimum:
        grid.append(fresh_trip(ctx, START, stay))
        stay -= 15
    decisive = next((t for t in grid if not t.known_failure), None)
    if not grid:
        assert result.state == "NO_GRID_POINT"
    elif decisive is None:
        assert result.state == "NO_PASSING_TIME_FOUND"
    elif not decisive.model_pass:
        assert result.state == "INSUFFICIENT_DATA"
        assert result.candidate is None
    else:
        assert result.state == "CHANGE_FOUND"
        assert result.candidate == decisive
        assert result.candidate_overrun == fresh_trip(ctx, START, decisive.stay_min + 15)
        assert result.candidate.outbound is original.outbound


def test_delay_windows_share_thirteen_plans():
    ctx = context(("B", "20:00", "20:01", Tier.HIGH))
    evaluator = Evaluator(ctx, "START", "END", "UNSPECIFIED")
    for delay in (0, 30, 60):
        journey_resilience(evaluator, START + delay * MINUTE, 120)
    assert evaluator.legs_computed == 26
    assert evaluator.trips_computed == 13


# --- Coverage and freshness -------------------------------------------------


def test_return_beyond_coverage_keeps_the_known_outbound():
    r = run(context(coverage_end=at("11:38")))
    assert r["distance_by_tier_m"]["outbound"]["LOW"] == 2800
    assert r["distance_by_tier_m"]["return"]["UNKNOWN"] == 2800
    assert r["status"] == "INSUFFICIENT_DATA"
    assert r["missing"][0]["reasons"] == ["OUTSIDE_DATA_COVERAGE"]


def test_stale_weather_never_yields_a_pass():
    r = run(context(weather_freshness=WeatherFreshness.STALE), stay_minutes=90)
    assert r["status"] == "INSUFFICIENT_DATA"


def test_exposure_cannot_hide_missing_input():
    with pytest.raises(ValueError):
        Exposure(Tier.LOW, missing=("temperature_2m",))
    with pytest.raises(ValueError):
        Exposure(Tier.UNKNOWN)


# --- Official access (foundation for T10) -----------------------------------


def access(*records, vehicle="UNSPECIFIED", entry="09:30", exit_="09:33", **overrides):
    return resolve_access(
        context(records=records, **overrides), A, Direction.INCREASING_CHAINAGE,
        at(entry), at(exit_), vehicle,
    )


def test_closure_uses_the_whole_half_open_traversal():
    assert access(record(start="09:32")).blocking  # after the midpoint
    assert not access(record(start="09:33")).blocking  # starts exactly at exit
    assert not access(record(start="09:00", end="09:30")).blocking  # cleared at entry


def test_old_closure_still_blocks():
    old = record(confirmed=at("08:00") - timedelta(hours=12))
    result = access(old)
    assert result.blocking and result.quality == "STALE"
    newer = record(confirmed=at("08:00") - timedelta(hours=11, minutes=59))
    assert access(newer).quality == "FRESH"


def test_opening_must_be_timely_and_cover_the_traversal():
    good = record(RecordKind.OPEN, end="10:00")
    assert access(good).accessibility is Accessibility.OPEN
    for bad in (
        replace(good, end=at("09:32")),
        replace(good, end=None),
        replace(good, confirmed=at("08:00") - timedelta(hours=12)),
    ):
        assert access(bad).accessibility is Accessibility.UNKNOWN


def test_conflicting_records_are_contested_and_stay_closed():
    result = access(record(), record(RecordKind.OPEN, end="10:00", record_id="other"))
    assert (result.accessibility, result.quality) == ("CLOSED", "CONTESTED")


@pytest.mark.parametrize(
    "effects, status",
    [
        ({"UNSPECIFIED": VehicleEffect.BLOCKS}, "NOT_ADVISABLE_OFFICIAL"),
        ({}, "INSUFFICIENT_DATA"),
        ({"UNSPECIFIED": VehicleEffect.PERMITS}, "MODEL_CHECKS_PASS_ACCESS_UNVERIFIED"),
    ],
)
def test_restriction_by_vehicle(effects, status):
    rule = record(RecordKind.RESTRICTED, vehicle_effects=effects)
    r = run(context(records=(rule,)), stay_minutes=90)
    assert r["status"] == status
    assert r["access_summary"] == "RESTRICTED"
    assert "RESTRICTION_APPLIES" in {w["code"] for w in r["warnings"]}


def test_access_never_changes_the_weather_tier():
    plain, closed = run(), run(context(records=(record(),)))
    assert plain["distance_by_tier_m"] == closed["distance_by_tier_m"]


# --- Trace identity (T11) ---------------------------------------------------


def test_traces_are_reproducible_and_do_not_collide():
    first, second = run(), run()
    assert first == second
    ids = [t["trace_id"] for t in first["traces"]]
    assert len(set(ids)) == 4
    linked = [t["trace_id"] for leg in ("outbound", "return") for t in first[leg]["traversals"]]
    assert linked == ids
    other = run(context(versions={"route": "fixture-route-1", "ruleset": "fixture-rules-2"}))
    assert not set(ids) & {t["trace_id"] for t in other["traces"]}


def test_context_decides_everything_and_engine_is_pure():
    inputs = TripInputs("START", "END", START, 120, 90, "UNSPECIFIED")
    ctx = context(HIGH_ON_B)
    assert ctx.route is ROUTE and ctx.provenance is Provenance.SIMULATED
    assert assess(ctx, inputs) == assess(ctx, inputs)
    assert Evaluator(ctx, "START", "END", "X").trip(START, 1).outbound.name is LegName.OUTBOUND
