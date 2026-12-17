"""The artificial two-segment journey from PRD 14, and its private adapter.

NOT NH-5 and NOT weather. Nothing under backend/ may import this module, and
the public boundary rejects its mode, its context and its draft ruleset.
"""

import copy
from dataclasses import replace
from datetime import UTC, date, datetime, time

from backend.api.boundary import parse_request
from backend.api.contract import SCHEMA, validator
from backend.domain.assess import assess
from backend.domain.models import (
    Context,
    Exposure,
    OfficialRecord,
    Provenance,
    RecordKind,
    Route,
    SpatialMatch,
    Verification,
    Segment,
    Tier,
    TraceInput,
    WeatherFreshness,
)
from backend.domain.timing import local_to_utc

MODE = "TEST_FIXTURE"
CONTEXT_ID = "fixture-round-trip-01"
DAY = date(2026, 1, 1)

A = Segment("A", 0, 1_400_000)
B = Segment("B", 1_400_000, 2_800_000)
ROUTE = Route((A, B), {"START": 0, "END": 2_800_000})

REQUEST = {
    "schema_version": "ww.v1",
    "context_id": CONTEXT_ID,
    "mode": MODE,
    "origin_waypoint_id": "START",
    "destination_waypoint_id": "END",
    "travel_date_local": "2026-01-01",
    "departure_time_local": "09:30",
    "timezone": "Asia/Kolkata",
    "stay_minutes": 120,
    "minimum_stay_minutes": 90,
    "vehicle_class": "UNSPECIFIED",
    "selected_delay_min": 0,
}


def fixture_schema() -> dict:
    """The public contract with exactly one change: its mode is TEST_FIXTURE."""
    schema = copy.deepcopy(SCHEMA)
    schema["$defs"]["PublicMode"]["enum"] = [MODE]
    return schema


def at(clock: str) -> datetime:
    """An IST clock time on the fixture day, as UTC."""
    return local_to_utc(DAY, time.fromisoformat(clock))


def stub(*windows):
    """A stand-in for C1. Each window is (segment ID, start, end, tier).

    Windows exclude their start and include their end. Elsewhere is LOW.
    """

    def exposure(segment, passage):
        for segment_id, start, end, tier in windows:
            if segment.segment_id == segment_id and at(start) < passage <= at(end):
                if tier is Tier.UNKNOWN:
                    return Exposure(tier, missing=("FIXTURE_GAP",))
                return Exposure(
                    tier,
                    rule_ids=(f"fixture-{tier.value.lower()}",),
                    factors=("SYNTHETIC_WINDOW",),
                    inputs=(TraceInput("synthetic_window", 1, "flag"),),
                )
        return Exposure(
            Tier.LOW,
            rule_ids=("fixture-low",),
            inputs=(TraceInput("synthetic_window", 0, "flag"),),
        )

    return exposure


HIGH_ON_B = ("B", "11:30", "12:30", Tier.HIGH)


def context(*windows, **overrides) -> Context:
    base = Context(
        context_id=CONTEXT_ID,
        mode=MODE,
        reference_time=at("08:00"),
        route=ROUTE,
        exposure=stub(*(windows or (HIGH_ON_B,))),
        coverage_start=datetime(2000, 1, 1, tzinfo=UTC),
        coverage_end=datetime(2100, 1, 1, tzinfo=UTC),
        weather_freshness=WeatherFreshness.FRESH,
        provenance=Provenance.SIMULATED,
        ruleset_publishable=False,
        versions={"route": "fixture-route-1", "ruleset": "fixture-rules-1"},
        source_limitations=("SYNTHETIC_TEST_DATA",),
    )
    return replace(base, **overrides)


def record(kind=RecordKind.CLOSED, segments="AB", start="00:00", end=None, **overrides):
    base = OfficialRecord(
        record_id="fixture-record",
        kind=kind,
        segment_ids=frozenset(segments),
        start=at(start),
        end=at(end) if end else None,
        published=at("07:00"),
        confirmed=at("07:00"),
        authority="Fixture authority",
        reference="fixture://record",
        text="Synthetic record for tests",
        provenance=Provenance.SIMULATED,
        ingested=at("07:00"),
        time_interpretation="Synthetic times, used as written.",
        spatial_match=SpatialMatch.CERTAIN,
        verification=Verification.UNVERIFIED,
    )
    if overrides.get("vehicle_effects") and "vehicle_groups" not in overrides:
        # Test notices name one group per supported class, so the effect has a source.
        overrides["vehicle_groups"] = tuple(
            (f"fixture group for {cls}", effect) for cls, effect in overrides["vehicle_effects"].items()
        )
    return replace(base, **overrides)


def run(ctx: Context | None = None, evaluator=None, **changes) -> dict:
    """Assess the fixture through the contract, as a client would."""
    ctx = ctx or context()
    schema = fixture_schema()
    inputs = parse_request({**REQUEST, **changes}, ctx, validator("AssessRequest", schema))
    response = assess(ctx, inputs, evaluator)
    validator("AssessResponse", schema).validate(response)
    return response
