/* Generated from contracts/ww.v1.schema.json. Do not edit; run `npm run generate`. */

/**
 * This interface was referenced by `WinterWayContract`'s JSON-Schema
 * via the `definition` "SchemaVersion".
 */
export type SchemaVersion = "ww.v1";
/**
 * The only modes the public API accepts.
 *
 * This interface was referenced by `WinterWayContract`'s JSON-Schema
 * via the `definition` "PublicMode".
 */
export type PublicMode = "LIVE" | "HISTORICAL_REPLAY";
/**
 * This interface was referenced by `WinterWayContract`'s JSON-Schema
 * via the `definition` "ExposureTier".
 */
export type ExposureTier = "LOW" | "MODERATE" | "ELEVATED" | "HIGH" | "UNKNOWN";
/**
 * This interface was referenced by `WinterWayContract`'s JSON-Schema
 * via the `definition` "Accessibility".
 */
export type Accessibility = "OPEN" | "RESTRICTED" | "CLOSED" | "UNKNOWN";
/**
 * This interface was referenced by `WinterWayContract`'s JSON-Schema
 * via the `definition` "EvidenceQuality".
 */
export type EvidenceQuality = "FRESH" | "STALE" | "CONTESTED" | "INSUFFICIENT";
/**
 * This interface was referenced by `WinterWayContract`'s JSON-Schema
 * via the `definition` "SourceBasis".
 */
export type SourceBasis = "OFFICIAL" | "COMMUNITY" | "MODEL" | "MIXED";
/**
 * This interface was referenced by `WinterWayContract`'s JSON-Schema
 * via the `definition` "Provenance".
 */
export type Provenance = "REAL" | "HISTORICAL" | "SIMULATED";
/**
 * This interface was referenced by `WinterWayContract`'s JSON-Schema
 * via the `definition` "WeatherFreshness".
 */
export type WeatherFreshness = "FRESH" | "STALE" | "INSUFFICIENT" | "HISTORICAL";
/**
 * Leading status, in order of precedence.
 *
 * This interface was referenced by `WinterWayContract`'s JSON-Schema
 * via the `definition` "TripStatus".
 */
export type TripStatus =
  | "NOT_ADVISABLE_OFFICIAL"
  | "HIGH_EXPOSURE"
  | "INSUFFICIENT_DATA"
  | "MODEL_CHECKS_PASS_ACCESS_VERIFIED"
  | "MODEL_CHECKS_PASS_ACCESS_UNVERIFIED";
/**
 * This interface was referenced by `WinterWayContract`'s JSON-Schema
 * via the `definition` "JrmState".
 */
export type JrmState = "INFEASIBLE_AT_BASELINE" | "INSUFFICIENT_DATA" | "ZERO_SLACK" | "LIMITED" | "CAPPED";
/**
 * This interface was referenced by `WinterWayContract`'s JSON-Schema
 * via the `definition` "AdjustmentState".
 */
export type AdjustmentState =
  | "KEEP_PLAN"
  | "CHANGE_FOUND"
  | "OUTBOUND_UNRESOLVED"
  | "OFFICIAL_BLOCK"
  | "MINIMUM_REQUIRED"
  | "NO_GRID_POINT"
  | "NO_PASSING_TIME_FOUND"
  | "INSUFFICIENT_DATA";
/**
 * This interface was referenced by `WinterWayContract`'s JSON-Schema
 * via the `definition` "LegName".
 */
export type LegName = "OUTBOUND" | "RETURN";
/**
 * Direction relative to chainage measured from Shimla.
 *
 * This interface was referenced by `WinterWayContract`'s JSON-Schema
 * via the `definition` "Direction".
 */
export type Direction = "INCREASING_CHAINAGE" | "DECREASING_CHAINAGE";
/**
 * CITY_APPROACH is the Shimla city road to Dhalli. It is shown apart from NH-5. AREA_ROAD is a stretch of a road found between any two places in a supported area (E6); its road names are in road_label.
 *
 * This interface was referenced by `WinterWayContract`'s JSON-Schema
 * via the `definition` "RoadSection".
 */
export type RoadSection = "CITY_APPROACH" | "NH5" | "AREA_ROAD";
/**
 * No verified restriction taxonomy exists yet (PRD 4.1), so only UNSPECIFIED is supported.
 *
 * This interface was referenced by `WinterWayContract`'s JSON-Schema
 * via the `definition` "VehicleClass".
 */
export type VehicleClass = "UNSPECIFIED";
/**
 * This interface was referenced by `WinterWayContract`'s JSON-Schema
 * via the `definition` "RecordKind".
 */
export type RecordKind = "CLOSED" | "RESTRICTED" | "OPEN";
/**
 * This interface was referenced by `WinterWayContract`'s JSON-Schema
 * via the `definition` "SegmentIssue".
 */
export type SegmentIssue =
  | "OFFICIAL_BLOCK"
  | "HIGH_EXPOSURE"
  | "DATA_MISSING"
  | "RESTRICTION_UNRESOLVED"
  | "ELEVATED_EXPOSURE"
  | "MODERATE_EXPOSURE";
/**
 * This interface was referenced by `WinterWayContract`'s JSON-Schema
 * via the `definition` "WarningCode".
 */
export type WarningCode =
  | "OFFICIAL_BLOCK"
  | "HIGH_EXPOSURE"
  | "DATA_MISSING"
  | "RESTRICTION_UNRESOLVED"
  | "ELEVATED_EXPOSURE"
  | "MODERATE_EXPOSURE"
  | "RESTRICTION_APPLIES"
  | "ACCESS_UNVERIFIED"
  | "EXPOSURE_NOT_ASSESSED";
