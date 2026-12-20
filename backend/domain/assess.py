"""Top-level assessment: evaluate, compare, then serialise to ww.v1 (PRD 8.6, 11.2).

Only this module asks for delay sweeps and stay comparisons, so a candidate
plan can never trigger another round of them.
"""

import hashlib
import json
from dataclasses import fields, replace
from datetime import datetime, timedelta
from itertools import groupby

from .access import STALE_AFTER, is_issued, is_stale
from .freshness import effective_freshness
from .comparisons import (
    DELAY_CASES_MIN,
    STEP_MIN,
    Adjustment,
    Jrm,
    changed_segments,
    compare_stays,
    journey_resilience,
    overrun,
    tier_delta_mm,
)
from .models import (
    ENGINE_VERSION,
    EXPOSURE_NOT_ASSESSED_NOTICE,
    SCHEMA_VERSION,
    WITHHELD_WHEN_NOT_ASSESSED,
    AbsenceReason,
    Accessibility,
    Context,
    Direction,
    RecordKind,
    SpatialMatch,
    Verification,
    VehicleEffect,
    Provenance,
    SourceBasis,
    Tier,
    TripInputs,
)
from .timing import PACE_KMH, iso_ist, iso_utc
from .trip import ISSUE_ORDER, Evaluator, Leg, Traversal, Trip, pair_segments


