"""Trips between any two places of a supported area (E6): finding the road and its context.

POST /v1/routes finds one or two roads; POST /v1/context gives the context of one road by its key; and
POST /v1/assess with a route_key assesses a trip on it with today's engine. Area trips are LIVE only.
All of it stays behind the any_route_public gate. Area data and the area forecast are read only when a
request needs them, so the Shimla-Narkanda trip is as fast as before, and still works if they fail.

No chosen position, place name or route key is written to a log.
"""

import hashlib
import json
from collections import OrderedDict
from functools import lru_cache
from pathlib import Path
from threading import Lock

from backend.domain.models import Provenance
from backend.io import area_snapshot
from backend.io.area_asset import AreaAssetError
from backend.io.area_route import AreaIndex, AreaRouteError, built_as_configured, find_routes, from_key, load_index, trip_road, unavailable
from backend.io.open_meteo import WeatherError
from backend.io.records import RecordsError, area_records, current_records
from backend.io.snapshot import forecast_times
from backend.domain.models import SCHEMA_VERSION

from .boundary import PUBLIC_MODES, ApiError
from .context import LIVE_HORIZON, Loaded, _assemble, packaged_rules
from .contract import validator
from .gates import any_route_allowed, public_not_assessed_allowed

AREAS = "areas"
KEPT_CONTEXTS = 8  # AP-12: at most 8 area contexts in memory
_ROUTES = validator("RoutesRequest")
_AREA_CONTEXT = validator("AreaContextRequest")
_lock = Lock()
_loading = Lock()
_contexts: OrderedDict = OrderedDict()


def refused(error: AreaRouteError) -> ApiError:
    return ApiError(error.status, error.code, error.message, error.field, error.allowed)


@lru_cache(maxsize=2)
def _index(root: str, pin: str) -> AreaIndex:
    return load_index(Path(root))


def area_index(data: Path) -> AreaIndex:
    """The active area, loaded once per version. Missing or damaged data is AREA_UNAVAILABLE."""
    root = data / AREAS
    try:
        pin = json.loads((root / "current.json").read_text(encoding="utf-8"))["manifest_sha256"]
        with _loading:  # Two first searches at once must not both load it: each would take twice as long.
            return _index(str(root), pin)
    except (OSError, ValueError, KeyError, TypeError, AreaAssetError) as error:
        raise refused(unavailable()) from error


def capability(manifest: dict) -> dict:
    """capabilities.any_route: which area, its version, where the website finds its places, and its limits."""
    version = manifest["area_version"]
    limits = manifest["settings"]["limits"]
    return {
        "area_id": manifest["area_id"],
        "area_name": manifest["name"],
        "area_version": version,
        "places_path": f"/areas/{version}/places.json",
        "coverage_path": f"/areas/{version}/coverage.json",
        "bounds_lon_lat": [v / 10_000_000 for v in manifest["bounds_e7"]],
        "limits": {k: limits[k] for k in (
            "min_trip_m", "max_trip_m", "note_road_distance_m", "max_road_distance_m", "stored_town_radius_m",
            "high_road_m", "return_differs_m", "return_offset_m", "height_difference_m",
        )},
        "sources": [{k: s.get(k) for k in ("name", "licence", "url", "retrieved")} for s in manifest["sources"]],
    }


def light_capability(data: Path, gated: bool = True) -> dict | None:
    """For GET /v1/context: only the pinned manifest is read, never the whole area. None if unusable.

    `gated=False` only for the preview on the developer's computer (scripts/local_api.py), as for the exposure gate.
    """
    if gated and not any_route_allowed():
        return None
    root = data / AREAS
    try:
        pointer = json.loads((root / "current.json").read_text(encoding="utf-8"))
        raw = (root / pointer["area_version"] / "manifest.json").read_bytes()
        if hashlib.sha256(raw).hexdigest() != pointer["manifest_sha256"]:
            return None
        manifest = json.loads(raw)
        # Not offered when the server would refuse it (review AP-21): the website never shows pickers that fail.
        return capability(manifest) if built_as_configured(manifest) else None
    except (OSError, ValueError, KeyError, TypeError):
        return None


def _validated(request: object, schema) -> dict:
    from .boundary import parse_errors

    parse_errors(request, schema)
    return request


def _open(mode: str, rules=None, gated: bool = True):
    """The checks every area operation makes first, in this order. `gated=False`: the local preview only."""
    if gated and not any_route_allowed():
        raise refused(unavailable())
    if mode == "HISTORICAL_REPLAY":
        raise ApiError(503, "REPLAY_UNAVAILABLE", "Trips on other roads use the live forecast only.", "mode")
    if mode not in PUBLIC_MODES:
        raise ApiError(400, "VALIDATION_ERROR", "Unsupported mode.", "mode", PUBLIC_MODES)
    rules = rules or packaged_rules()
    if not rules.publishable:
        raise ApiError(503, "RULES_NOT_PUBLISHABLE", "No approved exposure rules are available.")
    if gated and rules.exposure_assessment == "EXPOSURE_NOT_ASSESSED" and not public_not_assessed_allowed():
        raise ApiError(503, "RULES_NOT_PUBLISHABLE", "The exposure-not-assessed release is not open to the public yet.")
    return rules


