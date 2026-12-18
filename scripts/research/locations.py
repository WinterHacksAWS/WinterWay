"""Where the research dataset is sampled, taken from the pinned route and terrain.

Weather points are WinterWay's own five. Each segment is represented by its
middle road sample (by chainage) and its stored road height. ERA5-Land cells are
the 0.1 degree cells containing those midpoints.
"""

import json

from backend.io.route_asset import current_route, load_mapping
from scripts.research.common import ROOT

ROUTES = ROOT / "data" / "route"
TERRAIN = ROOT / "data" / "terrain"
_E7 = 10_000_000


def _terrain() -> dict:
    pin = json.loads((TERRAIN / "current.json").read_text(encoding="utf-8"))
    return json.loads((TERRAIN / pin["terrain_version"] / "terrain.json").read_text(encoding="utf-8")), pin


def era5_land_cell(lat: float, lon: float) -> tuple[float, float]:
    """Centre of the 0.1 degree ERA5-Land cell holding a point."""
    return round(round(lat * 10) / 10, 1), round(round(lon * 10) / 10, 1)


def build() -> dict:
    asset = current_route(ROUTES)
    mapping = load_mapping(ROUTES / asset.version, asset)
    route = json.loads((ROUTES / asset.version / "route.json").read_text(encoding="utf-8"))
    segment_points = json.loads((ROUTES / asset.version / "weather-mapping.json").read_text(encoding="utf-8"))["segments"]
    terrain, terrain_pin = _terrain()
    if terrain["route_version"] != asset.version:
        raise SystemExit("terrain and route versions differ")

    points = [
        {"location_id": f"WP.{p['weather_point_id']}", "lat": p["lat"], "lon": p["lon"], "kind": "weather_point"}
        for p in mapping.points
    ]
    by_segment: dict[str, list] = {}
    for seg, chain, lon, lat, weight in route["samples"]:
        by_segment.setdefault(seg, []).append({"segment_id": seg, "chainage_mm": chain, "lat": lat / _E7, "lon": lon / _E7, "weight_mm": weight})
    segments, samples = [], []
    for seg, rows in by_segment.items():
        rows.sort(key=lambda r: r["chainage_mm"])
        mid = rows[len(rows) // 2]
        cell = era5_land_cell(mid["lat"], mid["lon"])
        segments.append({
            "location_id": f"SEG.{seg}",
            "segment_id": seg,
            "lat": round(mid["lat"], 6),
            "lon": round(mid["lon"], 6),
            "road_height_m": terrain["segment_height_cm"][seg] / 100,
            "height_reference": "EGM2008 geoid, Copernicus GLO-30 surface model (see terrain asset)",
            "weather_point": f"WP.{segment_points[seg]}",
            "era5_land_cell": f"EL.{cell[0]:.1f}N.{cell[1]:.1f}E",
            "kind": "segment_midpoint",
        })
        samples.extend({**r, "lat": round(r["lat"], 6), "lon": round(r["lon"], 6)} for r in rows)
    cells = sorted({s["era5_land_cell"] for s in segments})
    era5_land = [
        {"location_id": c, "lat": float(c.split(".", 1)[1].split("N")[0]), "lon": float(c.split("N.")[1].rstrip("E")), "kind": "era5_land_cell"}
        for c in cells
    ]
    return {
        "format": "ww.research-locations.v1",
        "route_version": asset.version,
        "terrain_version": terrain_pin["terrain_version"],
        "weather_points": points,
        "segments": segments,
        "era5_land_cells": era5_land,
        "samples": samples,
    }
