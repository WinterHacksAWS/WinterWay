"""Places, passes, forecast points and the covered squares of an area (AP-06).

Places: towns, villages and passes with every spelling the map gives (name, name:en, name:hi, alt_name,
old_name), their kind, position and distance to the nearest road, and the nearest town where a name is
used more than once.

Forecast points: one per 0.1 degree square holding a road, placed on the road at the middle height of
the road in that square. Each road piece records its nearest point; the point ID settles a tie, as on
the stored road.
"""

import math
from collections import defaultdict

import numpy as np
from scipy.spatial import cKDTree

from scripts.area_network import E7, WGS84, Outline, geodesic_m

TOWN_KINDS = ("city", "town")
PLACE_KINDS = ("city", "town", "village")
NAME_KEYS = ("name", "name:en", "name:hi", "alt_name", "old_name")
PASS_ROAD_M = 500  # A pass farther from a road than this is not on one.
COVERAGE_E7 = 200_000  # 0.02 degree squares for shading the map.
from backend.io.area_asset import PLACE_COLUMNS  # noqa: E402  (one list, read by the loader too)


def cell_lines(network: dict) -> list[list[tuple[int, int]]]:
    nodes, cells = network["nodes"], network["cells"]
    lines = []
    for a, b, shape in zip(cells["a"], cells["b"], cells["shape"]):
        inner = [(shape[i], shape[i + 1]) for i in range(0, len(shape), 3)]
        lines.append([(nodes["lon"][a], nodes["lat"][a]), *inner, (nodes["lon"][b], nodes["lat"][b])])
    return lines


def middle(line: list[tuple[int, int]]) -> tuple[float, float]:
    """The point halfway along a line by geodesic distance, as (lon, lat) in degrees."""
    steps = geodesic_m(line)
    remaining = sum(steps) / 2
    for (a, b), step in zip(zip(line, line[1:]), steps):
        if remaining <= step and step > 0:
            share = remaining / step
            return (a[0] + (b[0] - a[0]) * share) / E7, (a[1] + (b[1] - a[1]) * share) / E7
        remaining -= step
    return line[-1][0] / E7, line[-1][1] / E7


class RoadIndex:
    """Distance from any position to the nearest road line, within about 13 m."""

    def __init__(self, lines: list, lat0_deg: float):
        self.scale = math.cos(math.radians(lat0_deg))
        points = []
        for line in lines:
            for a, b in zip(line, line[1:]):
                length = math.hypot((b[0] - a[0]) * self.scale, b[1] - a[1]) / E7 * 111_000
                steps = max(1, math.ceil(length / 25))
                for k in range(steps):
                    points.append((a[0] + (b[0] - a[0]) * k / steps, a[1] + (b[1] - a[1]) * k / steps))
            points.append(line[-1])
        self.points = np.array(points, dtype=float) / E7
        self.tree = cKDTree(self._metric(self.points))

    def _metric(self, lonlat: np.ndarray) -> np.ndarray:
        return np.column_stack((lonlat[:, 0] * 111_320 * self.scale, lonlat[:, 1] * 110_574))

    def distance_m(self, lon: np.ndarray, lat: np.ndarray) -> np.ndarray:
        distance, _ = self.tree.query(self._metric(np.column_stack((lon, lat))))
        return distance


def spellings(tags: dict) -> list[str]:
    found = []
    for key in NAME_KEYS:
        for value in tags.get(key, "").split(";"):
            value = " ".join(value.split())
            if value and value not in found:
                found.append(value)
    return found


def display_name(tags: dict) -> str:
    return " ".join((tags.get("name:en") or tags["name"]).split())


def kind_of(tags: dict) -> str | None:
    if tags.get("mountain_pass") == "yes" or tags.get("natural") == "saddle":
        return "pass"
    return tags.get("place") if tags.get("place") in PLACE_KINDS else None