def assess(context: Context, inputs: TripInputs, evaluator: Evaluator | None = None) -> dict:
    """Assess one round trip. Returns an AssessResponse.

    `evaluator` exists so tests can inspect how many legs were computed.
    """
    if evaluator is None:
        evaluator = Evaluator(context, inputs.origin, inputs.destination, inputs.vehicle_class)

    not_assessed = context.exposure_assessment == "EXPOSURE_NOT_ASSESSED"
    # The delay is applied here and nowhere else.
    if not_assessed:
        # Owner exception to PRD 7.1: with no exposure rule, delay sweeps, the
        # resilience margin, the overrun check and the stay search mean nothing,
        # so they are not run. Only the chosen itinerary is timed and checked
        # against official evidence.
        selected = evaluator.trip(inputs.departure + timedelta(minutes=inputs.selected_delay_min), inputs.stay_min)
        _check_not_assessed(selected)
        cases, jrm, adjustment, late = {}, None, None, None
    else:
        cases = {}
        for delay in DELAY_CASES_MIN:
            departure = inputs.departure + timedelta(minutes=delay)
            cases[delay] = (
                evaluator.trip(departure, inputs.stay_min),
                journey_resilience(evaluator, departure, inputs.stay_min),
            )
        selected, jrm = cases[inputs.selected_delay_min]
        adjustment = compare_stays(evaluator, selected, inputs.minimum_stay_min)
        late = overrun(evaluator, selected)

    selected = _with_place(context, selected)
    ids = _Ids(context, inputs)
    plan_id = ids.plan(selected)
    pairs = pair_segments(selected)
    new_high = [p for p in pairs if p.new_high_on_return]
    first_new_high = min(new_high, key=lambda p: p.return_.passage, default=None)
    records = _unique_records(selected)

    return {
        "schema_version": SCHEMA_VERSION,
        "engine_version": ENGINE_VERSION,
        "context_id": context.context_id,
        "mode": context.mode,
        "plan_id": plan_id,
        "comparison_id": ids.comparison(plan_id),
        "normalized_inputs": {
            "origin_waypoint_id": inputs.origin,
            "destination_waypoint_id": inputs.destination,
            "original_departure_utc": iso_utc(inputs.departure),
            "selected_delay_min": inputs.selected_delay_min,
            "effective_departure_utc": iso_utc(selected.departure),
            "effective_departure_ist": iso_ist(selected.departure),
            "stay_minutes": inputs.stay_min,
            "minimum_stay_minutes": inputs.minimum_stay_min,
            "vehicle_class": inputs.vehicle_class,
        },
        "pace_kmh": PACE_KMH,
        "status": selected.status.value,
        "model_pass": selected.model_pass,
        "complete": selected.complete,
        "simulated_evidence": any(r.provenance is Provenance.SIMULATED for r in records),
        "access_summary": selected.access_summary.value,
        "outbound": _leg(selected.outbound, context, ids),
        "return": _leg(selected.return_, context, ids),
        "stay_minutes": selected.stay_min,
        "destination_arrival_utc": iso_utc(selected.outbound.arrival),
        "return_departure_utc": iso_utc(selected.return_.departure),
        "home_arrival_utc": iso_utc(selected.return_.arrival),
        "distance_by_tier_m": None if not_assessed else _leg_distances(selected),
        "contiguous_ranges": [] if not_assessed else _ranges(selected.outbound) + _ranges(selected.return_),
        "segment_pairs": [_pair(p, not_assessed) for p in pairs],
        "new_high_on_return_m": None if not_assessed else _m(sum(p.outbound.segment.length_mm for p in new_high)),
        "unknown_pair_m": None if not_assessed else _m(
            sum(p.outbound.segment.length_mm for p in pairs if p.change == "UNKNOWN_PAIR")
        ),
        "comparison_segment_id": (
            first_new_high.outbound.segment.segment_id if first_new_high and not not_assessed else None
        ),
        "critical_segment": _official_critical(selected) if not_assessed else _critical(selected.critical),
        "warnings": _warnings(selected.outbound, not_assessed) + _warnings(selected.return_, not_assessed),
        "missing": [
            {
                "segment_id": t.segment.segment_id,
                "leg": t.leg.value,
                "reasons": reasons,
            }
            for t in selected.traversals
            # Not assessed: the absent rules are stated once, in the notice; real data gaps stay listed.
            if (reasons := [r for r in t.exposure.missing if not (not_assessed and r == "NO_RULES_CONFIGURED")])
        ],
        "blocking_record_ids": sorted(
            {r.record_id for t in selected.traversals for r in t.access.blocking}
        ),
        "official_records": [_record(r, context, inputs.vehicle_class, records) for r in records],
        "delay_cases": [
            {
                "delay_min": delay,
                "plan_id": ids.plan(trip),
                "effective_departure_utc": iso_utc(trip.departure),
                "home_arrival_utc": iso_utc(trip.return_.arrival),
                **_verdict(trip),
                "access_summary": trip.access_summary.value,
                "distance_by_tier_m": _leg_distances(trip),
                "jrm": _jrm(case_jrm),
            }
            for delay, (trip, case_jrm) in cases.items()
        ],
        "jrm": None if not_assessed else _jrm(jrm),
        "overrun_result": None if not_assessed else _overrun(late),
        "adjustment": None if not_assessed else _adjustment(adjustment, selected, inputs, evaluator, ids),
        "traces": [_trace(t, context, ids) for t in selected.traversals],
        # PRD 7.1: a rule that could not be checked is named beside the summary.
        "source_limitations": ([EXPOSURE_NOT_ASSESSED_NOTICE] if not_assessed else [])
        + list(context.source_limitations)
        + sorted({f"RULE_NOT_EVALUATED:{r}" for t in selected.traversals for r in t.exposure.omitted_rules}),
        "exposure_assessment": context.exposure_assessment,
        "exposure_notice": EXPOSURE_NOT_ASSESSED_NOTICE if not_assessed else None,
        "withheld_fields": list(WITHHELD_WHEN_NOT_ASSESSED) if not_assessed else [],
    }


def _with_place(context: Context, trip: Trip) -> Trip:
    """The chosen trip, with where and in what light each stretch is passed, for its traces.

    The trips it is compared with have no trace, so theirs is never worked out (PRD 8.6).
    """
    if context.place_evidence is None:
        return trip

    def placed(leg: Leg) -> Leg:
        return replace(leg, traversals=tuple(
            replace(t, exposure=replace(t.exposure, **context.place_evidence(t.segment, t.passage)))
            for t in leg.traversals
        ))

    return replace(trip, outbound=placed(trip.outbound), return_=placed(trip.return_))


_OFFICIAL_ISSUES = ("OFFICIAL_BLOCK", "RESTRICTION_UNRESOLVED")


def _check_not_assessed(trip: Trip) -> None:
    """Without rules nothing can pass. If it ever could, stop rather than answer."""
    if trip.model_pass or trip.status.value not in ("NOT_ADVISABLE_OFFICIAL", "INSUFFICIENT_DATA"):
        raise RuntimeError("an unassessed trip must never pass or carry an exposure status")
    if any(t.exposure.tier is not Tier.UNKNOWN for t in trip.traversals):
        raise RuntimeError("an unassessed trip must be UNKNOWN on every segment")


