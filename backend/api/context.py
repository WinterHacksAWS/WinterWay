"""Build a LIVE or replay context from stored data only (PRD 6, 11.1).

Nothing here calls a provider. Every input is a pinned, checked file, and each
one's version is part of the context ID, so a result can never be matched to
different data.
"""

import copy
import hashlib
import json
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from functools import lru_cache
from pathlib import Path

from backend.domain.c1 import NOT_ASSESSED, SHADE_INPUTS, Ruleset, evaluate, load_rules, readings_at
from backend.domain.models import (
    EXPOSURE_NOT_ASSESSED_NOTICE,
    ENGINE_VERSION,
    SCHEMA_VERSION,
    AbsenceReason,
    Context,
    Provenance,
    WeatherFreshness,
)
from backend.domain.shade import ShadeConfig, solar_terrain
from backend.domain.timing import IST, iso_utc
from backend.io.open_meteo import REQUIRED, WeatherError, series
from backend.io.records import RecordsError, current_records
from backend.io.replay import current_replay
from backend.io.route_asset import RouteError, current_route, load_mapping
from backend.io.snapshot import current_snapshot, forecast_times
from backend.io.terrain_asset import TerrainAssetError, current_terrain, segment_geometry
from backend.resources import load_json, read_bytes

from .boundary import PUBLIC_MODES, ApiError
from .gates import public_not_assessed_allowed

# The rolling window offered to a user: PRD 6.1 had 48 hours, the owner asked for more days (E9). The model gives true
# hourly values for 120 hours after its run starts, so this stays inside them even for a run that is hours old.
LIVE_HORIZON = timedelta(hours=96)


@dataclass(frozen=True)
class Loaded:
    context: Context
    response: dict  # A ContextResponse.
    hours: tuple[datetime, ...]  # The source hours inside the offered window.
    heights: dict = field(default_factory=dict)  # Road height of each stretch in metres, or None


def packaged_rules() -> Ruleset:
    approved = load_json("config", "approved_rulesets.json")["approved_sha256"]
    return load_rules(read_bytes("config", "c1_ruleset.json"), tuple(approved))


def context_public(data: Path, mode: str, preset: str | None = None, rules: Ruleset | None = None) -> dict:
    """Serve GET /v1/context."""
    return load_public(data, mode, preset, rules).response


def load_public(data: Path, mode: str, preset: str | None = None, rules: Ruleset | None = None) -> Loaded:
    """The only way a request handler may get a context, for reading or assessing.

    Refuses until the rules are approved and, for a replay, the replay accepted.
    """
    if mode not in PUBLIC_MODES:
        raise ApiError(400, "VALIDATION_ERROR", "Unsupported mode.", "mode", PUBLIC_MODES)
    rules = rules or packaged_rules()
    if not rules.publishable:
        raise ApiError(503, "RULES_NOT_PUBLISHABLE", "No approved exposure rules are available.")
    if rules.exposure_assessment == NOT_ASSESSED and not public_not_assessed_allowed():
        # Owner condition: no public exposure-not-assessed release until a frontend
        # that shows the disclosure prominently is built and tested.
        raise ApiError(503, "RULES_NOT_PUBLISHABLE", "The exposure-not-assessed release is not open to the public yet.")
    if mode == "HISTORICAL_REPLAY" and _replay(data)[0]["status"] != "ACCEPTED":
        raise ApiError(503, "REPLAY_UNAVAILABLE", "No accepted replay is available.")
    return load_context(data, mode, rules, preset)


def load_context(data: Path, mode: str, rules: Ruleset, preset: str | None = None) -> Loaded:
    """The private path: any checked rules, and a candidate replay.

    A LIVE context comes without a request time; the boundary adds it.
    """
    live = mode == "LIVE"
    if live and preset is not None:
        raise ApiError(400, "SIMULATION_NOT_ALLOWED", "Replay presets cannot be used in LIVE.", "replay_preset_id")

    try:
        asset = current_route(data / "route")
        mapping = load_mapping(data / "route" / asset.version, asset)
    except RouteError as error:
        raise ApiError(503, "ROUTE_UNAVAILABLE", "The road data cannot be read.") from error
    try:
        terrain = current_terrain(data / "terrain", asset)
    except TerrainAssetError as error:
        raise ApiError(503, "TERRAIN_UNAVAILABLE", "The terrain data cannot be read.") from error
    try:
        evidence_version, records = current_records(data / "evidence", {s.segment_id for s in asset.route.segments})
    except RecordsError as error:
        # Never carry on without them: that could hide a closure. The contract has no code of its own.
        raise ApiError(503, "ROUTE_UNAVAILABLE", "The official road notices cannot be read.") from error

    if live:
        manifest, snapshot = _weather(current_snapshot, data / "live", "WEATHER_UNAVAILABLE")
        snapshot_name = manifest["snapshot_id"]
        fetched, run_started = forecast_times(manifest)
        start = fetched.replace(minute=0, second=0, microsecond=0)
        end, reference = fetched + LIVE_HORIZON, fetched
        wanted, unavailable = Provenance.REAL, "WEATHER_UNAVAILABLE"
    else:
        manifest, snapshot = _replay(data)
        snapshot_name = manifest["replay_id"]
        if preset not in (None, snapshot_name):
            raise ApiError(400, "VALIDATION_ERROR", "Unsupported replay.", "replay_preset_id", [snapshot_name])
        fetched = run_started = None
        start = reference = _instant(manifest["analysis_start_utc"])
        end = _instant(manifest["analysis_end_utc"])
        wanted, unavailable = Provenance.HISTORICAL, "REPLAY_UNAVAILABLE"

    # The stored weather must be for exactly the points this road is mapped to.
    if manifest["points"] != list(mapping.points):
        raise ApiError(503, unavailable, "The weather was not fetched for this road's points.")
    return _assemble(
        mode=mode, rules=rules, preset=preset, asset=asset, mapping=mapping, terrain=terrain,
        evidence_version=evidence_version, records=records, manifest=manifest, snapshot=snapshot,
        snapshot_name=snapshot_name, fetched=fetched, run_started=run_started, start=start, end=end,
        reference=reference, wanted=wanted, unavailable=unavailable,
    )


