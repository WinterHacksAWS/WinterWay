"""Corridor day outlook: exposure along the whole road at each source hour (R05, PRD 6.3).

Each cell is the same rule evaluation a journey gets, for a passage at that
instant. It shows exposure only and says nothing about road access. There is no
public response for it: that contract type needs the owner's approval.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime

from .freshness import effective_freshness
from .models import Context, Exposure, Segment, Tier
from .timing import IST
from .trip import exposure_at


@dataclass(frozen=True)
class Span:
    """Neighbouring segments sharing one tier above LOW."""

    tier: Tier
    start_mm: int
    end_mm: int


@dataclass(frozen=True)
class HourCell:
    time: datetime
    exposures: tuple[tuple[Segment, Exposure], ...]

    @property
    def tier_mm(self) -> dict[Tier, int]:
        totals = dict.fromkeys(Tier, 0)
        for segment, exposure in self.exposures:
            totals[exposure.tier] += segment.length_mm
        return totals

    @property
    def flagged(self) -> tuple[Span, ...]:
        spans: list[Span] = []
        for segment, exposure in self.exposures:
            if exposure.tier is Tier.LOW:
                continue
            last = spans[-1] if spans else None
            if last and last.tier is exposure.tier and last.end_mm == segment.start_mm:
                spans[-1] = Span(last.tier, last.start_mm, segment.end_mm)
            else:
                spans.append(Span(exposure.tier, segment.start_mm, segment.end_mm))
        return tuple(spans)


def day_outlook(context: Context, day: date, hours: Sequence[datetime]) -> tuple[HourCell, ...]:
    """One cell for each given source hour that falls on the IST day `day`.

    Hours keep their own times, so a partial day simply has fewer cells.
    """
    freshness = effective_freshness(context)
    return tuple(
        HourCell(
            t,
            tuple((s, exposure_at(context, freshness, s, t, t, t)) for s in context.route.segments),
        )
        for t in hours
        if t.astimezone(IST).date() == day
    )
