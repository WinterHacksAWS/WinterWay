"""C2: one evaluator for legs and whole trips (PRD 8.1, 8.2, 8.6)."""

from dataclasses import dataclass
from datetime import datetime, timedelta
from functools import cached_property

from .access import Access, resolve_access
from .freshness import effective_freshness
from .models import (
    TIER_RANK,
    Accessibility,
    Context,
    Direction,
    Exposure,
    LegName,
    Segment,
    Tier,
    TripStatus,
    WeatherFreshness,
)
from .timing import elapsed

# Most serious first (PRD 8.2).
ISSUE_ORDER = (
    "OFFICIAL_BLOCK",
    "HIGH_EXPOSURE",
    "DATA_MISSING",
    "RESTRICTION_UNRESOLVED",
    "ELEVATED_EXPOSURE",
    "MODERATE_EXPOSURE",
)


@dataclass(frozen=True)
class Traversal:
    leg: LegName
    direction: Direction
    segment: Segment
    entry: datetime
    passage: datetime
    exit: datetime
    exposure: Exposure
    access: Access

    @property
    def issues(self) -> tuple[str, ...]:
        """Every material issue here, most serious first."""
        found = {
            "OFFICIAL_BLOCK": bool(self.access.blocking),
            "HIGH_EXPOSURE": self.exposure.tier is Tier.HIGH,
            "DATA_MISSING": self.exposure.tier is Tier.UNKNOWN,
            "RESTRICTION_UNRESOLVED": bool(self.access.unresolved),
            "ELEVATED_EXPOSURE": self.exposure.tier is Tier.ELEVATED,
            "MODERATE_EXPOSURE": self.exposure.tier is Tier.MODERATE,
        }
        return tuple(i for i in ISSUE_ORDER if found[i])


def most_critical(traversals: tuple[Traversal, ...]) -> Traversal | None:
    flagged = [t for t in traversals if t.issues]
    return min(
        flagged,
        key=lambda t: (ISSUE_ORDER.index(t.issues[0]), t.passage, t.segment.segment_id),
        default=None,
    )


class _Assessed:
    """Verdict logic shared by a single leg and a complete trip."""

    traversals: tuple[Traversal, ...]

    @cached_property
    def blocked(self) -> bool:
        return any(t.access.blocking for t in self.traversals)

    @cached_property
    def has_high(self) -> bool:
        return any(t.exposure.tier is Tier.HIGH for t in self.traversals)

    @cached_property
    def complete(self) -> bool:
        """All required inputs were present. Says nothing about official access."""
        return all(t.exposure.tier is not Tier.UNKNOWN for t in self.traversals)

    @cached_property
    def unresolved(self) -> bool:
        return any(t.access.unresolved for t in self.traversals)

    @property
    def known_failure(self) -> bool:
        """A block or a HIGH decides the outcome even if other data is missing."""
        return self.blocked or self.has_high

    @property
    def model_pass(self) -> bool:
        return not self.known_failure and self.complete and not self.unresolved

    @cached_property
    def access_summary(self) -> Accessibility:
        values = {t.access.accessibility for t in self.traversals}
        for value in (Accessibility.CLOSED, Accessibility.RESTRICTED, Accessibility.UNKNOWN):
            if value in values:
                return value
        return Accessibility.OPEN

    @cached_property
    def status(self) -> TripStatus:
        if self.blocked:
            return TripStatus.NOT_ADVISABLE_OFFICIAL
        if self.has_high:
            return TripStatus.HIGH_EXPOSURE
        if not self.model_pass:
            return TripStatus.INSUFFICIENT_DATA
        if self.access_summary is Accessibility.OPEN:
            return TripStatus.MODEL_CHECKS_PASS_ACCESS_VERIFIED
        return TripStatus.MODEL_CHECKS_PASS_ACCESS_UNVERIFIED

    @cached_property
    def critical(self) -> Traversal | None:
        return most_critical(self.traversals)


@dataclass(frozen=True)
class Leg(_Assessed):
    name: LegName
    direction: Direction
    departure: datetime
    arrival: datetime
    traversals: tuple[Traversal, ...]

    @property
    def length_mm(self) -> int:
        return sum(t.segment.length_mm for t in self.traversals)

    @cached_property
    def tier_mm(self) -> dict[Tier, int]:
        totals = dict.fromkeys(Tier, 0)
        for t in self.traversals:
            totals[t.exposure.tier] += t.segment.length_mm
        return totals


