"""Versioned road geometry: its format, its identity and its loader.

A route version reads `<corridor>-r<revision>-<digest>`, for example
`shimla-narkanda-r1-0123456789ab`. The digest is the start of the SHA-256 of
route.json, byte for byte, so a version can be checked with any file-hash tool
and changed geometry can never keep its old name. See docs/route-versioning.md.

Nothing here needs GIS libraries, so it can run inside Lambda.
"""

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

from backend.domain.models import Route, RouteError, Segment

FORMAT = "ww.route.v1"
MANIFEST_FORMAT = "ww.route-manifest.v1"
MAPPING_FORMAT = "ww.weather-mapping.v1"
# Every section the contract knows. AREA_ROAD comes only from an area road (E6), never from route.json.
SECTIONS = ("CITY_APPROACH", "NH5", "AREA_ROAD")
STORED_SECTIONS = ("CITY_APPROACH", "NH5")
_E7 = 10_000_000


@dataclass(frozen=True)
class Sample:
    """A point on the road standing for `weight_mm` of its segment."""

    segment_id: str
    chainage_mm: int
    lon: float
    lat: float
    weight_mm: int


@dataclass(frozen=True)
class RouteAsset:
    version: str
    route: Route
    names: dict[str, str]  # waypoint ID -> display name
    sections: dict[str, str]  # segment ID -> CITY_APPROACH or NH5
    geometry: dict[str, tuple[tuple[float, float], ...]]  # segment ID -> (lon, lat) line
    samples: tuple[Sample, ...]
    manifest: dict
    places: dict[str, tuple[float, float]]  # waypoint ID -> (lon, lat) on the road
    midpoints: dict[str, tuple[float, float]]  # segment ID -> (lon, lat) halfway by road distance


@dataclass(frozen=True)
class WeatherMapping:
    """Which weather control point speaks for each segment."""

    version: str
    points: tuple[dict, ...]  # weather_point_id, lon, lat, in request order
    point_of: dict[str, str]  # segment ID -> weather point ID