def routes_public(data: Path, request: object, gated: bool = True) -> dict:
    """Serve POST /v1/routes."""
    request = _validated(request, _ROUTES)
    _open(request["mode"], gated=gated)
    index = area_index(data)
    try:
        found = find_routes(
            index, (request["origin"]["lon"], request["origin"]["lat"]),
            (request["destination"]["lon"], request["destination"]["lat"]),
        )
    except AreaRouteError as error:
        raise refused(error) from None
    return {"schema_version": SCHEMA_VERSION, **found}


def area_context_public(data: Path, request: object, gated: bool = True) -> Loaded:
    """Serve POST /v1/context."""
    request = _validated(request, _AREA_CONTEXT)
    return load_area_public(data, request["mode"], request["route_key"], gated=gated)


def load_area_public(data: Path, mode: str, route_key: str, rules=None, gated: bool = True) -> Loaded:
    """The only way a request handler may get an area context, for reading or assessing."""
    rules = _open(mode, rules, gated)
    return load_area_context(data, route_key, rules)


def _pin(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except OSError:
        return ""


def load_area_context(data: Path, route_key: str, rules) -> Loaded:
    """An area road's context, kept for the next request while nothing it was made from changes."""
    index = area_index(data)
    forecast_root = data / area_snapshot.FOLDER / index.area.area_id
    key = (str(data), route_key, index.area.version, _pin(forecast_root / "current.json"),
           _pin(data / "evidence" / "current.json"), rules.sha256, rules.publishable)
    # By the rules' content, not the object: packaged_rules() makes a new one for every request (AP-21).
    with _lock:
        if key in _contexts:
            _contexts.move_to_end(key)
            return _contexts[key]
    loaded = _build(data, index, route_key, rules, forecast_root)
    with _lock:
        _contexts[key] = loaded
        while len(_contexts) > KEPT_CONTEXTS:
            _contexts.popitem(last=False)
    return loaded


def _build(data: Path, index: AreaIndex, route_key: str, rules, forecast_root: Path) -> Loaded:
    try:
        path, choice = from_key(index, route_key)
    except AreaRouteError as error:
        raise refused(error) from None
    road = trip_road(index, path, choice)
    asset, mapping, terrain = road.asset, road.mapping, road.terrain
    try:
        evidence_version, stored = current_records(data / "evidence", _stored_segments(data))
        records = area_records(data / "evidence", evidence_version, stored, index.area, path, asset)
    except RecordsError as error:
        # Never carry on without them: that could hide a closure.
        raise ApiError(503, "ROUTE_UNAVAILABLE", "The official road notices cannot be read.") from error
    try:
        manifest, snapshot = area_snapshot.current(forecast_root)
        if manifest["area_version"] != index.area.version:
            raise WeatherError("OTHER_AREA_VERSION", "the area forecast is for other road data")
        ids = [p["weather_point_id"] for p in mapping.points]
        snapshot = area_snapshot.subset(snapshot, ids)
        wanted_points = {p["weather_point_id"]: p for p in manifest["points"]}
        if [wanted_points.get(i) for i in ids] != list(mapping.points):
            raise WeatherError("WRONG_POINTS", "the area forecast was not fetched for these points")
    except WeatherError as error:
        raise ApiError(503, "WEATHER_UNAVAILABLE", "No usable stored weather is available.") from error
    fetched, run_started = forecast_times(manifest)
    loaded = _assemble(
        mode="LIVE", rules=rules, preset=None, asset=asset, mapping=mapping, terrain=terrain,
        evidence_version=evidence_version, records=records, manifest=manifest, snapshot=snapshot,
        snapshot_name=manifest["snapshot_id"], fetched=fetched, run_started=run_started,
        start=fetched.replace(minute=0, second=0, microsecond=0), end=fetched + LIVE_HORIZON, reference=fetched,
        wanted=Provenance.REAL, unavailable="WEATHER_UNAVAILABLE", identity_extra={"route_key": route_key},
    )
    response = loaded.response
    for segment in response["segments"]:
        segment["road_label"] = road.labels[segment["segment_id"]]
        segment["tunnel_m"] = road.tunnel_m[segment["segment_id"]]
    for point in response["weather_points"]:
        point["name"] = road.point_names.get(point["weather_point_id"]) or point["weather_point_id"]
    from backend.io.area_route import facts

    response["route_summary"] = {
        "area_id": index.area.area_id, "area_version": index.area.version,
        "origin_name": road.origin_name, "destination_name": road.destination_name,
        "facts": facts(index, path, choice),
    }
    response["capabilities"] = {**response["capabilities"], "any_route": capability(index.area.manifest)}
    return loaded


@lru_cache(maxsize=4)
def _stored_segment_ids(root: str, pin: str) -> frozenset[str]:
    from backend.io.route_asset import current_route

    return frozenset(s.segment_id for s in current_route(Path(root)).route.segments)


def _stored_segments(data: Path) -> set[str]:
    """The stored road's stretch IDs, against which every notice is checked as before."""
    return set(_stored_segment_ids(str(data / "route"), _pin(data / "route" / "current.json")))
