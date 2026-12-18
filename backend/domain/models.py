"""Domain vocabulary and the pinned calculation context (PRD 3.1, 9.1, 11.2)."""

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum
from types import MappingProxyType

ENGINE_VERSION = "0.1.0"
SCHEMA_VERSION = "ww.v1"


class Tier(StrEnum):
    LOW = "LOW"
    MODERATE = "MODERATE"
    ELEVATED = "ELEVATED"
    HIGH = "HIGH"
    UNKNOWN = "UNKNOWN"


# UNKNOWN is deliberately absent: it has no rank and must never be compared.
TIER_RANK = {Tier.LOW: 0, Tier.MODERATE: 1, Tier.ELEVATED: 2, Tier.HIGH: 3}


class Accessibility(StrEnum):
    OPEN = "OPEN"
    RESTRICTED = "RESTRICTED"
    CLOSED = "CLOSED"
    UNKNOWN = "UNKNOWN"


class EvidenceQuality(StrEnum):
    FRESH = "FRESH"
    STALE = "STALE"
    CONTESTED = "CONTESTED"
    INSUFFICIENT = "INSUFFICIENT"


class SourceBasis(StrEnum):
    OFFICIAL = "OFFICIAL"
    COMMUNITY = "COMMUNITY"
    MODEL = "MODEL"
    MIXED = "MIXED"


class Provenance(StrEnum):
    REAL = "REAL"
    HISTORICAL = "HISTORICAL"
    SIMULATED = "SIMULATED"


class WeatherFreshness(StrEnum):
    FRESH = "FRESH"
    STALE = "STALE"
    INSUFFICIENT = "INSUFFICIENT"
    HISTORICAL = "HISTORICAL"


class TripStatus(StrEnum):
    NOT_ADVISABLE_OFFICIAL = "NOT_ADVISABLE_OFFICIAL"
    HIGH_EXPOSURE = "HIGH_EXPOSURE"
    INSUFFICIENT_DATA = "INSUFFICIENT_DATA"
    MODEL_CHECKS_PASS_ACCESS_VERIFIED = "MODEL_CHECKS_PASS_ACCESS_VERIFIED"
    MODEL_CHECKS_PASS_ACCESS_UNVERIFIED = "MODEL_CHECKS_PASS_ACCESS_UNVERIFIED"


class JrmState(StrEnum):
    INFEASIBLE_AT_BASELINE = "INFEASIBLE_AT_BASELINE"
    INSUFFICIENT_DATA = "INSUFFICIENT_DATA"
    ZERO_SLACK = "ZERO_SLACK"
    LIMITED = "LIMITED"
    CAPPED = "CAPPED"


class AdjustmentState(StrEnum):
    KEEP_PLAN = "KEEP_PLAN"
    CHANGE_FOUND = "CHANGE_FOUND"
    OUTBOUND_UNRESOLVED = "OUTBOUND_UNRESOLVED"
    OFFICIAL_BLOCK = "OFFICIAL_BLOCK"
    MINIMUM_REQUIRED = "MINIMUM_REQUIRED"
    NO_GRID_POINT = "NO_GRID_POINT"
    NO_PASSING_TIME_FOUND = "NO_PASSING_TIME_FOUND"
    INSUFFICIENT_DATA = "INSUFFICIENT_DATA"


class LegName(StrEnum):
    OUTBOUND = "OUTBOUND"
    RETURN = "RETURN"


class Direction(StrEnum):
    INCREASING_CHAINAGE = "INCREASING_CHAINAGE"
    DECREASING_CHAINAGE = "DECREASING_CHAINAGE"


class RecordKind(StrEnum):
    CLOSED = "CLOSED"
    RESTRICTED = "RESTRICTED"
    OPEN = "OPEN"


class VehicleEffect(StrEnum):
    """What a RESTRICTED record means for one vehicle class."""

    BLOCKS = "BLOCKS"
    PERMITS = "PERMITS"
    UNRESOLVED = "UNRESOLVED"


class SpatialMatch(StrEnum):
    CERTAIN = "CERTAIN"
    UNCERTAIN = "UNCERTAIN"


class Verification(StrEnum):
    VERIFIED = "VERIFIED"
    UNVERIFIED = "UNVERIFIED"


class AbsenceReason(StrEnum):
    """Why a value is missing (D11). Which reasons fit which value is set in the contract."""

    PROVIDER_VALUE_MISSING = "PROVIDER_VALUE_MISSING"
    NOT_PROVIDED_BY_MODEL = "NOT_PROVIDED_BY_MODEL"
    MISSING_HOUR = "MISSING_HOUR"
    OUTSIDE_DATA_COVERAGE = "OUTSIDE_DATA_COVERAGE"
    TERRAIN_SAMPLES_INVALID = "TERRAIN_SAMPLES_INVALID"
    SOLAR_CALCULATION_UNAVAILABLE = "SOLAR_CALCULATION_UNAVAILABLE"
    SOURCE_UNAVAILABLE = "SOURCE_UNAVAILABLE"
    NO_DAYLIGHT = "NO_DAYLIGHT"
    NO_SAMPLE_IN_DAYLIGHT = "NO_SAMPLE_IN_DAYLIGHT"
    NOT_IMPLEMENTED = "NOT_IMPLEMENTED"