def encode(content: dict) -> bytes:
    """Canonical bytes: sorted keys, no spaces, and no floats to round differently."""

    def refuse(value):
        if isinstance(value, float):
            raise TypeError("route content must use integers only")
        for child in value.values() if isinstance(value, dict) else value:
            if isinstance(child, (dict, list, tuple, float)):
                refuse(child)

    refuse(content)
    return json.dumps(content, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()


def version_of(data: bytes) -> str:
    """The version name that route.json bytes are entitled to."""
    content = json.loads(data)
    digest = hashlib.sha256(data).hexdigest()
    return f"{content['corridor_id']}-r{content['revision']}-{digest[:12]}"


def load_route(folder: Path) -> RouteAsset:
    """Load one version, refusing anything altered, incomplete or inconsistent."""
    try:
        return _load(folder)
    except RouteError:
        raise
    except (OSError, ValueError, KeyError, IndexError, TypeError) as error:
        detail = f"{type(error).__name__}: {error}"
        raise RouteError(f"{folder.name} is missing or damaged ({detail})") from error


def _load(folder: Path) -> RouteAsset:
    data = (folder / "route.json").read_bytes()
    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    version = version_of(data)
    if manifest["format"] != MANIFEST_FORMAT or manifest["route_version"] != version:
        raise RouteError(f"manifest does not describe {version}")
    if manifest["content_sha256"] != hashlib.sha256(data).hexdigest():
        raise RouteError("route.json does not match its recorded checksum")
    checks = manifest["checks"]
    if not checks or any(check["passed"] is not True for check in checks):
        raise RouteError(f"{version} has a failed or missing build check")
    content = json.loads(data)
    asset = _parse(content, version, manifest)
    _check_measurements(content, manifest["measurements"])
    return asset


def _check_measurements(content: dict, stated: dict) -> None:
    """The manifest describes the road; refuse one that describes another."""
    vertices = content["vertices"]
    towns = {
        w["waypoint_id"]: (vertices[w["vertex"]][2] / 1000, [c / _E7 for c in vertices[w["vertex"]][:2]], vertices[w["vertex"]][3])
        for w in content["waypoints"]
    }
    listed = {w["waypoint_id"]: (w["chainage_m"], w["road_lon_lat"], w["road_osm_node"]) for w in stated["waypoints"]}
    counts = (len(vertices), len(content["segments"]), len(content["samples"]), vertices[-1][2] / 1000)
    if listed != towns or counts != (
        stated["vertices"], stated["segments"], stated["samples"], stated["route_length_m"],
    ):
        raise RouteError("the manifest measurements do not match route.json")


def current_route(folder: Path) -> RouteAsset:
    """Load the version that current.json points at, with the manifest it pins."""
    try:
        pointer = json.loads((folder / "current.json").read_text(encoding="utf-8"))
        version, pin = pointer["route_version"], pointer["manifest_sha256"]
        manifest = (folder / version / "manifest.json").read_bytes()
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise RouteError(f"no pinned route can be read ({type(error).__name__})") from error
    if hashlib.sha256(manifest).hexdigest() != pin:
        raise RouteError(f"the {version} manifest is not the pinned one")
    return load_route(folder / version)


def load_mapping(folder: Path, asset: RouteAsset) -> WeatherMapping:
    """Load the weather mapping, which is versioned apart from the geometry."""
    try:
        return _load_mapping(folder, asset)
    except RouteError:
        raise
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        raise RouteError(f"weather mapping is missing or damaged ({type(error).__name__}: {error})") from error


def _load_mapping(folder: Path, asset: RouteAsset) -> WeatherMapping:
    data = (folder / "weather-mapping.json").read_bytes()
    content = json.loads(data)
    if content["format"] != MAPPING_FORMAT or content["route_version"] != asset.version:
        raise RouteError(f"weather mapping does not belong to {asset.version}")
    points = tuple(
        {"weather_point_id": p["weather_point_id"], "lon": p["lon_e7"] / _E7, "lat": p["lat_e7"] / _E7}
        for p in content["points"]
    )
    known = {p["weather_point_id"] for p in points}
    if set(content["segments"]) != set(asset.sections) or not set(content["segments"].values()) <= known:
        raise RouteError("weather mapping does not cover every segment")
    version = f"wm-{hashlib.sha256(data).hexdigest()[:12]}"
    return WeatherMapping(version, points, content["segments"])


def _parse(content: dict, version: str, manifest: dict) -> RouteAsset:
    if content["format"] != FORMAT:
        raise RouteError(f"unsupported route format {content['format']}")

    vertices = content["vertices"]  # [lon_e7, lat_e7, chainage_mm, osm_node_id]
    if any(len(v) != 4 for v in vertices):
        raise RouteError("a road point is incomplete")
    chainages = [v[2] for v in vertices]
    if chainages[0] != 0 or any(b <= a for a, b in zip(chainages, chainages[1:])):
        raise RouteError("chainage must start at zero and increase along the road")

    places = [v[:2] for v in vertices] + [s[2:4] for s in content["samples"]]
    if any(not (abs(lon) <= 180 * _E7 and abs(lat) <= 90 * _E7) for lon, lat in places):
        raise RouteError("a coordinate is not a longitude and latitude")

    segments, sections, geometry = [], {}, {}
    for s in content["segments"]:
        segment_id, first, last = s["segment_id"], s["first_vertex"], s["last_vertex"]
        if s["section"] not in STORED_SECTIONS:
            raise RouteError(f"unknown section {s['section']}")
        segments.append(Segment(segment_id, chainages[first], chainages[last]))
        sections[segment_id] = s["section"]
        geometry[segment_id] = tuple(
            (lon / _E7, lat / _E7) for lon, lat, *_ in vertices[first : last + 1]
        )
    if segments[0].start_mm != 0 or segments[-1].end_mm != chainages[-1]:
        raise RouteError("segments do not cover the whole route")

    samples = tuple(
        Sample(segment_id, chainage, lon / _E7, lat / _E7, weight)
        for segment_id, chainage, lon, lat, weight in content["samples"]
    )
    for segment in segments:
        own = [s for s in samples if s.segment_id == segment.segment_id]
        if sum(s.weight_mm for s in own) != segment.length_mm:
            raise RouteError(f"sample weights do not add up to {segment.segment_id}")
        if any(not segment.start_mm < s.chainage_mm < segment.end_mm for s in own):
            raise RouteError(f"a sample lies outside {segment.segment_id}")

    waypoints = {w["waypoint_id"]: chainages[w["vertex"]] for w in content["waypoints"]}
    return RouteAsset(
        version=version,
        route=Route(tuple(segments), waypoints),
        names={w["waypoint_id"]: w["name"] for w in content["waypoints"]},
        sections=sections,
        geometry=geometry,
        samples=samples,
        manifest=manifest,
        places={
            w["waypoint_id"]: tuple(c / _E7 for c in vertices[w["vertex"]][:2])
            for w in content["waypoints"]
        },
        midpoints={
            s["segment_id"]: _halfway(vertices[s["first_vertex"] : s["last_vertex"] + 1])
            for s in content["segments"]
        },
    )


def _halfway(line: list) -> tuple[float, float]:
    """The point at half the road distance, on the stored line between its two points."""
    middle = (line[0][2] + line[-1][2]) / 2
    for a, b in zip(line, line[1:]):
        if middle <= b[2]:
            share = (middle - a[2]) / (b[2] - a[2])
            return (a[0] + (b[0] - a[0]) * share) / _E7, (a[1] + (b[1] - a[1]) * share) / _E7
    return line[-1][0] / _E7, line[-1][1] / _E7