def _assemble(
    *, mode, rules, preset, asset, mapping, terrain, evidence_version, records, manifest, snapshot, snapshot_name,
    fetched, run_started, start, end, reference, wanted, unavailable, identity_extra=None,
) -> Loaded:
    """The shared part: weather hours, the context ID, the engine's Context and the ContextResponse.

    The stored road and an area road differ only in where their road, terrain and weather come from.
    """
    live = mode == "LIVE"

    weather = series(snapshot)
    hours = tuple(t for t in next(iter(weather.values())).times if start <= t <= end)
    usable = {
        name: {t for t in hours if all(point.instant(v, t).value is not None for v in REQUIRED)}
        for name, point in weather.items()
    }
    anywhere, everywhere = set().union(*usable.values()), set(hours).intersection(*usable.values())
    if not everywhere:
        raise ApiError(503, unavailable, "No hour has complete weather for the whole road.")

    shade_config = ShadeConfig()  # Tunnel policy undecided (D5).
    versions = {
        "route": asset.version,
        "mapping": mapping.version,
        "terrain": terrain.version,
        "ruleset": rules.version,
        "evidence": evidence_version,
        "snapshot": snapshot_name,
        "shade": shade_config.version,
    }
    # The whole weather manifest: run times, window and limitations change results too.
    described = hashlib.sha256(json.dumps(manifest, sort_keys=True).encode()).hexdigest()
    identity = json.dumps(
        {
            "weather_manifest": described,
            "schema": SCHEMA_VERSION, "engine": ENGINE_VERSION, "mode": mode, "preset": preset,
            "reference_time": iso_utc(reference), "versions": versions,
            **(identity_extra or {}),  # An area road adds its route key; the stored road adds nothing.
        },
        sort_keys=True, separators=(",", ":"),
    )
    context_id = f"ctx_{hashlib.sha256(identity.encode()).hexdigest()[:32]}"

    rows = {row["weather_point_id"]: row for row in snapshot["points"]}
    sources = {
        s.segment_id: _source_point(mapping.point_of[s.segment_id], rows, terrain.segment_height_m.get(s.segment_id))
        for s in asset.route.segments
    }
    geometry = {s.segment_id: segment_geometry(asset, terrain, s.segment_id) for s in asset.route.segments}

    @lru_cache(maxsize=8192)  # A kept context must not grow without limit.
    def sunlight(segment_id: str, passage: datetime) -> dict:
        return solar_terrain(geometry[segment_id], passage, shade_config)

    def place_evidence(segment, passage):
        # Copies, so that no response can change what a later one is given.
        return copy.deepcopy(
            {"source_point": sources[segment.segment_id], "solar_terrain": sunlight(segment.segment_id, passage)}
        )

    # Shade takes most of an assessment's time, and one answer tests up to about 30 trips. So it is worked out here
    # only for rules that use it; assess.py adds it to the traces of the chosen trip (PRD 8.6).
    uses_shade = not set(SHADE_INPUTS).isdisjoint(rules.required_inputs + rules.optional_inputs)

    def exposure(segment, passage):
        light = sunlight(segment.segment_id, passage) if uses_shade else None
        return evaluate(rules, readings_at(weather[mapping.point_of[segment.segment_id]], passage, light))

    cells = len({str(row["returned_lon_lat"]) for row in snapshot["points"]})
    limitations = list(manifest.get("limitations", ()))
    if not limitations and cells < len(rows):
        limitations.append(f"The {len(rows)} weather points fall in only {cells} model grid cells.")
    official = tuple(r for r in records if r.provenance is wanted)
    if not official:
        limitations.append("No road notice is on record for this road. Himachal Pradesh publishes no live feed of closures.")
    # What the rules leave out comes first: it limits every grade shown (PRD 7: LOW shows "source limitations").
    limitations = list(rules.limitations) + limitations

    context = Context(
        context_id=context_id,
        mode=mode,
        reference_time=reference,
        route=asset.route,
        exposure=exposure,
        coverage_start=min(anywhere),
        coverage_end=max(anywhere),
        weather_freshness=WeatherFreshness.FRESH if live else WeatherFreshness.HISTORICAL,
        provenance=wanted,
        ruleset_publishable=rules.publishable,
        versions=versions,
        records=official,
        replay_preset_id=preset,
        source_limitations=tuple(limitations),
        forecast_fetched=fetched,
        model_run_started=run_started,
        place_evidence=place_evidence,
        exposure_assessment=rules.exposure_assessment,
    )

    gaps = [f"GAP:{name}:{iso_utc(t)}" for name in rows for t in hours if t not in usable[name]]
    gaps += [f"NOT_PROVIDED:{variable}" for variable in snapshot["absent_optional"]]
    route = asset.route
    response = {
        "context_id": context_id,
        "schema_version": SCHEMA_VERSION,
        "engine_version": ENGINE_VERSION,
        "mode": mode,
        "reference_time_utc": iso_utc(reference),
        "route_version": asset.version,
        "terrain_version": terrain.version,
        "mapping_version": mapping.version,
        "ruleset_version": rules.version,
        "evidence_version": evidence_version,
        "snapshot_id": snapshot_name,
        "provider": snapshot["provider"],
        "model_id": snapshot["model_id"],
        "data_start_utc": iso_utc(min(everywhere)),
        "data_end_utc": iso_utc(max(everywhere)),
        "local_dates": sorted({t.astimezone(IST).date().isoformat() for t in anywhere}),
        "gap_flags": gaps,
        "waypoints": [
            {"waypoint_id": w, "name": asset.names[w], "chainage_m": chainage / 1000}
            for w, chainage in sorted(route.waypoints.items(), key=lambda item: item[1])
        ],
        "route_length_m": route.segments[-1].end_mm / 1000,
        "segments": [
            {
                "segment_id": s.segment_id,
                "section": asset.sections[s.segment_id],
                "geometry_coordinates_lon_lat": [list(p) for p in asset.geometry[s.segment_id]],
                "start_chainage_m": s.start_mm / 1000,
                "end_chainage_m": s.end_mm / 1000,
                "length_m": s.length_mm / 1000,
                "waypoint_boundaries": [w for w, c in route.waypoints.items() if c in (s.start_mm, s.end_mm)],
                "terrain_ref": terrain.version,
                "weather_point_id": mapping.point_of[s.segment_id],
            }
            for s in route.segments
        ],
        "weather_points": [
            {
                "weather_point_id": name,
                "requested_lon_lat": row["requested_lon_lat"],
                "returned_lon_lat": row["returned_lon_lat"],
                "returned_elevation_m": row["elevation_m"],
                "available": bool(usable[name]),
            }
            for name, row in rows.items()
        ],
        # No scheduled ingestion has run, so there is no health to report.
        "live_pipeline_health": {
            "status": "UNAVAILABLE",
            **dict.fromkeys((
                "last_attempt_utc", "last_attempt_status", "last_successful_ingestion_utc", "source_issue_utc",
                "model_id", "coverage_start_utc", "coverage_end_utc", "snapshot_id", "updated_at", "correlation_id",
            )),
        },
        "historical_manifest": None if live else {
            "manifest_id": manifest["replay_id"],
            "model_id": manifest["model_id"],
            "period_start_utc": manifest["analysis_start_utc"],
            "period_end_utc": manifest["analysis_end_utc"],
            "retrieved_utc": manifest["retrieved_utc"],
            "checksum_sha256": manifest["payload_sha256"],
        },
        "simulation_preset_id": None,
        "capabilities": {"matrix": rules.exposure_assessment != NOT_ASSESSED, "outlook": False},
        "exposure_assessment": rules.exposure_assessment,
        "exposure_notice": EXPOSURE_NOT_ASSESSED_NOTICE if rules.exposure_assessment == NOT_ASSESSED else None,
    }
    return Loaded(context, response, hours, {s: terrain.segment_height_m.get(s) for s in sources})


def _source_point(point_id: str, rows: dict, road_height: float | None) -> dict:
    row = rows[point_id]
    out = {
        "weather_point_id": point_id,
        "grid_lon_lat": row["returned_lon_lat"],
        "provider_height_m": row["elevation_m"],
        "road_height_m": road_height,
        "absent_values": [],
    }
    if road_height is None:
        out["absent_values"] = [
            {
                "field": "road_height_m",
                "reason": AbsenceReason.TERRAIN_SAMPLES_INVALID.value,
                "detail": "The terrain model has no usable height along this segment.",
            }
        ]
    else:
        out["height_difference_m"] = round(road_height - row["elevation_m"], 1)
    return out


def _weather(load, root: Path, code: str) -> tuple[dict, dict]:
    try:
        return load(root)
    except WeatherError as error:
        raise ApiError(503, code, "No usable stored weather is available.") from error


def _replay(data: Path) -> tuple[dict, dict]:
    return _weather(current_replay, data / "replay", "REPLAY_UNAVAILABLE")


def _instant(text: str) -> datetime:
    return datetime.fromisoformat(text.replace("Z", "+00:00")).astimezone(UTC)