/**
 * ASSESSED: exposure rules ran. EXPOSURE_NOT_ASSESSED: no exposure rule exists (owner exception to PRD 7.1, 18 December 2026); every exposure value is UNKNOWN or withheld, and nothing about road conditions or safety may be inferred.
 *
 * This interface was referenced by `WinterWayContract`'s JSON-Schema
 * via the `definition` "ExposureAssessment".
 */
export type ExposureAssessment = "ASSESSED" | "EXPOSURE_NOT_ASSESSED";
/**
 * A response field left null or empty because exposure was not assessed. Null here never means zero.
 *
 * This interface was referenced by `WinterWayContract`'s JSON-Schema
 * via the `definition` "WithheldField".
 */
export type WithheldField =
  | "distance_by_tier_m"
  | "contiguous_ranges"
  | "new_high_on_return_m"
  | "unknown_pair_m"
  | "delay_cases"
  | "jrm"
  | "overrun_result"
  | "adjustment";
/**
 * This interface was referenced by `WinterWayContract`'s JSON-Schema
 * via the `definition` "PairChange".
 */
export type PairChange = "SAME" | "WORSE_ON_RETURN" | "BETTER_ON_RETURN" | "UNKNOWN_PAIR";
/**
 * This interface was referenced by `WinterWayContract`'s JSON-Schema
 * via the `definition` "AdjustmentReason".
 */
export type AdjustmentReason =
  | "OFFICIAL_BLOCK"
  | "OUTBOUND_HIGH"
  | "OUTBOUND_INCOMPLETE"
  | "RETURN_HIGH"
  | "RETURN_INCOMPLETE"
  | "RESTRICTION_UNRESOLVED";
/**
 * This interface was referenced by `WinterWayContract`'s JSON-Schema
 * via the `definition` "AdjustmentLimitation".
 */
export type AdjustmentLimitation =
  | "OVERRUN_REINTRODUCES_HIGH"
  | "OVERRUN_HITS_OFFICIAL_BLOCK"
  | "NO_EARLIER_OPTION_WITHIN_MINIMUM"
  | "EARLIER_OPTION_DOES_NOT_PASS"
  | "BOUND_BY_MINIMUM_STAY"
  | "WARNINGS_REMAIN"
  | "WARNING_TIER_INCREASED"
  | "ACCESS_UNVERIFIED";
/**
 * This interface was referenced by `WinterWayContract`'s JSON-Schema
 * via the `definition` "UtcInstant".
 */
export type UtcInstant = string;
/**
 * This interface was referenced by `WinterWayContract`'s JSON-Schema
 * via the `definition` "IstInstant".
 */
export type IstInstant = string;
/**
 * This interface was referenced by `WinterWayContract`'s JSON-Schema
 * via the `definition` "LocalDate".
 */
export type LocalDate = string;
/**
 * This interface was referenced by `WinterWayContract`'s JSON-Schema
 * via the `definition` "LocalTime".
 */
export type LocalTime = string;
/**
 * This interface was referenced by `WinterWayContract`'s JSON-Schema
 * via the `definition` "Id".
 */
export type Id = string;
/**
 * This interface was referenced by `WinterWayContract`'s JSON-Schema
 * via the `definition` "Metres".
 */
export type Metres = number;
/**
 * This interface was referenced by `WinterWayContract`'s JSON-Schema
 * via the `definition` "StayMinutes".
 */
export type StayMinutes = number;
/**
 * This interface was referenced by `WinterWayContract`'s JSON-Schema
 * via the `definition` "NullableUtc".
 */
export type NullableUtc = UtcInstant | null;
/**
 * This interface was referenced by `WinterWayContract`'s JSON-Schema
 * via the `definition` "NullableId".
 */
export type NullableId = Id | null;
/**
 * This interface was referenced by `WinterWayContract`'s JSON-Schema
 * via the `definition` "NullableCriticalSegment".
 */
export type NullableCriticalSegment = CriticalSegment | null;
/**
 * This interface was referenced by `WinterWayContract`'s JSON-Schema
 * via the `definition` "AbsenceReason".
 */
export type AbsenceReason =
  | "PROVIDER_VALUE_MISSING"
  | "NOT_PROVIDED_BY_MODEL"
  | "MISSING_HOUR"
  | "OUTSIDE_DATA_COVERAGE"
  | "TERRAIN_SAMPLES_INVALID"
  | "SOLAR_CALCULATION_UNAVAILABLE"
  | "SOURCE_UNAVAILABLE"
  | "NO_DAYLIGHT"
  | "NO_SAMPLE_IN_DAYLIGHT"
  | "NOT_IMPLEMENTED";
/**
 * This interface was referenced by `WinterWayContract`'s JSON-Schema
 * via the `definition` "SourcePoint".
 */
export type SourcePoint = {
  weather_point_id: NullableId;
  /**
   * @minItems 2
   * @maxItems 2
   */
  grid_lon_lat: [number, number] | null;
  provider_height_m: number | null;
  road_height_m: number | null;
  absent_values: AbsentValue[];
  /**
   * Diagnostic. Road height minus provider height. Left out unless both heights are known. Never used to correct a temperature.
   */
  height_difference_m?: number;
};
/**
 * This interface was referenced by `WinterWayContract`'s JSON-Schema
 * via the `definition` "ThresholdTest".
 */
export type ThresholdTest = {
  rule_id: Id;
  input: string;
  value: number | null;
  operator: "<" | "<=" | ">" | ">=";
  threshold: number;
  unit: string;
  met: boolean | null;
  absence_reason: AbsenceReason | null;
};
/**
 * This interface was referenced by `WinterWayContract`'s JSON-Schema
 * via the `definition` "SolarTerrain".
 */
