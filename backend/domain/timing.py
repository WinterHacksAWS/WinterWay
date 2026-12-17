"""Travel time arithmetic (PRD 8.1).

Distances are integer millimetres and durations integer microseconds. Every
boundary is derived once from cumulative distance and rounded half up, so
rounding never accumulates along a leg.
"""

from datetime import UTC, date, datetime, time, timedelta, timezone

PACE_KMH = 28
IST = timezone(timedelta(hours=5, minutes=30), "IST")  # India has no DST.


def elapsed(half_mm: int) -> timedelta:
    """Time to cover a distance given in half-millimetres.

    Half-millimetres keep segment midpoints exact integers. At 28 km/h one
    half-millimetre takes 450/7 microseconds.
    """
    return timedelta(microseconds=(half_mm * 900 + 7) // 14)


def local_to_utc(day: date, clock: time) -> datetime:
    return datetime.combine(day, clock, tzinfo=IST).astimezone(UTC)


def iso_utc(instant: datetime) -> str:
    return instant.astimezone(UTC).isoformat().replace("+00:00", "Z")


def iso_ist(instant: datetime) -> str:
    return instant.astimezone(IST).isoformat()
