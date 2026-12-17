"""C3: official road access for one traversal (PRD 8.1, 9.1).

Independent of weather. Records apply to the whole half-open traversal
interval [entry, exit), not only the midpoint.

Superseding records and uncertain locations are handled. No real source adapter
exists (owner decision D12: launch with none).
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
    SpatialMatch,
    VehicleEffect,
    Verification,
)

STALE_AFTER = timedelta(hours=12)


@dataclass(frozen=True)
class Access:
    accessibility: Accessibility
    quality: EvidenceQuality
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


def is_issued(record: OfficialRecord, context: Context) -> bool:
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
    here = tuple(
        r
        for r in context.records
        if segment.segment_id in r.segment_ids and r.direction in (None, direction)
    )
    by_id = {r.record_id: r for r in context.records}

    def replaced(record: OfficialRecord) -> bool:
        """A newer official record takes its place here.

        Only a checked one can: issued by now, verified, certainly located,
        covering this segment and direction, and already in effect on entry.
        Anything less leaves the old one, so a reopening announced for tomorrow
        does not lift today's closure.
        """
        return any(
            is_issued(new, context) and _checked(new) and new in here and new.start <= entry
            for new in (by_id[i] for i in record.superseded_by if i in by_id)
        )

    applicable = tuple(r for r in here if r.start < exit_ and (r.end is None or r.end > entry))
    # Closures and vehicle restrictions that ended before this passage. They no
    # longer restrict it, but their ending does not show that the road reopened
    # (owner decision).
    ended = tuple(
        r for r in here if r.kind is not RecordKind.OPEN and r.end is not None and r.end <= entry
    )
    listed = _with_replacements(applicable + ended, by_id)
    if not applicable:
        return Access(Accessibility.UNKNOWN, EvidenceQuality.INSUFFICIENT, listed)

    current = tuple(r for r in applicable if not replaced(r))
    still_ended = tuple(r for r in ended if not replaced(r))
    closures = [r for r in current if r.kind is RecordKind.CLOSED]
    restricted = [r for r in current if r.kind is RecordKind.RESTRICTED]
    openings = [r for r in current if r.kind is RecordKind.OPEN]

    def effect(record: OfficialRecord) -> VehicleEffect:
        return record.vehicle_effects.get(vehicle_class, VehicleEffect.UNRESOLVED)

    # An unverified or uncertainly located closure still restricts: caution. The
    # same doubt means an opening proves nothing.
    blocking = closures + [r for r in restricted if effect(r) is VehicleEffect.BLOCKS]
    unresolved = [r for r in restricted if effect(r) is VehicleEffect.UNRESOLVED]
    # An opening counts only if checked, once issued, if it is still timely on
    # entry to this segment (owner decision), if it covers the whole traversal,
    # and if it was confirmed after any closure or restriction that has ended.
    verified_open = any(
        _checked(r)
        and is_issued(r, context)
        and not is_stale(r, context, entry)
        and r.start <= entry
        and r.end is not None
        and r.end >= exit_
        and all(r.confirmed > earlier.confirmed for earlier in still_ended)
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
    elif accessibility is Accessibility.OPEN:
        quality = EvidenceQuality.FRESH  # The notice that verified it is timely.
    elif any(
        is_stale(r, context, entry if r.kind is RecordKind.OPEN else None) for r in current
    ):
        quality = EvidenceQuality.STALE
    elif accessibility is Accessibility.UNKNOWN:
        quality = EvidenceQuality.INSUFFICIENT
    else:
        quality = EvidenceQuality.FRESH

    return Access(
        accessibility,
        quality,
        listed,
        _in_order(blocking),
        _in_order(unresolved),
        _in_order(closures + restricted),
    )


def _checked(record: OfficialRecord) -> bool:
    return record.verification is Verification.VERIFIED and record.spatial_match is SpatialMatch.CERTAIN


def _with_replacements(records, by_id: dict) -> tuple[OfficialRecord, ...]:
    """The records plus everything that replaces them, so no link is left dangling."""
    found = {r.record_id: r for r in records}
    pending = list(records)
    while pending:
        for new_id in pending.pop().superseded_by:
            if new_id in by_id and new_id not in found:
                found[new_id] = by_id[new_id]
                pending.append(by_id[new_id])
    return _in_order(found.values())


def _in_order(records) -> tuple[OfficialRecord, ...]:
    """By record ID, so the order in which notices were loaded never matters."""
    return tuple(sorted(records, key=lambda r: r.record_id))