export type SolarTerrain = {
  /**
   * For the segment's stored road points, both ends included, at one instant, its passage time. Decided by maximum_sun_altitude_deg alone. NIGHT: the sun is at or below the horizon at every stored road point. DAYLIGHT: it is above the horizon at one or more. UNKNOWN: the maximum is not known. Says nothing about places between stored points.
   */
  light: "NIGHT" | "DAYLIGHT" | "UNKNOWN";
  /**
   * Diagnostic measurement. Sun altitude at the segment's midpoint at its passage time. Never decides light.
   */
  sun_altitude_deg: number | null;
  /**
   * Diagnostic measurement. Sun azimuth at the segment's midpoint at its passage time. Never decides light.
   */
  sun_azimuth_deg: number | null;
  /**
   * Highest sun altitude across every stored road point of the segment, both ends included, at its passage time. Not limited to the shade samples.
   */
  maximum_sun_altitude_deg: number | null;
  shade_fraction: number | null;
  recent_shade_fraction: number | null;
  daylight_length_m: Metres | null;
  samples_total: number | null;
  samples_valid: number | null;
  /**
   * Share of the usable samples' road length that rests on patched terrain. 0 means measured and none found.
   */
  weak_terrain_fraction: number | null;
  terrain_version: string | null;
  shade_config_version: string | null;
  absent_values: AbsentValue[];
  /**
   * Diagnostic. Road left out of the shade calculation because it is in a tunnel. Left out unless tunnels were checked; 0 means checked and none found.
   */
  excluded_tunnel_length_m?: number;
};
/**
 * This interface was referenced by `WinterWayContract`'s JSON-Schema
 * via the `definition` "OfficialRecord".
 */
export type OfficialRecord = {
  record_id: Id;
  kind: RecordKind;
  authority: string;
  reference: string;
  text: string;
  published_utc: UtcInstant;
  confirmed_utc: UtcInstant;
  start_utc: UtcInstant;
  end_utc: NullableUtc;
  provenance: Provenance;
  stale: boolean;
  ingested_utc: UtcInstant;
  /**
   * @minItems 1
   */
  segment_ids: [Id, ...Id[]];
  /**
   * @minItems 1
   */
  directions: [Direction, ...Direction[]];
  /**
   * True if the source states the direction. False if it does not, and the notice is treated as covering both.
   */
  directions_stated: boolean;
  /**
   * Every vehicle group the source names, in its own words. Empty means it names none.
   */
  vehicle_applicability: VehicleApplicability[];
  /**
   * Effect on the requested vehicle class. NOT_APPLICABLE unless kind is RESTRICTED.
   */
  vehicle_effect: "BLOCKS" | "PERMITS" | "UNRESOLVED" | "NOT_APPLICABLE";
  /**
   * Empty means no replacement is recorded.
   */
  superseded_by: Id[];
  spatial_match: "CERTAIN" | "UNCERTAIN";
  verification: "VERIFIED" | "UNVERIFIED";
  /**
   * Display only. Quality of this one notice when the question was asked. Never decides access, exposure or blocking.
   */
  quality: "FRESH" | "STALE" | "CONTESTED" | "INSUFFICIENT";
  time_interpretation: string;
  /**
   * Diagnostic. Last confirmation plus 12 hours.
   */
  stale_from_utc?: string;
};
/**
 * @minItems 2
 * @maxItems 2
 *
 * This interface was referenced by `WinterWayContract`'s JSON-Schema
 * via the `definition` "LonLat".
 */
export type LonLat = [number, number];

/**
 * Single source of truth for the WinterWay wire contract. Python validates against this file; TypeScript types are generated from it. Wire distances are metres, instants are ISO 8601 with an offset.
 */
export interface WinterWayContract {}
/**
 * This interface was referenced by `WinterWayContract`'s JSON-Schema
 * via the `definition` "AssessRequest".
 */
export interface AssessRequest {
  schema_version: SchemaVersion;
  context_id: Id;
  mode: PublicMode;
  /**
   * Allowlisted replay preset. Rejected in LIVE.
   */
  replay_preset_id?: Id | null;
  origin_waypoint_id: Id;
  destination_waypoint_id: Id;
  travel_date_local: LocalDate;
  /**
   * Original departure, before any selected delay.
   */
  departure_time_local: string;
  timezone: "Asia/Kolkata";
  stay_minutes: StayMinutes;
  /**
   * Shortest acceptable stay. Needed before a shorter stay can be suggested; never above stay_minutes.
   */
  minimum_stay_minutes?: StayMinutes | null;
  vehicle_class: VehicleClass;
  /**
   * Which departure-delay case is expanded. Applied exactly once.
   */
  selected_delay_min: 0 | 30 | 60;
  /**
   * E6. A road found by POST /v1/routes. Absent or null means the stored Shimla-Narkanda road.
   */
  route_key?: Id | null;
}
/**
 * This interface was referenced by `WinterWayContract`'s JSON-Schema
 * via the `definition` "OutlookRequest".
 */
export interface OutlookRequest {
  schema_version: SchemaVersion;
  context_id: Id;
  mode: PublicMode;
  replay_preset_id?: NullableId;
  date_local: LocalDate;
  focus_segment_id?: NullableId;
  focus_timestamp_utc?: NullableUtc;
}
/**
 * This interface was referenced by `WinterWayContract`'s JSON-Schema
 * via the `definition` "MatrixRequest".
 */