def place_list(area_id: str, raw_places: list, outline: Outline, roads: RoadIndex) -> tuple[dict, list[dict]]:
    """places.json content, and every named place of the files (for naming forecast points)."""
    every = []
    for node_id, tags, lon_e7, lat_e7 in raw_places:
        kind = kind_of(tags)
        if kind and tags.get("name"):
            every.append({"node": node_id, "tags": tags, "kind": kind, "lon_e7": lon_e7, "lat_e7": lat_e7})
    if not every:
        return {"format": "ww.area-places.v1", "area_id": area_id, "columns": list(PLACE_COLUMNS), "places": []}, []
    lon = np.array([p["lon_e7"] for p in every], dtype=float) / E7
    lat = np.array([p["lat_e7"] for p in every], dtype=float) / E7
    inside = outline.inside(lon, lat)
    road_m = roads.distance_m(lon, lat)
    chosen = []
    for place, is_inside, distance in zip(every, inside, road_m):
        place["road_m"] = int(round(float(distance)))
        if place["kind"] == "pass" and distance <= PASS_ROAD_M or place["kind"] != "pass" and is_inside:
            chosen.append(place)
    towns = [p for p in every if p["kind"] in TOWN_KINDS]
    town_tree = cKDTree(roads._metric(np.array([(p["lon_e7"], p["lat_e7"]) for p in towns], dtype=float) / E7)) if towns else None
    count = defaultdict(int)
    for place in chosen:
        count[display_name(place["tags"]).casefold()] += 1
    rows = []
    for place in sorted(chosen, key=lambda p: p["node"]):
        name = display_name(place["tags"])
        near = None
        if count[name.casefold()] > 1 and town_tree is not None:
            here = roads._metric(np.array([[place["lon_e7"] / E7, place["lat_e7"] / E7]]))
            _, order = town_tree.query(here, k=min(3, len(towns)))
            for i in np.atleast_1d(order[0]):
                town = towns[int(i)]
                if town["node"] != place["node"]:
                    near = display_name(town["tags"])
                    break
        others = [s for s in spellings(place["tags"]) if s != name]
        rows.append([f"n{place['node']}", name, place["kind"], place["lon_e7"], place["lat_e7"], place["road_m"], near, others])
    content = {"format": "ww.area-places.v1", "area_id": area_id, "columns": list(PLACE_COLUMNS), "places": rows}
    return content, every


def point_id(square: tuple[int, int]) -> str:
    x, y = square
    return f"N{y / 10:04.1f}E{x / 10:05.1f}"


