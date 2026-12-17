"""When a live forecast stops counting as fresh (PRD 4.1, owner decision 18 December 2026).

Both limits are inclusive: exactly 7 hours or exactly 18 hours is still FRESH.
A LIVE context cannot be called FRESH by declaration. It is worked out, at the
time of each request, from when the forecast was fetched and when the oldest
model run behind it started.
"""

from datetime import datetime, timedelta

from .models import Context, WeatherFreshness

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


def effective_freshness(context: Context) -> WeatherFreshness:
    """What the context's weather may be called at this request."""
    declared = context.weather_freshness
    if context.mode != "LIVE" or declared in (WeatherFreshness.STALE, WeatherFreshness.INSUFFICIENT):
        return declared  # A replay has its own clock; a caller may only downgrade LIVE.
    return live_freshness(context.clock, context.forecast_fetched, context.model_run_started)
