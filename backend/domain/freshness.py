"""When a live forecast stops counting as fresh (PRD 4.1, owner decision 18 December 2026).

Both limits are inclusive: exactly 7 hours or exactly 18 hours is still FRESH.
Nothing calls this yet. Snapshots do not record these times until ingestion
is built, so no forecast may be presented as FRESH before then.
"""

from datetime import datetime, timedelta

from .models import WeatherFreshness

MAX_FETCH_AGE = timedelta(hours=7)
MAX_RUN_AGE = timedelta(hours=18)


def live_freshness(
    now: datetime, fetched: datetime | None, run_started: datetime | None
) -> WeatherFreshness:
    """Judge a live forecast at the time of the request, `now`."""
    if fetched is None or run_started is None or fetched > now or run_started > now:
        return WeatherFreshness.INSUFFICIENT  # Unknown or impossible times prove nothing.
    if now - fetched > MAX_FETCH_AGE or now - run_started > MAX_RUN_AGE:
        return WeatherFreshness.STALE
    return WeatherFreshness.FRESH