export interface MatrixRequest {
  schema_version: SchemaVersion;
  context_id: Id;
  mode: PublicMode;
  replay_preset_id?: NullableId;
  date_local: LocalDate;
  origin_waypoint_id: Id;
  destination_waypoint_id: Id;
  vehicle_class: VehicleClass;
  /**
   * E6. A road found by POST /v1/routes. Absent or null means the stored Shimla-Narkanda road.
   */
  route_key?: Id | null;
}
/**
 * One tested trip. Every result is null when the departure can't be planned, and unavailable says why.
 *
 * This interface was referenced by `WinterWayContract`'s JSON-Schema
 * via the `definition` "MatrixCell".
 */
export interface MatrixCell {
  departure_time_local: LocalTime;
  stay_minutes: StayMinutes;
  unavailable: "PAST" | "OUTSIDE_FORECAST" | null;
  /**
   * The whole trip: HIGH on any stretch, else UNKNOWN on any, else the strongest grade.
   */
  level: ExposureTier | null;
  outbound_level: ExposureTier | null;
  return_level: ExposureTier | null;
  status: TripStatus | null;
  complete: boolean | null;
  departure_utc: NullableUtc;
  return_departure_utc: NullableUtc;
  home_arrival_utc: NullableUtc;
  distance_by_tier_m: LegDistances | null;
  /**
   * The first stretch of road with the trip's level, unless that is LOW.
   */
  main_range: TierRange | null;
}
/**
 * This interface was referenced by `WinterWayContract`'s JSON-Schema
 * via the `definition` "LegDistances".
 */
export interface LegDistances {
  outbound: TierDistances;
  return: TierDistances;
}
/**
 * This interface was referenced by `WinterWayContract`'s JSON-Schema
 * via the `definition` "TierDistances".
 */
export interface TierDistances {
  LOW: Metres;
  MODERATE: Metres;
  ELEVATED: Metres;
  HIGH: Metres;
  UNKNOWN: Metres;
}
/**
 * This interface was referenced by `WinterWayContract`'s JSON-Schema
 * via the `definition` "TierRange".
 */
export interface TierRange {
  leg: LegName;
  tier: ExposureTier;
  start_chainage_m: Metres;
  end_chainage_m: Metres;
  length_m: Metres;
  segment_ids: Id[];
  first_passage_utc: UtcInstant;
  last_passage_utc: UtcInstant;
}
/**
 * One day's trips on one road: six departures by four stays, by the same engine as AssessResponse.
 *
 * This interface was referenced by `WinterWayContract`'s JSON-Schema
 * via the `definition` "MatrixResponse".
 */
export interface MatrixResponse {
  schema_version: SchemaVersion;
  engine_version: string;
  context_id: Id;
  mode: PublicMode;
  date_local: LocalDate;
  origin_waypoint_id: Id;
  destination_waypoint_id: Id;
  /**
   * @minItems 24
   * @maxItems 24
   */
  cells: [
    MatrixCell,
    MatrixCell,
    MatrixCell,
    MatrixCell,
    MatrixCell,
    MatrixCell,
    MatrixCell,
    MatrixCell,
    MatrixCell,
    MatrixCell,
    MatrixCell,
    MatrixCell,
    MatrixCell,
    MatrixCell,
    MatrixCell,
    MatrixCell,
    MatrixCell,
    MatrixCell,
    MatrixCell,
    MatrixCell,
    MatrixCell,
    MatrixCell,
    MatrixCell,
    MatrixCell
  ];
}
/**
 * E9. Official alerts beside one trip: the road, and when the trip starts and ends.
 *
 * This interface was referenced by `WinterWayContract`'s JSON-Schema
 * via the `definition` "AlertsRequest".
 */
export interface AlertsRequest {
  schema_version: SchemaVersion;
  mode: "LIVE";
  route_key?: NullableId;
  trip_start_utc: UtcInstant;
  trip_end_utc: UtcInstant;
}
/**
 * One alert of the government feed. It never changes a weather level or road access.
 *
 * This interface was referenced by `WinterWayContract`'s JSON-Schema
 * via the `definition` "OfficialAlert".
 */
export interface OfficialAlert {
  alert_id: Id;
  event: string;
  severity: "Extreme" | "Severe" | "Moderate" | "Minor" | "Unknown";
  headline: string;
  instruction: string | null;
  area: string;
  issuer: string;
  /**
   * The alert applies only above this height.
   */
  above_m: number | null;
  starts_utc: UtcInstant;
  expires_utc: UtcInstant;
  url: string;
  /**
   * The alert's area covers part of this road.
   */
  on_road: boolean;
  /**
   * The alert is in force at some moment of the trip.
   */
  during_trip: boolean;
}
/**
 * This interface was referenced by `WinterWayContract`'s JSON-Schema
 * via the `definition` "AlertsResponse".
 */
export interface AlertsResponse {
  schema_version: SchemaVersion;
  /**
   * UNAVAILABLE: the feed could not be read. Never to be shown as no alerts.
   */
  state: "CHECKED" | "UNAVAILABLE";
  checked_utc: NullableUtc;
  source: string;
  /**
   * Every alert for the state in force now or later, those on this road and trip first.
   */
  alerts: OfficialAlert[];
}
/**
 * This interface was referenced by `WinterWayContract`'s JSON-Schema
 * via the `definition` "Segment".
 */
