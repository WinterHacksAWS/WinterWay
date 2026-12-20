"""Build an area's files from the road extract and the terrain rows (AP-07).

    python -m scripts.build_area [--area himachal] [--keep-others]

Run in order, once the files are downloaded:

    python -m scripts.fetch_area --roads        # the two dated road files, checked against their MD5
    python -m scripts.area_roads                # the road, place and outline extract
    python -m scripts.fetch_area --terrain      # the terrain tiles near those roads
    python -m scripts.area_terrain              # height and horizon of every road piece (about an hour)
    python -m scripts.build_area                # data/areas/<version>/ and the browser copies

Writes data/areas/<version>/ (see backend/io/area_asset.py), pins it in data/areas/current.json and copies
places.json and coverage.json to frontend/public/areas/<version>/. Unless --keep-others is given, other
versions in those two folders are removed, so that only one finished version is kept and committed.
The same files always give the same version.
"""

import argparse
import gzip
import json
import shutil
from importlib.metadata import version as package_version
from pathlib import Path

from backend.domain.road_search import Graph, Locator
from backend.io.area_asset import BROWSER_FILES, DIRECTIONS, CellTerrain, current_area, write_area
from scripts.area_network import Outline, build_network, strongly_connected
from scripts.area_places import RoadIndex, cell_lines, coverage, forecast_points, middle, place_list
from scripts.area_roads import BUILD, SETTINGS, area_settings
from scripts.common import ROOT

AREAS = ROOT / "data" / "areas"
BROWSER = ROOT / "frontend" / "public" / "areas"
E7 = 10_000_000
MAX_TERRAIN_GAPS = 0.01  # A build with more road pieces than this without height is refused.


def to_cell(row: list | None) -> CellTerrain:
    if row is None:
        return CellTerrain(None, None, 0, 0, (None,) * DIRECTIONS, (False,) * DIRECTIONS)
    height, error, filling, editing, angles, patched = row
    return CellTerrain(height, error, filling, editing, tuple(angles), tuple(p == "1" for p in patched))


def check(name: str, passed: bool, detail: str) -> dict:
    return {"name": name, "passed": bool(passed), "detail": detail}


def assemble(
    root: Path, *, area_id: str, name: str, revision: int, ways: list, outline_rings: list, raw_places: list,
    terrain_rows, sources: list[dict], built_from: dict, settings: dict = SETTINGS, browser: Path | None = None,
    expected_km: float | None = None,
) -> tuple[str, dict]:
    """Make and write every file of one area version. `terrain_rows(positions)` gives a row or None for
    each cell middle (lon_e7, lat_e7). Returns the version and a report."""
    road, limits = settings["road"], settings["limits"]
    network, report = build_network(area_id, ways, outline_rings, road["classes"], road["cell_m"], limits["area_margin_m"])
    outline = Outline(outline_rings)
    lines = cell_lines(network)
    middles = [middle(line) for line in lines]
    positions = [(round(lon * E7), round(lat * E7)) for lon, lat in middles]
    rows = terrain_rows(positions)
    terrain = [to_cell(rows.get(p)) for p in positions]
    heights = [t.height_cm for t in terrain]
    lengths = network["cells"]["mm"]

    roads = RoadIndex(lines, sum(m[1] for m in middles) / len(middles))
    places, every_place = place_list(area_id, raw_places, outline, roads)
    points, point_report = forecast_points(
        area_id, middles, heights, lengths, every_place, settings["forecast"]["grid_deg"], limits["height_difference_m"],
    )
    shading = coverage(area_id, network, lines, outline)

    edges = {}
    for a, b, oneway in zip(network["cells"]["a"], network["cells"]["b"], network["cells"]["oneway"]):
        edges.setdefault(a, set()).add(b)
        edges.setdefault(b, set())
        if not oneway:
            edges[b].add(a)
    components = strongly_connected(edges)
    gaps = sum(1 for h in heights if h is None)
    inside = network["nodes"]["inside"]
    km = {}
    for a, b, mm, cls in zip(network["cells"]["a"], network["cells"]["b"], lengths, network["cells"]["cls"]):
        where = "inside" if inside[a] and inside[b] else "margin"
        key = f"{where}_{network['classes'][cls]}_km"
        km[key] = km.get(key, 0) + mm / 1e6
    km = {k: round(v, 1) for k, v in sorted(km.items())}
    inside_main = round(sum(v for k, v in km.items() if k.startswith("inside_") and "_link" not in k), 1)
    checks = [
        check("outline closed", True, f"{len(outline_rings)} ring(s), {sum(len(r) for r in outline_rings)} points"),
        check("one connected network", len(components) == 1, f"{len(components)} part(s) where every cut point reaches every other and back"),
        check("every road piece has a forecast point", len(points["cell_point"]) == len(lengths), f"{points['points'].__len__()} points"),
        check("every road piece has a terrain record", len(terrain) == len(lengths), f"{len(terrain)} records"),
        check("few terrain gaps", gaps <= MAX_TERRAIN_GAPS * len(lengths), f"{gaps} of {len(lengths)} road pieces have no height"),
        check("lengths are whole positive millimetres", all(type(v) is int and v > 0 for v in lengths), f"{sum(lengths) / 1e6:.1f} km in all"),
    ]
    if expected_km is not None:  # AT-06: within 5% of the plan's count, or the build stops for a reason to be found
        off = (inside_main - expected_km) / expected_km
        checks.append(check(
            "main roads inside the area as expected", abs(off) <= 0.05,
            f"{inside_main} km of trunk, primary, secondary and tertiary roads inside, not counting links; "
            f"about {expected_km:g} km expected ({off:+.1%})",
        ))
    report.update({"km": km, "inside_main_road_km": inside_main, "points": point_report, "terrain_gaps": gaps,
                   "places": len(places["places"]), "mask_rectangles": len(shading["mask"])})
    if not all(c["passed"] for c in checks):
        raise SystemExit(f"a build check failed: {[c for c in checks if not c['passed']]}")
    area_version = write_area(
        root, area_id=area_id, name=name, revision=revision, network=network, terrain=terrain, points=points,
        places=places, coverage=shading, sources=sources, checks=checks, built_from=built_from,
        settings={"limits": limits, "road": road, "forecast": settings["forecast"], "high_road_notice": settings["high_road_notice"]},
    )
    if browser is not None:
        target = browser / area_version
        target.mkdir(parents=True, exist_ok=True)
        for file in BROWSER_FILES:
            shutil.copyfile(root / area_version / file, target / file)
    return area_version, report


