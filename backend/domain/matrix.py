"""The departure and stay grid for one day (A01, PRD 8.7): 24 trips by the same evaluator as a single trip.

Six departures and four stays share legs: at most 6 ways out and 9 ways back are worked out, not 48. Cells are
summaries. No trace, delay sweep or stay search runs for them; choosing a cell asks for that trip itself.
"""

from datetime import date, datetime, time

from .assess import _leg_distances, _ranges
from .models import Context, Tier
from .timing import iso_utc, local_to_utc
from .trip import Evaluator, Leg, Trip

DEPARTURES = tuple(time(hour) for hour in range(8, 14))
STAYS_MIN = (60, 120, 180, 240)
# Strongest first. A known HIGH counts even beside missing data; nothing weaker does (PRD 8.2).
_ORDER = (Tier.HIGH, Tier.UNKNOWN, Tier.ELEVATED, Tier.MODERATE, Tier.LOW)
_RESULT = (
    "level", "outbound_level", "return_level", "status", "complete", "departure_utc", "return_departure_utc",
    "home_arrival_utc", "distance_by_tier_m", "main_range",
)


def level(part: Trip | Leg) -> Tier:
    tiers = {t.exposure.tier for t in part.traversals}
    return next(t for t in _ORDER if t in tiers)


def day_matrix(context: Context, evaluator: Evaluator, day: date) -> list[dict]:
    return [_cell(context, evaluator, local_to_utc(day, at), at, stay) for at in DEPARTURES for stay in STAYS_MIN]


def _cell(context: Context, evaluator: Evaluator, departure: datetime, at: time, stay: int) -> dict:
    asked = {"departure_time_local": at.strftime("%H:%M"), "stay_minutes": stay}
    if context.evaluated_at is not None and departure < context.evaluated_at:
        return {**asked, "unavailable": "PAST", **dict.fromkeys(_RESULT)}
    if not context.coverage_start <= departure <= context.coverage_end:
        return {**asked, "unavailable": "OUTSIDE_FORECAST", **dict.fromkeys(_RESULT)}
    trip = evaluator.trip(departure, stay)
    whole = level(trip)
    ranges = _ranges(trip.outbound) + _ranges(trip.return_)
    return {
        **asked,
        "unavailable": None,
        "level": whole.value,
        "outbound_level": level(trip.outbound).value,
        "return_level": level(trip.return_).value,
        "status": trip.status.value,
        "complete": trip.complete,
        "departure_utc": iso_utc(departure),
        "return_departure_utc": iso_utc(trip.return_.departure),
        "home_arrival_utc": iso_utc(trip.return_.arrival),
        "distance_by_tier_m": _leg_distances(trip),
        "main_range": next((r for r in ranges if r["tier"] == whole.value), None),
    }