def forecast_points(
    area_id: str, middles: list[tuple[float, float]], heights_cm: list[int | None], lengths_mm: list[int],
    every_place: list[dict], grid_deg: float, difference_m: int,
) -> tuple[dict, dict]:
    """points.json content and a report of how far the road is above or below its point."""
    per = round(1 / grid_deg)
    squares = defaultdict(list)
    for cell, (lon, lat) in enumerate(middles):
        squares[(math.floor(lon * per), math.floor(lat * per))].append(cell)
    points = []
    named = [p for p in every_place if p["kind"] in PLACE_KINDS]
    name_tree = cKDTree(np.array([(p["lon_e7"] / E7 * math.cos(math.radians(p["lat_e7"] / E7)), p["lat_e7"] / E7) for p in named])) if named else None
    for square in sorted(squares, key=point_id):
        cells = squares[square]
        known = sorted((heights_cm[c], c) for c in cells if heights_cm[c] is not None)
        if known:
            median = known[(len(known) - 1) // 2][0]
            cell = min(known, key=lambda hc: (abs(hc[0] - median), hc[1]))[1]
        else:
            cell = min(cells)
        lon, lat = middles[cell]
        name = None
        if name_tree is not None:
            _, i = name_tree.query([lon * math.cos(math.radians(lat)), lat])
            name = "Near " + display_name(named[int(i)]["tags"])
        points.append({
            "weather_point_id": point_id(square), "lon_e7": round(lon * E7), "lat_e7": round(lat * E7),
            "height_cm": heights_cm[cell], "name": name, "cell": cell,
        })
    # Each road piece takes the nearest point to its middle; the point ID settles a tie.
    lat0 = sum(m[1] for m in middles) / len(middles)
    scale = math.cos(math.radians(lat0))
    tree = cKDTree(np.array([(p["lon_e7"] / E7 * scale * 111_320, p["lat_e7"] / E7 * 110_574) for p in points]))
    here = np.array([(lon * scale * 111_320, lat * 110_574) for lon, lat in middles])
    distance, nearest = tree.query(here, k=min(2, len(points)))
    distance, nearest = np.atleast_2d(distance), np.atleast_2d(nearest)
    if distance.shape[0] != len(middles):
        distance, nearest = distance.T, nearest.T
    cell_point = []
    for cell in range(len(middles)):
        options = [(distance[cell][k], points[int(nearest[cell][k])]["weather_point_id"], int(nearest[cell][k])) for k in range(distance.shape[1])]
        best = min(options)
        ties = [o for o in options if abs(o[0] - best[0]) < 1e-6]
        cell_point.append(min(ties, key=lambda o: o[1])[2])
    over = defaultdict(int)
    for cell, index in enumerate(cell_point):
        here_cm, there_cm = heights_cm[cell], points[index]["height_cm"]
        if here_cm is None or there_cm is None:
            over["unknown"] += lengths_mm[cell]
        elif abs(here_cm - there_cm) > difference_m * 100:
            over["above" if here_cm > there_cm else "below"] += lengths_mm[cell]
    report = {
        "points": len(points), "road_km": round(sum(lengths_mm) / 1e6, 1),
        "km_over_difference_above": round(over["above"] / 1e6, 1),
        "km_over_difference_below": round(over["below"] / 1e6, 1),
        "km_height_unknown": round(over["unknown"] / 1e6, 1),
    }
    content = {"format": "ww.area-points.v1", "area_id": area_id, "grid_deg_e7": round(grid_deg * E7), "points": points, "cell_point": cell_point}
    return content, report


def coverage(area_id: str, network: dict, lines: list, outline: Outline) -> dict:
    """The squares near the area's roads, and rectangles covering everything else in its box, for shading.

    Made from the roads inside the area, not from the state border (AR-05).
    """
    inside = network["nodes"]["inside"]
    covered = set()
    for cell, line in enumerate(lines):
        if not (inside[network["cells"]["a"][cell]] or inside[network["cells"]["b"][cell]]):
            continue
        for a, b in zip(line, line[1:]):
            steps = max(1, math.ceil(max(abs(b[0] - a[0]), abs(b[1] - a[1])) / (COVERAGE_E7 / 4)))
            for k in range(steps + 1):
                x = a[0] + (b[0] - a[0]) * k // steps
                y = a[1] + (b[1] - a[1]) * k // steps
                covered.add((x // COVERAGE_E7, y // COVERAGE_E7))
    grown = {(x + dx, y + dy) for x, y in covered for dx in (-1, 0, 1) for dy in (-1, 0, 1)}
    west, south, east, north = outline.bounds
    x0, y0 = west // COVERAGE_E7 - 3, south // COVERAGE_E7 - 3
    x1, y1 = east // COVERAGE_E7 + 3, north // COVERAGE_E7 + 3
    runs = []
    for y in range(y0, y1 + 1):
        x = x0
        while x <= x1:
            if (x, y) in grown:
                x += 1
                continue
            start = x
            while x <= x1 and (x, y) not in grown:
                x += 1
            runs.append([start, x - 1, y])
    # Join identical runs of neighbouring rows into taller rectangles.
    open_runs, rectangles = {}, []
    for start, end, y in runs:
        key = (start, end)
        if key in open_runs and open_runs[key][3] == y - 1:
            open_runs[key][3] = y
        else:
            if key in open_runs:
                rectangles.append(open_runs[key])
            open_runs[key] = [start, y, end, y]
    rectangles += open_runs.values()
    mask = sorted([r[0] * COVERAGE_E7, r[1] * COVERAGE_E7, (r[2] + 1) * COVERAGE_E7, (r[3] + 1) * COVERAGE_E7] for r in rectangles)
    return {
        "format": "ww.area-coverage.v1", "area_id": area_id, "grid_e7": COVERAGE_E7,
        "bounds_e7": [x0 * COVERAGE_E7, y0 * COVERAGE_E7, (x1 + 1) * COVERAGE_E7, (y1 + 1) * COVERAGE_E7],
        "covered_squares": len(grown), "mask": mask,
    }


def points_report(area) -> str:
    """docs/evidence/area-<id>-points.md: how far road pieces are above or below their forecast point (AP-06)."""
    network, limit_cm = area.network, area.manifest["settings"]["limits"]["height_difference_m"] * 100
    per_point = defaultdict(lambda: {"km": 0.0, "above": 0.0, "below": 0.0, "unknown": 0.0, "worst_m": 0})
    for cell in range(network.cells):
        point = area.points[area.cell_point[cell]]
        row = per_point[point["weather_point_id"]]
        km = network.length_mm[cell] / 1e6
        row["km"] += km
        here, there = area.terrain(cell).height_cm, point["height_cm"]
        if here is None or there is None:
            row["unknown"] += km
            continue
        difference = here - there
        row["worst_m"] = max(row["worst_m"], abs(difference) // 100)
        if abs(difference) > limit_cm:
            row["above" if difference > 0 else "below"] += km
    total = {k: sum(r[k] for r in per_point.values()) for k in ("km", "above", "below", "unknown")}
    names = {p["weather_point_id"]: p["name"] for p in area.points}
    heights = {p["weather_point_id"]: p["height_cm"] for p in area.points}
    worst = sorted(per_point.items(), key=lambda item: (-(item[1]["above"] + item[1]["below"]), item[0]))[:20]
    lines = [
        f"# Forecast points of {area.name}: road above or below its point (AP-06)",
        "",
        f"Area version `{area.version}`, made by `python -m scripts.area_places --report`. One forecast point per 0.1 degree",
        "square with a main road, on the road at the middle height of the road in that square. Each road piece uses the",
        "nearest point to its middle. The forecast is for the point's height; a road piece far above or below it may be",
        f"colder or warmer than the forecast says. The site mentions it where a stretch is more than {limit_cm // 100} m from its point.",
        "",
        f"- {len(area.points)} points for {total['km']:,.1f} km of road (inside the area and in its 30 km margin).",
        f"- {total['above']:,.1f} km ({total['above'] / total['km']:.1%}) is more than {limit_cm // 100} m above its point,"
        f" {total['below']:,.1f} km ({total['below'] / total['km']:.1%}) more than {limit_cm // 100} m below.",
        f"- {total['unknown']:,.1f} km has no height.",
        "",
        f"## The 20 points with the most road more than {limit_cm // 100} m from them",
        "",
        "| Point | Name | Point height m | Road km | Above km | Below km | Largest difference m |",
        "|---|---|---|---|---|---|---|",
    ]
    for point_id_, row in worst:
        height = heights[point_id_]
        lines.append(
            f"| {point_id_} | {names[point_id_] or ''} | {'' if height is None else round(height / 100)} | {row['km']:.1f} | "
            f"{row['above']:.1f} | {row['below']:.1f} | {row['worst_m']} |"
        )
    return "\n".join(lines) + "\n"


def main() -> None:
    import argparse

    from backend.io.area_asset import current_area, load_settings
    from scripts.common import ROOT

    parser = argparse.ArgumentParser(description="Write the forecast point report of the built area.")
    parser.add_argument("--report", action="store_true", required=True)
    parser.parse_args()
    area = current_area(ROOT / "data" / "areas", tuple(load_settings()["road"]["classes"]))
    out = ROOT / "docs" / "evidence" / f"area-{area.area_id}-points.md"
    out.write_text(points_report(area), encoding="utf-8", newline="\n")
    print("written", out)


if __name__ == "__main__":
    main()
