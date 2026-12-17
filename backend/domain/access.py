"""C3: official road access for one traversal (PRD 8.1, 9.1).

Independent of weather. Records apply to the whole half-open traversal
interval [entry, exit), not only the midpoint.

Not handled yet (R10, milestone M3): superseding records, uncertain spatial
matching and real source adapters.
"""

from dataclasses import dataclass
from datetime import datetime, timedelta

from .models import (
    Accessibility,
    Context,
    Direction,
    EvidenceQuality,
    OfficialRecord,
    RecordKind,
    Segment,
    SourceBasis,
    VehicleEffect,
)

STALE_AFTER = timedelta(hours=12)


@dataclass(frozen=True)
class Access:
    accessibility: Accessibility
    quality: EvidenceQuality
    basis: SourceBasis
    records: tuple[OfficialRecord, ...] = ()
    blocking: tuple[OfficialRecord, ...] = ()
    unresolved: tuple[OfficialRecord, ...] = ()
    restrictions: tuple[OfficialRecord, ...] = ()


def is_stale(
    record: OfficialRecord, context: Context, entry: datetime | None = None
) -> bool:
    """Whether the last confirmation is 12 hours old or more when the question is asked.

    Given `entry`, also whether it will be by the time that segment is entered.
    """
    when = context.clock if entry is None else max(context.clock, entry)
    return when - record.confirmed >= STALE_AFTER


def _is_issued(record: OfficialRecord, context: Context) -> bool:
    """A notice dated after the question is asked cannot be relied on yet."""
    return max(record.published, record.confirmed) <= context.clock


def resolve_access(
    context: Context,
    segment: Segment,
    direction: Direction,
    entry: datetime,
    exit_: datetime,
    vehicle_class: str,
) -> Access:
    applicable = tuple(
        r
        for r in context.records
        if segment.segment_id in r.segment_ids
        and r.direction in (None, direction)
        and r.start < exit_
        and (r.end is None or r.end > entry)
    )
    # Closures and vehicle restrictions that ended before this passage. They no
    # longer restrict it, but their ending does not show that the road reopened
    # (owner decision).
    ended = tuple(
        r
        for r in context.records
        if r.kind is not RecordKind.OPEN
        and segment.segment_id in r.segment_ids
        and r.direction in (None, direction)
        and r.end is not None
        and r.end <= entry
    )
    if not applicable:
        basis = SourceBasis.OFFICIAL if ended else SourceBasis.MODEL
        return Access(Accessibility.UNKNOWN, EvidenceQuality.INSUFFICIENT, basis, _in_order(ended))

    closures = [r for r in applicable if r.kind is RecordKind.CLOSED]
    restricted = [r for r in applicable if r.kind is RecordKind.RESTRICTED]
    openings = [r for r in applicable if r.kind is RecordKind.OPEN]

    def effect(record: OfficialRecord) -> VehicleEffect:
        return record.vehicle_effects.get(vehicle_class, VehicleEffect.UNRESOLVED)

    blocking = closures + [r for r in restricted if effect(r) is VehicleEffect.BLOCKS]
    unresolved = [r for r in restricted if effect(r) is VehicleEffect.UNRESOLVED]
    # An opening counts only once issued, if it is still timely on entry to this
    # segment (owner decision), if it covers the whole traversal, and if it was
    # confirmed after any closure or restriction that has since ended.
    verified_open = any(
        _is_issued(r, context)
        and not is_stale(r, context, entry)
        and r.start <= entry
        and r.end is not None
        and r.end >= exit_
        and all(r.confirmed > earlier.confirmed for earlier in ended)
        for r in openings
    )

    if closures:
        accessibility = Accessibility.CLOSED
    elif restricted:
        accessibility = Accessibility.RESTRICTED
    elif verified_open:
        accessibility = Accessibility.OPEN
    else:
        accessibility = Accessibility.UNKNOWN

    if closures and openings:
        quality = EvidenceQuality.CONTESTED
    elif any(
        is_stale(r, context, entry if r.kind is RecordKind.OPEN else None) for r in applicable
    ):
        quality = EvidenceQuality.STALE
    elif accessibility is Accessibility.UNKNOWN:
        quality = EvidenceQuality.INSUFFICIENT
    else:
        quality = EvidenceQuality.FRESH

    return Access(
        accessibility,
        quality,
        SourceBasis.OFFICIAL,
        _in_order(applicable + ended),
        _in_order(blocking),
        _in_order(unresolved),
        _in_order(closures + restricted),
    )


def _in_order(records) -> tuple[OfficialRecord, ...]:
    """By record ID, so the order in which notices were loaded never matters."""
    return tuple(sorted(records, key=lambda r: r.record_id))