class RouteError(ValueError):
    """The route asset is inconsistent, or a requested span is not supported."""


@dataclass(frozen=True)
class Segment:
    """A stretch of road. Chainage is millimetres from Shimla on every subroute."""

    segment_id: str
    start_mm: int
    end_mm: int

    @property
    def length_mm(self) -> int:
        return self.end_mm - self.start_mm


@dataclass(frozen=True)
class Route:
    segments: tuple[Segment, ...]
    waypoints: dict[str, int]  # waypoint ID -> chainage in mm

    def __post_init__(self):
        if not self.segments:
            raise RouteError("route has no segments")
        if len({s.segment_id for s in self.segments}) != len(self.segments):
            raise RouteError("segment IDs are not unique")
        if any(s.length_mm <= 0 for s in self.segments):
            raise RouteError("segment length must be positive")
        for before, after in zip(self.segments, self.segments[1:]):
            if before.end_mm != after.start_mm:
                raise RouteError(f"gap or overlap after {before.segment_id}")
        boundaries = {s.start_mm for s in self.segments} | {self.segments[-1].end_mm}
        for waypoint, chainage in self.waypoints.items():
            if chainage not in boundaries:
                raise RouteError(f"waypoint {waypoint} is not on a segment boundary")

    def span(self, origin: str, destination: str) -> tuple[Direction, tuple[Segment, ...]]:
        """Segments from origin to destination, in the order they are driven."""
        for waypoint in (origin, destination):
            if waypoint not in self.waypoints:
                raise RouteError(f"unknown waypoint {waypoint}")
        a, b = self.waypoints[origin], self.waypoints[destination]
        if a == b:
            raise RouteError("origin and destination must differ")
        low, high = min(a, b), max(a, b)
        chosen = tuple(s for s in self.segments if low <= s.start_mm and s.end_mm <= high)
        if a < b:
            return Direction.INCREASING_CHAINAGE, chosen
        return Direction.DECREASING_CHAINAGE, chosen[::-1]


@dataclass(frozen=True)
class TraceInput:
    name: str
    value: float | str | None
    unit: str | None = None
    interval_start: datetime | None = None
    interval_end: datetime | None = None
    absence_reason: str | None = None


@dataclass(frozen=True)
class Exposure:
    """What C1 says about one segment at one instant. Carries no access claim."""

    tier: Tier
    rule_ids: tuple[str, ...] = ()
    factors: tuple[str, ...] = ()
    inputs: tuple[TraceInput, ...] = ()
    omitted_rules: tuple[str, ...] = ()
    missing: tuple[str, ...] = ()
    data_timestamp: datetime | None = None
    # Contract objects for the trace (D11). None until the step that produces them runs.
    threshold_tests: tuple[dict, ...] = ()
    source_point: dict | None = None
    solar_terrain: dict | None = None

    def __post_init__(self):
        if self.tier is Tier.UNKNOWN and not self.missing:
            raise ValueError("UNKNOWN exposure must say what is missing")
        if self.missing and self.tier is not Tier.UNKNOWN:
            raise ValueError("missing required input must yield UNKNOWN")


@dataclass(frozen=True)
class OfficialRecord:
    """One official notice.

    `end` is when the notice stops applying. A closure without one stays in
    force; it is never dropped because it is old. A closure that has ended is
    no longer a restriction, but its ending is not evidence that the road is open.

    The fields from `ingested` on are what PRD 9.1 asks every record to carry
    (D11). `vehicle_groups` keeps each group the source names, in its own words;
    `vehicle_effects` is what those mean for the classes this app supports.
    `direction_stated` is None unless set: then a given direction counts as
    stated, and a missing one as unstated and covering both.
    """

    record_id: str
    kind: RecordKind
    segment_ids: frozenset[str]
    start: datetime
    end: datetime | None
    published: datetime
    confirmed: datetime
    authority: str
    reference: str
    text: str
    provenance: Provenance
    ingested: datetime
    time_interpretation: str
    spatial_match: SpatialMatch
    verification: Verification
    direction: Direction | None = None  # None applies to both directions.
    vehicle_effects: dict[str, VehicleEffect] = field(default_factory=dict)
    vehicle_groups: tuple[tuple[str, VehicleEffect], ...] = ()
    direction_stated: bool | None = None
    superseded_by: tuple[str, ...] = ()

    def __post_init__(self):
        if self.direction_stated is not None and self.direction_stated != (self.direction is not None):
            raise ValueError("only a single given direction can be stated, and only a stated one given")
        if not self.time_interpretation.strip():
            raise ValueError("say how the notice's times were read")
        if self.vehicle_effects and not self.vehicle_groups:
            raise ValueError("a vehicle effect needs the vehicle groups the source names")
        if self.record_id in self.superseded_by:
            raise ValueError("a notice cannot replace itself")

    @property
    def directions_stated(self) -> bool:
        return self.direction is not None if self.direction_stated is None else self.direction_stated