export interface Segment {
  segment_id: Id;
  section: RoadSection;
  /**
   * @minItems 2
   */
  geometry_coordinates_lon_lat: [[number, number], [number, number], ...[number, number][]];
  start_chainage_m: Metres;
  end_chainage_m: Metres;
  length_m: Metres;
  waypoint_boundaries: Id[];
  terrain_ref: string | null;
  weather_point_id: Id;
  /**
   * E6. The mapped road names or numbers of an AREA_ROAD stretch, for example NH-3 or MDR-29. Null where the map names none.
   */
  road_label?: string | null;
  /**
   * E6. Length of mapped tunnel inside this stretch. Weather outside does not apply inside a tunnel.
   */
  tunnel_m?: number;
}
/**
 * This interface was referenced by `WinterWayContract`'s JSON-Schema
 * via the `definition` "Waypoint".
 */
export interface Waypoint {
  waypoint_id: Id;
  name: string;
  chainage_m: Metres;
}
/**
 * This interface was referenced by `WinterWayContract`'s JSON-Schema
 * via the `definition` "WeatherPoint".
 */
export interface WeatherPoint {
  weather_point_id: Id;
  /**
   * @minItems 2
   * @maxItems 2
   */
  requested_lon_lat: [number, number];
  /**
   * @minItems 2
   * @maxItems 2
   */
  returned_lon_lat: [number, number] | null;
  returned_elevation_m: number | null;
  available: boolean;
  /**
   * E6. The nearest named place, to tell the point apart. Not a place the forecast is for.
   */
  name?: string;
}
/**
 * This interface was referenced by `WinterWayContract`'s JSON-Schema
 * via the `definition` "LivePipelineHealth".
 */
export interface LivePipelineHealth {
  status: "OK" | "DEGRADED" | "STALE" | "UNAVAILABLE";
  last_attempt_utc: NullableUtc;
  last_attempt_status: "SUCCEEDED" | "FAILED" | "IN_PROGRESS" | null;
  last_successful_ingestion_utc: NullableUtc;
  source_issue_utc: NullableUtc;
  model_id: string | null;
  coverage_start_utc: NullableUtc;
  coverage_end_utc: NullableUtc;
  snapshot_id: string | null;
  updated_at: NullableUtc;
  correlation_id: string | null;
}
/**
 * This interface was referenced by `WinterWayContract`'s JSON-Schema
 * via the `definition` "HistoricalManifestSummary".
 */
export interface HistoricalManifestSummary {
  manifest_id: Id;
  model_id: string;
  period_start_utc: UtcInstant;
  period_end_utc: UtcInstant;
  retrieved_utc: UtcInstant;
  checksum_sha256: string;
}
/**
 * This interface was referenced by `WinterWayContract`'s JSON-Schema
 * via the `definition` "ContextResponse".
 */
export interface ContextResponse {
  context_id: Id;
  schema_version: SchemaVersion;
  engine_version: string;
  mode: PublicMode;
  reference_time_utc: UtcInstant;
  route_version: string;
  terrain_version: string;
  mapping_version: string;
  ruleset_version: string;
  evidence_version: string;
  snapshot_id: string;
  provider: string;
  model_id: string;
  data_start_utc: UtcInstant;
  data_end_utc: UtcInstant;
  local_dates: LocalDate[];
  gap_flags: string[];
  waypoints: Waypoint[];
  route_length_m: Metres;
  segments: Segment[];
  weather_points: WeatherPoint[];
  live_pipeline_health: LivePipelineHealth;
  historical_manifest: HistoricalManifestSummary | null;
  simulation_preset_id: NullableId;
  capabilities: {
    matrix: boolean;
    outlook: boolean;
    any_route?: AnyRouteCapability;
  };
  route_summary?: RouteSummary;
  exposure_assessment: ExposureAssessment;
  /**
   * Mandatory disclosure when exposure was not assessed; any client showing journey results must display it prominently.
   */
  exposure_notice: string | null;
}
/**
 * E6. Present only while the any_route_public gate is open: trips between any two places of this area can be planned.
 */
export interface AnyRouteCapability {
  area_id: Id;
  area_name: string;
  area_version: Id;
  /**
   * Where the website loads the place list from, on its own address.
   */
  places_path: string;
  /**
   * Where the website loads the shape of the supported roads from.
   */
  coverage_path: string;
  /**
   * @minItems 4
   * @maxItems 4
   */
  bounds_lon_lat: [number, number, number, number];
  limits: {
    min_trip_m: Metres;
    max_trip_m: Metres;
    note_road_distance_m: Metres;
    max_road_distance_m: Metres;
    stored_town_radius_m: Metres;
    high_road_m: Metres;
    return_differs_m: Metres;
    return_offset_m: Metres;
    height_difference_m: Metres;
  };
  sources: AreaSource[];
}
/**
 * This interface was referenced by `WinterWayContract`'s JSON-Schema
 * via the `definition` "AreaSource".
 */
export interface AreaSource {
  name: string;
  licence: string;
  url: string;
  retrieved: string | null;
}
/**
 * E6. The road found between two places. Present only in a context made from a route_key.
 */
export interface RouteSummary {
  area_id: Id;
  area_version: Id;
  origin_name: string;
  destination_name: string;
  facts: RouteFacts;
}
/**
 * E6. What a road is like, worked out from the prepared area data. Says nothing about whether it is open.
 *
 * This interface was referenced by `WinterWayContract`'s JSON-Schema
 * via the `definition` "RouteFacts".
 */
