"""The stored terrain around the road: horizons and their quality (PRD 5.2).

Built offline by scripts/build_terrain.py from the Copernicus surface, so no
raster library is needed to read it. It records what is known and how weak it
is. It decides nothing: how to treat patched ground and tunnels is a policy of
the exposure rules.
"""

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

from backend.domain.shade import SegmentGeometry

from .route_asset import RouteAsset

FORMAT = "ww.terrain.v1"
SETTINGS = {"azimuth_step_deg": 5, "first_m": 30, "reach_m": 8000, "step_m": 10}
UNITS = {"height": "centimetres above the EGM2008 geoid", "angle": "hundredths of a degree", "error": "centimetres"}
DIRECTIONS = 360 // SETTINGS["azimuth_step_deg"]
NOT_FILLED = 2  # Copernicus filling-mask code of an original pixel.


class TerrainAssetError(ValueError):
    """The stored terrain is missing, damaged or does not belong to this road."""


@dataclass(frozen=True)
class TerrainSample:
    segment_id: str
    chainage_mm: int
    lon: float
    lat: float
    weight_mm: int
    height_m: float | None
    filling_code: int
    editing_code: int
    height_error_m: float | None  # None means no estimate, never zero.
    horizon_deg: tuple[float | None, ...]  # Clockwise from true north, every 5 degrees.
    patched_directions: tuple[bool, ...]  # The obstruction in that direction is on patched ground.

    @property
    def patched(self) -> bool:
        return self.filling_code != NOT_FILLED


@dataclass(frozen=True)
class Tunnel:
    from_mm: int
    to_mm: int
    name: str
    osm_way_id: int
    basis: str  # TAGGED, or NAME_ONLY where the map names a tunnel without tagging it.


@dataclass(frozen=True)
class TerrainAsset:
    version: str
    route_version: str
    samples: tuple[TerrainSample, ...]
    segment_height_m: dict[str, float | None]
    tunnels: tuple[Tunnel, ...]

    def of(self, segment_id: str) -> tuple[TerrainSample, ...]:
        return tuple(s for s in self.samples if s.segment_id == segment_id)


def segment_geometry(route: RouteAsset, terrain: TerrainAsset | None, segment_id: str) -> SegmentGeometry:
    """What the sun and shade calculation needs for one segment. Terrain may be unavailable."""
    road = [s for s in route.samples if s.segment_id == segment_id]
    return SegmentGeometry(
        points=route.geometry[segment_id],
        midpoint=route.midpoints[segment_id],
        samples=terrain.of(segment_id) if terrain else (),
        sample_count=len(road),
        tunnels=tuple((t.from_mm, t.to_mm) for t in terrain.tunnels) if terrain else (),
        terrain_version=terrain.version if terrain else None,
    )


def version_of(data: bytes) -> str:
    return f"terrain-{hashlib.sha256(data).hexdigest()[:12]}"


def current_terrain(root: Path, route: RouteAsset) -> TerrainAsset:
    """The terrain that current.json pins."""
    try:
        pointer = json.loads((root / "current.json").read_text(encoding="utf-8"))
        version, pin = pointer["terrain_version"], pointer["sha256"]
        data = (root / version / "terrain.json").read_bytes()
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise TerrainAssetError(f"no pinned terrain can be read ({type(error).__name__})") from error
    if hashlib.sha256(data).hexdigest() != pin or version_of(data) != version:
        raise TerrainAssetError(f"{version} is not the pinned terrain")
    return parse_terrain(data, route)


def parse_terrain(data: bytes, route: RouteAsset) -> TerrainAsset:
    try:
        return _parse(json.loads(data), version_of(data), route)
    except TerrainAssetError:
        raise
    except (AttributeError, IndexError, KeyError, TypeError, ValueError) as error:
        raise TerrainAssetError(f"terrain is damaged ({type(error).__name__}: {error})") from error


def _parse(content: dict, version: str, route: RouteAsset) -> TerrainAsset:
    if content["format"] != FORMAT or content["settings"] != SETTINGS:
        raise TerrainAssetError("unsupported terrain format or settings")
    if content["route_version"] != route.version:
        raise TerrainAssetError(f"terrain belongs to {content['route_version']}, not {route.version}")
    rows = content["samples"]
    if len(rows) != len(route.samples):
        raise TerrainAssetError("terrain does not cover every road sample")

    samples = []
    for row, road in zip(rows, route.samples):
        segment_id, chainage, height, filling, editing, error, angles, patched = row
        if (segment_id, chainage) != (road.segment_id, road.chainage_mm):
            raise TerrainAssetError("terrain samples do not match the road's samples")
        if len(angles) != DIRECTIONS or len(patched) != DIRECTIONS:
            raise TerrainAssetError("a horizon does not have every direction")
        if any(a is not None and (type(a) is not int or not -9000 <= a <= 9000) for a in angles):
            raise TerrainAssetError("a horizon angle is impossible")
        if any((mark == "?") != (angle is None) or mark not in "01?" for mark, angle in zip(patched, angles)):
            raise TerrainAssetError("direction flags do not match the horizon")
        samples.append(
            TerrainSample(
                segment_id, chainage, road.lon, road.lat, road.weight_mm, _scaled(height), filling, editing,
                _scaled(error), tuple(_scaled(a) for a in angles), tuple(mark == "1" for mark in patched),
            )
        )

    heights = {k: _scaled(v) for k, v in content["segment_height_cm"].items()}
    if set(heights) != {s.segment_id for s in route.route.segments}:
        raise TerrainAssetError("segment heights do not cover the road")
    tunnels = tuple(Tunnel(**t) for t in content["tunnels"])
    if any(not 0 <= t.from_mm < t.to_mm or t.basis not in ("TAGGED", "NAME_ONLY") for t in tunnels):
        raise TerrainAssetError("a tunnel stretch is not usable")
    return TerrainAsset(version, content["route_version"], tuple(samples), heights, tunnels)


def _scaled(value: int | None) -> float | None:
    return None if value is None else value / 100