def tool_versions() -> dict:
    return {name: package_version(name) for name in ("osmium", "pyproj", "numpy", "scipy", "rasterio")}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--area", default="himachal")
    parser.add_argument("--keep-others", action="store_true")
    args = parser.parse_args()
    area = area_settings(args.area)
    from scripts.area_terrain import load_rows

    extract_bytes = gzip.decompress((BUILD / f"{args.area}-osm.json.gz").read_bytes())
    extract = json.loads(extract_bytes)
    terrain_sources = json.loads((BUILD / f"{args.area}-terrain-sources.json").read_text(encoding="utf-8"))
    import hashlib

    built_from = {
        "osm_files": extract["sources"],
        "osm_extract_sha256": hashlib.sha256(extract_bytes).hexdigest(),
        "outline_relation": extract["outline"]["relation"],
        "terrain_tiles": [{"tile": t["tile"], "files": t["files"]} for t in terrain_sources["tiles"]],
        "tools": tool_versions(),
    }
    sources = [{k: s[k] for k in ("name", "licence", "url")} | {"retrieved": "2026-12-20"} for s in area["sources"]]
    version, report = assemble(
        AREAS, area_id=args.area, name=area["name"], revision=area["revision"], ways=extract["ways"],
        outline_rings=extract["outline"]["rings"], raw_places=extract["places"],
        terrain_rows=lambda positions: load_rows(args.area, positions), sources=sources, built_from=built_from,
        browser=BROWSER, expected_km=area.get("expected_inside_main_road_km"),
    )
    if not args.keep_others:
        for folder in (AREAS, BROWSER):
            for other in folder.iterdir():
                if other.is_dir() and other.name != version and other.name.startswith(f"{args.area}-r"):
                    shutil.rmtree(other)
    area_data = current_area(AREAS, tuple(SETTINGS["road"]["classes"]))
    graph = Graph(area_data.network, SETTINGS["road"]["choice_speeds_kmh"])
    Locator(area_data.network, graph.connected)
    size = sum(p.stat().st_size for p in (AREAS / version).iterdir())
    print(json.dumps({"version": version, "bytes": size, **report}, indent=1))


if __name__ == "__main__":
    main()