export interface RouteFacts {
  route_key: Id;
  /**
   * a: quickest by road type. b: quickest that stays under the height limit, offered only when a goes above it.
   */
  choice: "a" | "b";
  length_m: Metres;
  roads: RoadName[];
  /**
   * Highest prepared height outside tunnels. Null when no height is known.
   */
  highest_point_m: number | null;
  highest_point_place: string | null;
  passes: MountainPass[];
  tunnel_m: Metres;
  /**
   * Length of the legal way back that runs more than 150 m away from the way out (AD-7). Mentioned when over 1 km.
   */
  return_differs_m: number;
  /**
   * True when the road goes above 3,000 m (AD-6). Not an exposure rule.
   */
  high_road: boolean;
  high_road_notice: string | null;
}
/**
 * This interface was referenced by `WinterWayContract`'s JSON-Schema
 * via the `definition` "RoadName".
 */
export interface RoadName {
  label: string | null;
  length_m: Metres;
}
/**
 * This interface was referenced by `WinterWayContract`'s JSON-Schema
 * via the `definition` "MountainPass".
 */
export interface MountainPass {
  name: string;
  /**
   * From the prepared terrain. Null when it has no usable height there.
   */
  height_m: number | null;
  chainage_m: Metres;
}
/**
 * This interface was referenced by `WinterWayContract`'s JSON-Schema
 * via the `definition` "TierDeltas".
 */
export interface TierDeltas {
  LOW: number;
  MODERATE: number;
  ELEVATED: number;
  HIGH: number;
  UNKNOWN: number;
}
/**
 * This interface was referenced by `WinterWayContract`'s JSON-Schema
 * via the `definition` "Traversal".
 */
export interface Traversal {
  segment_id: Id;
  leg: LegName;
  direction: Direction;
  start_chainage_m: Metres;
  end_chainage_m: Metres;
  length_m: Metres;
  entry_utc: UtcInstant;
  /**
   * Estimated instant at the segment midpoint. Environmental inputs are read here.
   */
  passage_utc: string;
  exit_utc: UtcInstant;
  /**
   * passage_utc in IST. Label it 'estimated passage', not arrival.
   */
  estimated_arrival_ist: string;
  exposure_tier: ExposureTier;
  contributing_factors: string[];
  data_timestamp: NullableUtc;
  freshness: WeatherFreshness;
  accessibility: Accessibility;
  evidence_quality: EvidenceQuality;
  source_basis: SourceBasis;
  provenance: Provenance;
  /**
   * Record IDs of applicable official restrictions.
   */
  restrictions: Id[];
  trace_id: Id;
}
/**
 * This interface was referenced by `WinterWayContract`'s JSON-Schema
 * via the `definition` "Leg".
 */
export interface Leg {
  leg: LegName;
  direction: Direction;
  departure_utc: UtcInstant;
  arrival_utc: UtcInstant;
  length_m: Metres;
  traversals: Traversal[];
}
/**
 * The same physical stretch on both legs.
 *
 * This interface was referenced by `WinterWayContract`'s JSON-Schema
 * via the `definition` "SegmentPair".
 */
export interface SegmentPair {
  segment_id: Id;
  length_m: Metres;
  outbound_tier: ExposureTier;
  return_tier: ExposureTier;
  outbound_passage_utc: UtcInstant;
  return_passage_utc: UtcInstant;
  change: PairChange;
  /**
   * Null when exposure was not assessed: false would wrongly suggest the return is no worse.
   */
  new_high_on_return: boolean | null;
  rules_added: string[];
  rules_removed: string[];
  access_changed: boolean;
}
/**
 * This interface was referenced by `WinterWayContract`'s JSON-Schema
 * via the `definition` "CriticalSegment".
 */
export interface CriticalSegment {
  segment_id: Id;
  leg: LegName;
  issue: SegmentIssue;
  passage_utc: UtcInstant;
}
/**
 * This interface was referenced by `WinterWayContract`'s JSON-Schema
 * via the `definition` "Warning".
 */
export interface Warning {
  code: WarningCode;
  leg: LegName;
  distance_m: Metres;
}
/**
 * This interface was referenced by `WinterWayContract`'s JSON-Schema
 * via the `definition` "MissingInput".
 */
export interface MissingInput {
  segment_id: Id;
  leg: LegName;
  /**
   * @minItems 1
   */
  reasons: [string, ...string[]];
}
/**
 * Why one value in the same object is null.
 *
 * This interface was referenced by `WinterWayContract`'s JSON-Schema
 * via the `definition` "AbsentValue".
 */
export interface AbsentValue {
  field: string;
  reason: AbsenceReason;
  detail: string;
}
/**
 * This interface was referenced by `WinterWayContract`'s JSON-Schema
 * via the `definition` "EvidenceFreshness".
 */
export interface EvidenceFreshness {
  record_id: Id;
  /**
   * 12 hours old or more when the question was asked.
   */
  stale_at_request: boolean;
  /**
   * 12 hours old or more when asked, or on entry to this segment. A stale closure or restriction still applies.
   */
  stale_at_entry: boolean;
}
/**
 * This interface was referenced by `WinterWayContract`'s JSON-Schema
 * via the `definition` "VehicleApplicability".
 */
export interface VehicleApplicability {
  vehicle_class: string;
  effect: "BLOCKS" | "PERMITS" | "UNRESOLVED";
}
/**
 * This interface was referenced by `WinterWayContract`'s JSON-Schema
 * via the `definition` "TraceInput".
 */
export interface TraceInput {
  name: string;
  value: number | string | null;
  unit: string | null;
  interval_start_utc: NullableUtc;
  interval_end_utc: NullableUtc;
  absence_reason: string | null;
}
/**
 * This interface was referenced by `WinterWayContract`'s JSON-Schema
 * via the `definition` "Trace".
 */