@dataclass(frozen=True)
class Trip(_Assessed):
    departure: datetime
    stay_min: int
    outbound: Leg
    return_: Leg

    @cached_property
    def traversals(self) -> tuple[Traversal, ...]:
        return self.outbound.traversals + self.return_.traversals


@dataclass(frozen=True)
class Pair:
    """One physical stretch seen on both legs."""

    outbound: Traversal
    return_: Traversal

    @property
    def change(self) -> str:
        before, after = self.outbound.exposure.tier, self.return_.exposure.tier
        if Tier.UNKNOWN in (before, after):
            return "UNKNOWN_PAIR"
        difference = TIER_RANK[after] - TIER_RANK[before]
        if difference == 0:
            return "SAME"
        return "WORSE_ON_RETURN" if difference > 0 else "BETTER_ON_RETURN"

    @property
    def new_high_on_return(self) -> bool:
        return (
            self.outbound.exposure.tier not in (Tier.HIGH, Tier.UNKNOWN)
            and self.return_.exposure.tier is Tier.HIGH
        )


def pair_segments(trip: Trip) -> tuple[Pair, ...]:
    """Both passages of each segment, ordered by chainage."""
    back = {t.segment.segment_id: t for t in trip.return_.traversals}
    pairs = (Pair(t, back[t.segment.segment_id]) for t in trip.outbound.traversals)
    return tuple(sorted(pairs, key=lambda p: p.outbound.segment.start_mm))


class Evaluator:
    """Evaluates trips for one request, computing each distinct leg once.

    Context, endpoints and vehicle are fixed for the evaluator's lifetime, so
    a leg is fully identified by its name and start instant. Never share an
    evaluator between requests.
    """

    def __init__(self, context: Context, origin: str, destination: str, vehicle_class: str):
        self.freshness = effective_freshness(context)  # Also refuses LIVE without a request time.
        self.context = context
        self.vehicle_class = vehicle_class
        self._spans = {
            LegName.OUTBOUND: context.route.span(origin, destination),
            LegName.RETURN: context.route.span(destination, origin),
        }
        self._legs: dict[tuple[LegName, datetime], Leg] = {}
        self._trips: dict[tuple[datetime, int], Trip] = {}

    @property
    def legs_computed(self) -> int:
        return len(self._legs)

    @property
    def trips_computed(self) -> int:
        return len(self._trips)

    def trip(self, departure: datetime, stay_min: int) -> Trip:
        key = (departure, stay_min)
        if key not in self._trips:
            outbound = self._leg(LegName.OUTBOUND, departure)
            back = self._leg(LegName.RETURN, outbound.arrival + timedelta(minutes=stay_min))
            self._trips[key] = Trip(departure, stay_min, outbound, back)
        return self._trips[key]

    def _leg(self, name: LegName, start: datetime) -> Leg:
        key = (name, start)
        if key not in self._legs:
            self._legs[key] = self._evaluate_leg(name, start)
        return self._legs[key]

    def _evaluate_leg(self, name: LegName, start: datetime) -> Leg:
        direction, segments = self._spans[name]
        traversals = []
        travelled_mm = 0
        for segment in segments:
            entry = start + elapsed(2 * travelled_mm)
            passage = start + elapsed(2 * travelled_mm + segment.length_mm)
            travelled_mm += segment.length_mm
            exit_ = start + elapsed(2 * travelled_mm)
            traversals.append(
                Traversal(
                    name,
                    direction,
                    segment,
                    entry,
                    passage,
                    exit_,
                    exposure_at(self.context, self.freshness, segment, entry, passage, exit_),
                    resolve_access(
                        self.context, segment, direction, entry, exit_, self.vehicle_class
                    ),
                )
            )
        return Leg(name, direction, start, start + elapsed(2 * travelled_mm), tuple(traversals))


def exposure_at(
    context: Context,
    freshness: WeatherFreshness,
    segment: Segment,
    entry: datetime,
    passage: datetime,
    exit_: datetime,
) -> Exposure:
    """C1 for one passage, withheld when the weather does not cover it or is not fresh."""
    reason = None
    if entry < context.coverage_start or exit_ > context.coverage_end:
        reason = "OUTSIDE_DATA_COVERAGE"
    elif freshness in (WeatherFreshness.STALE, WeatherFreshness.INSUFFICIENT):
        reason = "WEATHER_NOT_FRESH"
    if reason is None:
        return context.exposure(segment, passage)
    place = context.place_evidence(segment, passage) if context.place_evidence else {}
    return Exposure(Tier.UNKNOWN, missing=(reason,), **place)