def _official_critical(trip: Trip) -> dict | None:
    """Most serious official issue only, in the PRD 8.2 order; exposure issues do not count."""
    found = [
        (ISSUE_ORDER.index(i), t.passage, t.segment.segment_id, t, i)
        for t in trip.traversals for i in t.issues if i in _OFFICIAL_ISSUES
    ]
    if not found:
        return None
    *_, t, issue = min(found, key=lambda f: f[:3])
    return {"segment_id": t.segment.segment_id, "leg": t.leg.value, "issue": issue, "passage_utc": iso_utc(t.passage)}


class _Ids:
    """Stable content-derived identities. No wall clock, no request data."""

    def __init__(self, context: Context, inputs: TripInputs):
        self._inputs = inputs
        # What a notice says, and how it counted, decide a result; its ID alone does not.
        self._evidence = lambda record, entry: [
            record_digest(record),
            is_issued(record, context),
            is_stale(record, context),
            is_stale(record, context, entry),
        ]
        self._context = {
            "context_id": context.context_id,
            "mode": context.mode,
            "preset": context.replay_preset_id,
            "reference_time": iso_utc(context.reference_time),
            "engine": ENGINE_VERSION,
            "versions": dict(context.versions),
        }

    @staticmethod
    def _digest(prefix: str, content: object) -> str:
        canonical = json.dumps(content, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
        return f"{prefix}_{hashlib.sha256(canonical.encode()).hexdigest()[:32]}"

    def plan(self, trip: Trip) -> str:
        """Same physical itinerary, same ID, however it was requested."""
        return self._digest(
            "plan",
            {
                "context": self._context,
                "origin": self._inputs.origin,
                "destination": self._inputs.destination,
                "vehicle": self._inputs.vehicle_class,
                "departure": iso_utc(trip.departure),
                "stay_min": trip.stay_min,
            },
        )

    def comparison(self, plan_id: str) -> str:
        return self._digest(
            "cmp",
            {
                "plan": plan_id,
                "minimum_stay_min": self._inputs.minimum_stay_min,
                "original_departure": iso_utc(self._inputs.departure),
            },
        )

    def trace(self, t: Traversal) -> str:
        made = t.exposure.source_point, t.exposure.threshold_tests, t.exposure.solar_terrain
        return self._digest(
            "trace",
            {
                **({"exposure_evidence": made} if any(made) else {}),
                "context": self._context,
                "vehicle": self._inputs.vehicle_class,
                "leg": t.leg.value,
                "direction": t.direction.value,
                "segment": t.segment.segment_id,
                "entry": iso_utc(t.entry),
                "passage": iso_utc(t.passage),
                "exit": iso_utc(t.exit),
                "tier": t.exposure.tier.value,
                "rules": t.exposure.rule_ids,
                "omitted": t.exposure.omitted_rules,
                "missing": t.exposure.missing,
                "inputs": [_trace_input(i) for i in t.exposure.inputs],
                # Content and standing of each notice. The clock itself is not included.
                "evidence": [self._evidence(r, t.entry) for r in t.access.records],
            },
        )


def record_digest(record) -> str:
    """A content hash of one notice, the same whatever order its sets were built in."""

    def plain(value):
        if isinstance(value, datetime):
            return iso_utc(value)
        if isinstance(value, (frozenset, set)):
            return sorted(plain(v) for v in value)
        if isinstance(value, (tuple, list)):
            return [plain(v) for v in value]
        if isinstance(value, dict):
            return {str(k): plain(v) for k, v in value.items()}
        return value

    content = {f.name: plain(getattr(record, f.name)) for f in fields(record)}
    canonical = json.dumps(content, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(canonical.encode()).hexdigest()


def _m(mm: int) -> float:
    return mm / 1000


def _utc_or_none(instant) -> str | None:
    return iso_utc(instant) if instant else None


def _verdict(trip: Trip) -> dict:
    return {
        "status": trip.status.value,
        "model_pass": trip.model_pass,
        "complete": trip.complete,
    }


def _tiers(totals: dict[Tier, int]) -> dict:
    return {tier.value: _m(mm) for tier, mm in totals.items()}


def _leg_distances(trip: Trip) -> dict:
    return {"outbound": _tiers(trip.outbound.tier_mm), "return": _tiers(trip.return_.tier_mm)}


def _critical(t: Traversal | None) -> dict | None:
    if t is None:
        return None
    return {
        "segment_id": t.segment.segment_id,
        "leg": t.leg.value,
        "issue": t.issues[0],
        "passage_utc": iso_utc(t.passage),
    }


def _leg(leg: Leg, context: Context, ids: _Ids) -> dict:
    return {
        "leg": leg.name.value,
        "direction": leg.direction.value,
        "departure_utc": iso_utc(leg.departure),
        "arrival_utc": iso_utc(leg.arrival),
        "length_m": _m(leg.length_mm),
        "traversals": [_traversal(t, context, ids) for t in leg.traversals],
    }


def _traversal(t: Traversal, context: Context, ids: _Ids) -> dict:
    basis = SourceBasis.MIXED if t.access.records else SourceBasis.MODEL
    return {
        "segment_id": t.segment.segment_id,
        "leg": t.leg.value,
        "direction": t.direction.value,
        "start_chainage_m": _m(t.segment.start_mm),
        "end_chainage_m": _m(t.segment.end_mm),
        "length_m": _m(t.segment.length_mm),
        "entry_utc": iso_utc(t.entry),
        "passage_utc": iso_utc(t.passage),
        "exit_utc": iso_utc(t.exit),
        "estimated_arrival_ist": iso_ist(t.passage),
        "exposure_tier": t.exposure.tier.value,
        "contributing_factors": list(t.exposure.factors),
        "data_timestamp": _utc_or_none(t.exposure.data_timestamp),
        "freshness": effective_freshness(context).value,
        "accessibility": t.access.accessibility.value,
        "evidence_quality": t.access.quality.value,
        "source_basis": basis.value,
        "provenance": context.provenance.value,
        "restrictions": [r.record_id for r in t.access.restrictions],
        "trace_id": ids.trace(t),
    }


def _ranges(leg: Leg) -> list[dict]:
    """Merge consecutive segments of the same non-LOW tier within one leg."""
    ranges = []
    for tier, group in groupby(leg.traversals, key=lambda t: t.exposure.tier):
        if tier is Tier.LOW:
            continue
        run = list(group)
        ranges.append(
            {
                "leg": leg.name.value,
                "tier": tier.value,
                "start_chainage_m": _m(min(t.segment.start_mm for t in run)),
                "end_chainage_m": _m(max(t.segment.end_mm for t in run)),
                "length_m": _m(sum(t.segment.length_mm for t in run)),
                "segment_ids": [t.segment.segment_id for t in run],
                "first_passage_utc": iso_utc(run[0].passage),
                "last_passage_utc": iso_utc(run[-1].passage),
            }
        )
    return ranges


def _pair(p, not_assessed: bool = False) -> dict:
    before, after = p.outbound.exposure, p.return_.exposure
    return {
        "segment_id": p.outbound.segment.segment_id,
        "length_m": _m(p.outbound.segment.length_mm),
        "outbound_tier": before.tier.value,
        "return_tier": after.tier.value,
        "outbound_passage_utc": iso_utc(p.outbound.passage),
        "return_passage_utc": iso_utc(p.return_.passage),
        "change": p.change,
        "new_high_on_return": None if not_assessed else p.new_high_on_return,
        "rules_added": [r for r in after.rule_ids if r not in before.rule_ids],
        "rules_removed": [r for r in before.rule_ids if r not in after.rule_ids],
        "access_changed": (
            p.outbound.access.accessibility is not p.return_.access.accessibility
            or p.outbound.access.records != p.return_.access.records
        ),
    }


def _warnings(leg: Leg, not_assessed: bool = False) -> list[dict]:
    """Every material warning on a leg with its distance, not just the headline.

    Not assessed: exposure warnings are replaced by one EXPOSURE_NOT_ASSESSED
    over the whole leg; official warnings stay, separately.
    """
    issues = _OFFICIAL_ISSUES if not_assessed else ISSUE_ORDER
    tests = {
        **({"EXPOSURE_NOT_ASSESSED": lambda t: True} if not_assessed else {}),
        **{issue: (lambda t, issue=issue: issue in t.issues) for issue in issues},
        "RESTRICTION_APPLIES": lambda t: bool(t.access.restrictions),
        "ACCESS_UNVERIFIED": lambda t: t.access.accessibility is Accessibility.UNKNOWN,
    }
    warnings = []
    for code, applies in tests.items():
        mm = sum(t.segment.length_mm for t in leg.traversals if applies(t))
        if mm:
            warnings.append({"code": code, "leg": leg.name.value, "distance_m": _m(mm)})
    return warnings


def _unique_records(trip: Trip) -> list:
    found = {r.record_id: r for t in trip.traversals for r in t.access.records}
    return [found[key] for key in sorted(found)]


def _record(r, context: Context, vehicle_class: str, shown: list) -> dict:
    stale = is_stale(r, context)
    if r.kind is RecordKind.RESTRICTED:
        effect = r.vehicle_effects.get(vehicle_class, VehicleEffect.UNRESOLVED).value
    else:
        effect = "NOT_APPLICABLE"
    order = {s.segment_id: i for i, s in enumerate(context.route.segments)}
    return {
        "record_id": r.record_id,
        "kind": r.kind.value,
        "authority": r.authority,
        "reference": r.reference,
        "text": r.text,
        "published_utc": iso_utc(r.published),
        "confirmed_utc": iso_utc(r.confirmed),
        "start_utc": iso_utc(r.start),
        "end_utc": _utc_or_none(r.end),
        "provenance": r.provenance.value,
        "stale": stale,
        "ingested_utc": iso_utc(r.ingested),
        "segment_ids": sorted(r.segment_ids, key=lambda s: (order.get(s, len(order)), s)),
        "directions": [r.direction.value] if r.direction else [d.value for d in Direction],
        "directions_stated": r.directions_stated,
        "vehicle_applicability": [
            {"vehicle_class": group, "effect": e.value} for group, e in sorted(r.vehicle_groups)
        ],
        "vehicle_effect": effect,
        "superseded_by": sorted(r.superseded_by),
        "spatial_match": r.spatial_match.value,
        "verification": r.verification.value,
        "quality": _quality(r, stale, shown),
        "time_interpretation": r.time_interpretation,
        "stale_from_utc": iso_utc(r.confirmed + STALE_AFTER),
    }


def _quality(r, stale: bool, shown: list) -> str:
    """A display label for one notice (D11). Nothing reads it to decide access, exposure or blocking."""
    if r.verification is Verification.UNVERIFIED or r.spatial_match is SpatialMatch.UNCERTAIN:
        return "INSUFFICIENT"
    other = {RecordKind.OPEN: RecordKind.CLOSED, RecordKind.CLOSED: RecordKind.OPEN}.get(r.kind)
    linked = lambda o: o.record_id in r.superseded_by or r.record_id in o.superseded_by
    if other and any(_overlap(r, o) for o in shown if o.kind is other and not linked(o)):
        return "CONTESTED"
    return "STALE" if stale else "FRESH"


def _overlap(a, b) -> bool:
    """Same segment, a shared direction and overlapping time."""
    ends = [x.end for x in (a, b) if x.end is not None]
    return (
        bool(a.segment_ids & b.segment_ids)
        and (a.direction is None or b.direction is None or a.direction is b.direction)
        and all(max(a.start, b.start) < end for end in ends)
    )


def _not_yet(*fields) -> list[dict]:
    """Explains values that later M3 stages will fill (D11)."""
    reason = AbsenceReason.NOT_IMPLEMENTED.value
    return [{"field": f, "reason": reason, "detail": "Not produced until a later M3 stage."} for f in fields]


_POINT = ("weather_point_id", "grid_lon_lat", "provider_height_m", "road_height_m")
_SOLAR = (
    "sun_altitude_deg", "sun_azimuth_deg", "maximum_sun_altitude_deg", "shade_fraction",
    "recent_shade_fraction", "daylight_length_m", "samples_total", "samples_valid",
    "weak_terrain_fraction", "terrain_version", "shade_config_version",
)


def _jrm(jrm: Jrm) -> dict:
    limiting = jrm.limiting_trip
    return {
        "margin_min": jrm.margin_min,
        "state": jrm.state.value,
        "tested_offsets_min": list(jrm.tested_offsets),
        "observed_lower_bound_min": jrm.observed_lower_bound,
        "limiting_offset_min": jrm.limiting_offset,
        "limiting_status": limiting.status.value if limiting else None,
        "limiting_segment": _critical(limiting.critical) if limiting else None,
    }


def _overrun(late: Trip) -> dict:
    return {
        "extra_stay_min": STEP_MIN,
        **_verdict(late),
        "return_departure_utc": iso_utc(late.return_.departure),
        "home_arrival_utc": iso_utc(late.return_.arrival),
        "return_distance_by_tier_m": _tiers(late.return_.tier_mm),
        "critical_segment": _critical(late.critical),
    }


def _adjustment(
    a: Adjustment, original: Trip, inputs: TripInputs, evaluator: Evaluator, ids: _Ids
) -> dict:
    def option(trip: Trip | None) -> dict | None:
        if trip is None:
            return None
        return {
            "plan_id": ids.plan(trip),
            "stay_minutes": trip.stay_min,
            "stay_reduction_min": original.stay_min - trip.stay_min,
            **_verdict(trip),
            "access_summary": trip.access_summary.value,
            "return_departure_utc": iso_utc(trip.return_.departure),
            "home_arrival_utc": iso_utc(trip.return_.arrival),
            "distance_by_tier_m": _leg_distances(trip),
            "overrun_model_pass": overrun(evaluator, trip).model_pass,
        }

    def tested(trips) -> list[dict]:
        return [{"stay_minutes": t.stay_min, "status": t.status.value} for t in trips]

    found = a.candidate
    return {
        "state": a.state.value,
        "original_plan_id": ids.plan(original),
        "minimum_stay_min": inputs.minimum_stay_min,
        "step_min": STEP_MIN,
        "tested_count": len(a.tested),
        "tested_stays": tested(a.tested),
        "exclusions": tested(t for t in a.tested if t.blocked),
        "reasons": list(a.reasons),
        "limitations": list(a.limitations),
        "candidate": option(found),
        "overrun_result": _overrun(a.candidate_overrun) if a.candidate_overrun else None,
        "earlier_option": option(a.earlier),
        "changed_segment_ids": list(changed_segments(original, found)) if found else [],
        "tier_delta_m": _tiers(tier_delta_mm(original, found)) if found else None,
        "stay_reduction_min": original.stay_min - found.stay_min if found else None,
        "return_departure_utc": iso_utc(found.return_.departure) if found else None,
        "home_arrival_utc": iso_utc(found.return_.arrival) if found else None,
    }


def _trace_input(i) -> dict:
    return {
        "name": i.name,
        "value": i.value,
        "unit": i.unit,
        "interval_start_utc": _utc_or_none(i.interval_start),
        "interval_end_utc": _utc_or_none(i.interval_end),
        "absence_reason": i.absence_reason,
    }


def _trace(t: Traversal, context: Context, ids: _Ids) -> dict:
    return {
        "trace_id": ids.trace(t),
        "context_id": context.context_id,
        "leg": t.leg.value,
        "segment_id": t.segment.segment_id,
        "direction": t.direction.value,
        "entry_utc": iso_utc(t.entry),
        "passage_utc": iso_utc(t.passage),
        "exit_utc": iso_utc(t.exit),
        "inputs": [_trace_input(i) for i in t.exposure.inputs],
        "triggered_rule_ids": list(t.exposure.rule_ids),
        "omitted_rules": list(t.exposure.omitted_rules),
        "missing": list(t.exposure.missing),
        "evidence_record_ids": [r.record_id for r in t.access.records],
        "effect": t.exposure.tier.value,
        "source_point": t.exposure.source_point or {**dict.fromkeys(_POINT), "absent_values": _not_yet(*_POINT)},
        "threshold_tests": [dict(test) for test in t.exposure.threshold_tests],
        "solar_terrain": t.exposure.solar_terrain
        or {"light": "UNKNOWN", **dict.fromkeys(_SOLAR), "absent_values": _not_yet(*_SOLAR)},
        "evidence_freshness": [
            {
                "record_id": r.record_id,
                "stale_at_request": is_stale(r, context),
                "stale_at_entry": is_stale(r, context, t.entry),
            }
            for r in t.access.records
        ],
    }