export interface Trace {
  trace_id: Id;
  context_id: Id;
  leg: LegName;
  segment_id: Id;
  direction: Direction;
  entry_utc: UtcInstant;
  passage_utc: UtcInstant;
  exit_utc: UtcInstant;
  inputs: TraceInput[];
  triggered_rule_ids: string[];
  omitted_rules: string[];
  missing: string[];
  evidence_record_ids: Id[];
  effect: ExposureTier;
  source_point: SourcePoint;
  threshold_tests: ThresholdTest[];
  solar_terrain: SolarTerrain;
  /**
   * One entry per notice in evidence_record_ids, sorted by record_id. Empty means no notice applies here.
   */
  evidence_freshness: EvidenceFreshness[];
}
/**
 * Journey Resilience Margin: extra INITIAL-departure delay only. Not tolerance for overstaying.
 *
 * This interface was referenced by `WinterWayContract`'s JSON-Schema
 * via the `definition` "Jrm".
 */
export interface Jrm {
  margin_min: number | null;
  state: JrmState;
  tested_offsets_min: number[];
  /**
   * Largest offset seen passing before missing data stopped the sweep. Not a margin.
   */
  observed_lower_bound_min: number | null;
  limiting_offset_min: number | null;
  limiting_status: TripStatus | null;
  limiting_segment: NullableCriticalSegment;
}
/**
 * This interface was referenced by `WinterWayContract`'s JSON-Schema
 * via the `definition` "DelayCase".
 */
export interface DelayCase {
  delay_min: 0 | 30 | 60;
  plan_id: Id;
  effective_departure_utc: UtcInstant;
  home_arrival_utc: UtcInstant;
  status: TripStatus;
  model_pass: boolean;
  complete: boolean;
  access_summary: Accessibility;
  distance_by_tier_m: LegDistances;
  jrm: Jrm;
}
/**
 * Leaving the destination later than planned. The outbound leg does not move.
 *
 * This interface was referenced by `WinterWayContract`'s JSON-Schema
 * via the `definition` "OverrunResult".
 */
export interface OverrunResult {
  extra_stay_min: 15;
  status: TripStatus;
  model_pass: boolean;
  complete: boolean;
  return_departure_utc: UtcInstant;
  home_arrival_utc: UtcInstant;
  return_distance_by_tier_m: TierDistances;
  critical_segment: NullableCriticalSegment;
}
/**
 * This interface was referenced by `WinterWayContract`'s JSON-Schema
 * via the `definition` "StayOption".
 */
export interface StayOption {
  plan_id: Id;
  stay_minutes: StayMinutes;
  stay_reduction_min: number;
  status: TripStatus;
  model_pass: boolean;
  complete: boolean;
  access_summary: Accessibility;
  return_departure_utc: UtcInstant;
  home_arrival_utc: UtcInstant;
  distance_by_tier_m: LegDistances;
  overrun_model_pass: boolean;
}
/**
 * This interface was referenced by `WinterWayContract`'s JSON-Schema
 * via the `definition` "TestedStay".
 */
export interface TestedStay {
  stay_minutes: StayMinutes;
  status: TripStatus;
}
/**
 * This interface was referenced by `WinterWayContract`'s JSON-Schema
 * via the `definition` "Adjustment".
 */
export interface Adjustment {
  state: AdjustmentState;
  original_plan_id: Id;
  minimum_stay_min: StayMinutes | null;
  step_min: 15;
  tested_count: number;
  /**
   * Reductions tested in order, up to the one that decided the state.
   */
  tested_stays: TestedStay[];
  /**
   * Stays ruled out by an official block rather than by the model.
   */
  exclusions: TestedStay[];
  reasons: AdjustmentReason[];
  limitations: AdjustmentLimitation[];
  candidate: StayOption | null;
  overrun_result: OverrunResult | null;
  earlier_option: StayOption | null;
  changed_segment_ids: Id[];
  tier_delta_m: TierDeltas | null;
  stay_reduction_min: number | null;
  return_departure_utc: NullableUtc;
  home_arrival_utc: NullableUtc;
}
/**
 * This interface was referenced by `WinterWayContract`'s JSON-Schema
 * via the `definition` "NormalizedInputs".
 */
export interface NormalizedInputs {
  origin_waypoint_id: Id;
  destination_waypoint_id: Id;
  original_departure_utc: UtcInstant;
  selected_delay_min: 0 | 30 | 60;
  effective_departure_utc: UtcInstant;
  effective_departure_ist: IstInstant;
  stay_minutes: StayMinutes;
  minimum_stay_minutes: StayMinutes | null;
  vehicle_class: VehicleClass;
}
/**
 * This interface was referenced by `WinterWayContract`'s JSON-Schema
 * via the `definition` "AssessResponse".
 */
export interface AssessResponse {
  schema_version: SchemaVersion;
  engine_version: string;
  context_id: Id;
  mode: PublicMode;
  /**
   * Identifies one physical itinerary under one context, however it was requested.
   */
  plan_id: string;
  /**
   * plan_id plus the minimum-stay constraint and delay anchor.
   */
  comparison_id: string;
  normalized_inputs: NormalizedInputs;
  pace_kmh: 28;
  status: TripStatus;
  model_pass: boolean;
  complete: boolean;
  simulated_evidence: boolean;
  access_summary: Accessibility;
  outbound: Leg;
  return: Leg;
  stay_minutes: StayMinutes;
  destination_arrival_utc: UtcInstant;
  return_departure_utc: UtcInstant;
  home_arrival_utc: UtcInstant;
  distance_by_tier_m: LegDistances | null;
  contiguous_ranges: TierRange[];
  segment_pairs: SegmentPair[];
  new_high_on_return_m: Metres | null;
  unknown_pair_m: Metres | null;
  /**
   * First stretch that becomes HIGH only on the return, if any.
   */
  comparison_segment_id: Id | null;
  critical_segment: NullableCriticalSegment;
  warnings: Warning[];
  missing: MissingInput[];
  blocking_record_ids: Id[];
  official_records: OfficialRecord[];
  delay_cases: DelayCase[];
  jrm: Jrm | null;
  overrun_result: OverrunResult | null;
  adjustment: Adjustment | null;
  traces: Trace[];
  source_limitations: string[];
  exposure_assessment: ExposureAssessment;
  /**
   * Mandatory disclosure when exposure was not assessed; any client showing journey results must display it prominently.
   */
  exposure_notice: string | null;
  withheld_fields: WithheldField[];
}
/**
 * E6. A position chosen by the traveller. The server uses it to answer and then forgets it.
 *
 * This interface was referenced by `WinterWayContract`'s JSON-Schema
 * via the `definition` "LonLatPoint".
 */
