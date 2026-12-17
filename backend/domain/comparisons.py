"""The three separate timing questions (PRD 8.3-8.5).

* Leave home later   -> journey_resilience: moves every passage.
* Shorten my visit   -> compare_stays: moves the return leg only.
* Overrun the visit  -> overrun: moves the return leg only.
"""

from dataclasses import dataclass
from datetime import datetime, timedelta

from .models import Accessibility, AdjustmentState, JrmState, Tier
from .trip import Evaluator, Trip

STEP_MIN = 15
JRM_LIMIT_MIN = 120
DELAY_CASES_MIN = (0, 30, 60)


@dataclass(frozen=True)
class Jrm:
    state: JrmState
    margin_min: int | None
    tested_offsets: tuple[int, ...]
    limiting_offset: int | None = None
    limiting_trip: Trip | None = None
    observed_lower_bound: int | None = None


def journey_resilience(evaluator: Evaluator, departure: datetime, stay_min: int) -> Jrm:
    """Longest unbroken run of passing initial delays, starting at zero.

    The sweep stops at the first step that fails or is unknown, so a later
    pass can never bridge an earlier failure.
    """
    tested: list[int] = []
    for offset in range(0, JRM_LIMIT_MIN + 1, STEP_MIN):
        trip = evaluator.trip(departure + timedelta(minutes=offset), stay_min)
        tested.append(offset)
        if trip.model_pass:
            continue
        last_pass = offset - STEP_MIN if offset else None
        if not trip.known_failure:
            return Jrm(
                JrmState.INSUFFICIENT_DATA, None, tuple(tested), offset, trip, last_pass
            )
        if last_pass is None:
            return Jrm(JrmState.INFEASIBLE_AT_BASELINE, None, tuple(tested), offset, trip)
        state = JrmState.LIMITED if last_pass else JrmState.ZERO_SLACK
        return Jrm(state, last_pass, tuple(tested), offset, trip)
    return Jrm(JrmState.CAPPED, JRM_LIMIT_MIN, tuple(tested))


def overrun(evaluator: Evaluator, trip: Trip) -> Trip:
    """The same trip, leaving the destination one step late."""
    return evaluator.trip(trip.departure, trip.stay_min + STEP_MIN)


@dataclass(frozen=True)
class Adjustment:
    state: AdjustmentState
    reasons: tuple[str, ...] = ()
    tested: tuple[Trip, ...] = ()
    candidate: Trip | None = None
    candidate_overrun: Trip | None = None
    earlier: Trip | None = None
    limitations: tuple[str, ...] = ()


def compare_stays(evaluator: Evaluator, original: Trip, minimum_stay_min: int | None) -> Adjustment:
    """Find the smallest tested cut to the stay that passes the whole-trip check."""
    reasons = _reasons(original)

    def stop(state: AdjustmentState, tested=(), limitations=()) -> Adjustment:
        return Adjustment(state, reasons, tuple(tested), limitations=tuple(limitations))

    # This order is fixed by PRD 8.5.
    if original.blocked:
        return stop(AdjustmentState.OFFICIAL_BLOCK)
    if not original.outbound.model_pass:
        return stop(AdjustmentState.OUTBOUND_UNRESOLVED)
    if not original.complete or original.unresolved:
        return stop(AdjustmentState.INSUFFICIENT_DATA)
    if original.model_pass:
        return stop(AdjustmentState.KEEP_PLAN)
    if minimum_stay_min is None:
        return stop(AdjustmentState.MINIMUM_REQUIRED)

    stays = range(original.stay_min - STEP_MIN, minimum_stay_min - 1, -STEP_MIN)
    if not stays:
        return stop(AdjustmentState.NO_GRID_POINT, limitations=["BOUND_BY_MINIMUM_STAY"])

    tested: list[Trip] = []
    for stay in stays:
        trip = evaluator.trip(original.departure, stay)
        tested.append(trip)
        if trip.model_pass:
            return _change_found(evaluator, original, trip, tested, minimum_stay_min, reasons)
        if not trip.known_failure:
            # A closer option is unknown, so no "smallest change" claim holds.
            return stop(AdjustmentState.INSUFFICIENT_DATA, tested)
    return stop(AdjustmentState.NO_PASSING_TIME_FOUND, tested, ["BOUND_BY_MINIMUM_STAY"])


def _change_found(evaluator, original, candidate, tested, minimum_stay_min, reasons) -> Adjustment:
    limitations = []

    # One step late is the previous grid point, which is already evaluated.
    late = overrun(evaluator, candidate)
    if late.blocked:
        limitations.append("OVERRUN_HITS_OFFICIAL_BLOCK")
    if late.has_high:
        limitations.append("OVERRUN_REINTRODUCES_HIGH")

    # One step earlier, its own overrun is the passing candidate.
    earlier = None
    if candidate.stay_min - STEP_MIN < minimum_stay_min:
        limitations.append("NO_EARLIER_OPTION_WITHIN_MINIMUM")
    else:
        option = evaluator.trip(original.departure, candidate.stay_min - STEP_MIN)
        if option.model_pass:
            earlier = option
        else:
            limitations.append("EARLIER_OPTION_DOES_NOT_PASS")

    tiers = {t.exposure.tier for t in candidate.traversals}
    if tiers & {Tier.ELEVATED, Tier.MODERATE}:
        limitations.append("WARNINGS_REMAIN")
    delta = tier_delta_mm(original, candidate)
    if delta[Tier.ELEVATED] > 0 or delta[Tier.MODERATE] > 0:
        limitations.append("WARNING_TIER_INCREASED")
    if candidate.access_summary is not Accessibility.OPEN:
        limitations.append("ACCESS_UNVERIFIED")

    return Adjustment(
        AdjustmentState.CHANGE_FOUND,
        reasons,
        tuple(tested),
        candidate,
        late,
        earlier,
        tuple(limitations),
    )


def _reasons(trip: Trip) -> tuple[str, ...]:
    """Everything wrong with the original plan, including secondary causes."""
    found = (
        ("OFFICIAL_BLOCK", trip.blocked),
        ("OUTBOUND_HIGH", trip.outbound.has_high),
        ("OUTBOUND_INCOMPLETE", not trip.outbound.complete),
        ("RETURN_HIGH", trip.return_.has_high),
        ("RETURN_INCOMPLETE", not trip.return_.complete),
        ("RESTRICTION_UNRESOLVED", trip.unresolved),
    )
    return tuple(name for name, present in found if present)


def tier_delta_mm(before: Trip, after: Trip) -> dict[Tier, int]:
    """Change in whole-trip distance per tier. Outbound is identical in both."""
    return {t: after.return_.tier_mm[t] - before.return_.tier_mm[t] for t in Tier}


def changed_segments(before: Trip, after: Trip) -> tuple[str, ...]:
    """Segments whose return tier differs between two stays."""
    return tuple(
        a.segment.segment_id
        for a, b in zip(before.return_.traversals, after.return_.traversals, strict=True)
        if a.exposure.tier is not b.exposure.tier
    )
