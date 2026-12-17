"""Assign every road segment to a weather control point: python -m scripts.build_mapping

Each segment uses the control point nearest to its midpoint along the road,
by WGS84 geodesic distance. Exact ties go to the first ID alphabetically.
"""

import json
from collections import Counter

from pyproj import Geod

from backend.io.route_asset import MAPPING_FORMAT, current_route, encode, load_mapping
from scripts.common import CORRIDOR, ROUTES

WGS84 = Geod(ellps="WGS84")


def midpoint(line) -> tuple[float, float]:
    """The point halfway along a segment's road line."""
    steps = [WGS84.inv(*a, *b)[2] for a, b in zip(line, line[1:])]
    remaining = sum(steps) / 2
    for (a, b), step in zip(zip(line, line[1:]), steps):
        if remaining <= step:
            share = remaining / step
            return a[0] + (b[0] - a[0]) * share, a[1] + (b[1] - a[1]) * share
        remaining -= step
    return line[-1]


def main() -> None:
    asset = current_route(ROUTES)
    road = {w["waypoint_id"]: w["road_lon_lat"] for w in asset.manifest["measurements"]["waypoints"]}
    points = {name: road[name] for name in CORRIDOR["weather_points"]}
    nearest = {}
    for segment in asset.route.segments:
        middle = midpoint(asset.geometry[segment.segment_id])
        nearest[segment.segment_id] = min(
            points, key=lambda name: (WGS84.inv(*middle, *points[name])[2], name)
        )
    data = encode(
        {
            "format": MAPPING_FORMAT,
            "route_version": asset.version,
            "points": [
                {"weather_point_id": n, "lon_e7": round(lon * 1e7), "lat_e7": round(lat * 1e7)}
                for n, (lon, lat) in points.items()
            ],
            "segments": nearest,
        }
    )
    (ROUTES / asset.version / "weather-mapping.json").write_bytes(data)
    mapping = load_mapping(ROUTES / asset.version, asset)
    metres = Counter()
    for segment in asset.route.segments:
        metres[mapping.point_of[segment.segment_id]] += segment.length_mm / 1000
    print(mapping.version, json.dumps({k: round(v) for k, v in metres.items()}))


if __name__ == "__main__":
    main()