ExposureRule = Callable[[Segment, datetime], Exposure]


# Owner exception to PRD 7.1 (18 December 2026): served when no exposure rule exists.
EXPOSURE_NOT_ASSESSED_NOTICE = (
    "Winter exposure has not been assessed. WinterWay has no approved exposure rules, so it says "
    "nothing about snow, ice or whether the road is safe. Journey times and official road access "
    "are shown separately."
)
# Fields left null or empty when exposure was not assessed; null never means zero.
WITHHELD_WHEN_NOT_ASSESSED = (
    "distance_by_tier_m", "contiguous_ranges", "new_high_on_return_m", "unknown_pair_m",
    "delay_cases", "jrm", "overrun_result", "adjustment",
)


@dataclass(frozen=True)
class Context:
    """Everything a comparison is pinned to. Replace it whole, never in part.

    `reference_time` names the data and goes into IDs. `evaluated_at` is the
    server clock of one LIVE request, and official notices are aged against it.
    Nothing else has it: a replay runs on its own fixed reference time.
    """

    context_id: str
    mode: str
    reference_time: datetime
    route: Route
    exposure: ExposureRule
    coverage_start: datetime
    coverage_end: datetime
    weather_freshness: WeatherFreshness
    provenance: Provenance
    ruleset_publishable: bool
    versions: dict[str, str]
    records: tuple[OfficialRecord, ...] = ()
    replay_preset_id: str | None = None
    source_limitations: tuple[str, ...] = ()
    evaluated_at: datetime | None = None
    # LIVE only: when the forecast was fetched, and when the oldest model run
    # behind it started. Freshness is worked out from these at each request.
    forecast_fetched: datetime | None = None
    model_run_started: datetime | None = None
    # Where and in what light a segment is passed, for traces the rules never reach.
    place_evidence: Callable[["Segment", datetime], dict] | None = None
    # ASSESSED, or EXPOSURE_NOT_ASSESSED when the rules hold no rule (owner exception to PRD 7.1).
    exposure_assessment: str = "ASSESSED"

    def __post_init__(self):
        # A private read-only copy, so no caller can change a pinned context later.
        object.__setattr__(self, "versions", MappingProxyType(dict(self.versions)))
        if self.exposure_assessment not in ("ASSESSED", "EXPOSURE_NOT_ASSESSED"):
            raise ValueError("unknown exposure assessment")
        if self.coverage_start > self.coverage_end:
            raise ValueError("weather coverage ends before it starts")

        ids = [r.record_id for r in self.records]
        if len(ids) != len(set(ids)):
            raise ValueError("official record IDs must be unique")
        sources = {r.provenance for r in self.records}
        if self.mode == "LIVE":
            if self.provenance is not Provenance.REAL or self.replay_preset_id:
                raise ValueError("LIVE accepts only real weather and no preset")
            if self.weather_freshness is WeatherFreshness.HISTORICAL:
                raise ValueError("LIVE weather cannot be labelled historical")
            if not sources <= {Provenance.REAL}:
                raise ValueError("LIVE accepts only real official records")
        elif self.mode == "HISTORICAL_REPLAY":
            if self.provenance is not Provenance.HISTORICAL:
                raise ValueError("a replay accepts only historical weather")
            if self.weather_freshness is not WeatherFreshness.HISTORICAL:
                raise ValueError("replay weather must be labelled historical")
            if not sources <= {Provenance.HISTORICAL, Provenance.SIMULATED}:
                raise ValueError("a replay cannot use current official records")
            if self.evaluated_at is not None:
                raise ValueError("a replay runs on its own fixed clock")
            if self.forecast_fetched is not None or self.model_run_started is not None:
                raise ValueError("a replay has no live fetch or model-run times")
        elif self.ruleset_publishable:
            raise ValueError(f"{self.mode!r} is not a public mode")


    @property
    def clock(self) -> datetime:
        """The time that notices are aged against."""
        if self.mode != "LIVE":
            return self.reference_time
        if self.evaluated_at is None:
            raise ValueError("a LIVE context needs the time of the request")
        return self.evaluated_at


@dataclass(frozen=True)
class TripInputs:
    """A validated request. `departure` is the original one, before any delay."""

    origin: str
    destination: str
    departure: datetime
    stay_min: int
    minimum_stay_min: int | None
    vehicle_class: str
    selected_delay_min: int = 0
