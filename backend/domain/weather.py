"""Reading hourly weather at an exact passage time (PRD 6.2, 6.3).

Temperatures are instants, so they are interpolated between neighbouring hours.
Precipitation and snowfall are totals for the hour that ends at their
timestamp, so they are looked up by interval and never interpolated. A missing
hour stays missing.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta

from .timing import IST

HOUR = timedelta(hours=1)
TREND_HOURS = 3


@dataclass(frozen=True)
class Reading:
    """A value with the source times it came from, or the reason there is none."""

    value: float | None
    start: datetime
    end: datetime
    absence: str | None = None


class PointWeather:
    """Hourly series for one weather control point and one model."""

    def __init__(
        self,
        point_id: str,
        times: Sequence[datetime],
        values: Mapping[str, Sequence[float | None]],
    ):
        self.point_id = point_id
        self.times = tuple(times)
        self._values = {
            name: dict(zip(self.times, column, strict=True)) for name, column in values.items()
        }

    def instant(self, name: str, t: datetime) -> Reading:
        """Temperature-like value at `t`, from the exact hour or the two around it."""
        before = _hour_floor(t)
        if t == before:
            return self._sample(name, before, before, before)
        after = before + HOUR
        first = self._sample(name, before, before, after)
        second = self._sample(name, after, before, after)
        for reading in (first, second):
            if reading.value is None:
                return reading
        share = (t - before) / HOUR
        return Reading(first.value + (second.value - first.value) * share, before, after)

    def hour_total(self, name: str, t: datetime) -> Reading:
        """Total for the source hour containing `t`.

        Exactly on the hour, `t` belongs to the hour that is ending. Part of
        the hour may fall after `t`; this is not an amount lying on the road.
        """
        floor = _hour_floor(t)
        end = floor if t == floor else floor + HOUR
        return self._sample(name, end, end - HOUR, end)

    def dew_point_depression(self, t: datetime) -> Reading:
        air, dew = self.instant("temperature_2m", t), self.instant("dew_point_2m", t)
        for reading in (air, dew):
            if reading.value is None:
                return reading
        return Reading(air.value - dew.value, air.start, air.end)

    def temperature_trend(self, t: datetime) -> Reading:
        """Change in air temperature over the three hours before `t`."""
        now = self.instant("temperature_2m", t)
        earlier = self.instant("temperature_2m", t - TREND_HOURS * HOUR)
        for reading in (now, earlier):
            if reading.value is None:
                return Reading(None, earlier.start, now.end, reading.absence)
        return Reading(now.value - earlier.value, earlier.start, now.end)

    def _sample(self, name: str, at: datetime, start: datetime, end: datetime) -> Reading:
        if name not in self._values:
            return Reading(None, start, end, "NOT_PROVIDED_BY_MODEL")
        value = self._values[name].get(at)
        if value is not None:
            return Reading(value, start, end)
        outside = not self.times or at < self.times[0] or at > self.times[-1]
        return Reading(None, start, end, "OUTSIDE_DATA_COVERAGE" if outside else "MISSING_HOUR")


def hours_in_local_day(times: Sequence[datetime], day: date) -> tuple[datetime, ...]:
    """Source hours falling on an IST calendar day.

    They keep their true labels: 05:00 UTC is 10:30 IST, not 10:00 or 11:00.
    """
    return tuple(t for t in times if t.astimezone(IST).date() == day)


def _hour_floor(t: datetime) -> datetime:
    if t.utcoffset() != timedelta(0):
        raise ValueError("weather is looked up by UTC instant")
    return t.replace(minute=0, second=0, microsecond=0)