export interface LonLatPoint {
  lon: number;
  lat: number;
}
/**
 * E6. POST /v1/routes: two positions in, one or two roads out. POST, so that positions never appear in a web address or an access log.
 *
 * This interface was referenced by `WinterWayContract`'s JSON-Schema
 * via the `definition` "RoutesRequest".
 */
export interface RoutesRequest {
  schema_version: SchemaVersion;
  mode: PublicMode;
  origin: LonLatPoint;
  destination: LonLatPoint;
}
/**
 * E6. POST /v1/context: a road key in, the usual context out.
 *
 * This interface was referenced by `WinterWayContract`'s JSON-Schema
 * via the `definition` "AreaContextRequest".
 */
export interface AreaContextRequest {
  schema_version: SchemaVersion;
  mode: PublicMode;
  route_key: Id;
}
/**
 * E6. Where a chosen position meets the road. The chosen position itself is not repeated.
 *
 * This interface was referenced by `WinterWayContract`'s JSON-Schema
 * via the `definition` "RoutePlacement".
 */
export interface RoutePlacement {
  road_lon_lat: LonLat;
  distance_to_road_m: Metres;
  /**
   * A name such as Kasauli or Near Jibhi. Null when no named place is near.
   */
  near_place: string | null;
  /**
   * True when the distance is over the limit that is pointed out (500 m, AD-5).
   */
  far_from_road: boolean;
}
/**
 * This interface was referenced by `WinterWayContract`'s JSON-Schema
 * via the `definition` "RouteOption".
 */
export interface RouteOption {
  route_key: Id;
  choice: "a" | "b";
  length_m: Metres;
  roads: RoadName[];
  highest_point_m: number | null;
  highest_point_place: string | null;
  passes: MountainPass[];
  tunnel_m: Metres;
  return_differs_m: Metres;
  high_road: boolean;
  high_road_notice: string | null;
  /**
   * The option the website selects first: the lower road when one is offered (AR-08).
   */
  selected: boolean;
  /**
   * @minItems 2
   */
  geometry_coordinates_lon_lat: [LonLat, LonLat, ...LonLat[]];
}
/**
 * This interface was referenced by `WinterWayContract`'s JSON-Schema
 * via the `definition` "RoutesResponse".
 */
export interface RoutesResponse {
  schema_version: SchemaVersion;
  area_id: Id;
  area_version: Id;
  origin: RoutePlacement;
  destination: RoutePlacement;
  /**
   * @minItems 1
   * @maxItems 2
   */
  options: [RouteOption] | [RouteOption, RouteOption];
}
/**
 * E6. The road a context was made for, with the names of its two ends.
 *
 * This interface was referenced by `WinterWayContract`'s JSON-Schema
 * via the `definition` "RouteSummary".
 */
export interface RouteSummary1 {
  area_id: Id;
  area_version: Id;
  origin_name: string;
  destination_name: string;
  facts: RouteFacts;
}
/**
 * This interface was referenced by `WinterWayContract`'s JSON-Schema
 * via the `definition` "AnyRouteCapability".
 */
export interface AnyRouteCapability1 {
  area_id: Id;
  area_name: string;
  area_version: Id;
  /**
   * Where the website loads the place list from, on its own address.
   */
  places_path: string;
  /**
   * Where the website loads the shape of the supported roads from.
   */
  coverage_path: string;
  /**
   * @minItems 4
   * @maxItems 4
   */
  bounds_lon_lat: [number, number, number, number];
  limits: {
    min_trip_m: Metres;
    max_trip_m: Metres;
    note_road_distance_m: Metres;
    max_road_distance_m: Metres;
    stored_town_radius_m: Metres;
    high_road_m: Metres;
    return_differs_m: Metres;
    return_offset_m: Metres;
    height_difference_m: Metres;
  };
  sources: AreaSource[];
}
/**
 * This interface was referenced by `WinterWayContract`'s JSON-Schema
 * via the `definition` "ErrorResponse".
 */
export interface ErrorResponse {
  code:
    | "VALIDATION_ERROR"
    | "SIMULATION_NOT_ALLOWED"
    | "CONTEXT_CHANGED"
    | "RULES_NOT_PUBLISHABLE"
    | "ROUTE_UNAVAILABLE"
    | "TERRAIN_UNAVAILABLE"
    | "WEATHER_UNAVAILABLE"
    | "REPLAY_UNAVAILABLE"
    | "OUTSIDE_AREA"
    | "NO_ROAD_NEARBY"
    | "NO_ROUTE_FOUND"
    | "TRIP_LENGTH_UNSUPPORTED"
    | "AREA_UNAVAILABLE";
  message: string;
  field: string | null;
  allowed_values: unknown[] | null;
  correlation_id: Id;
}
