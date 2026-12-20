"""Turn mapped roads into an area's network of cut points and road pieces (AP-04).

Shared by scripts/build_area.py and the tiny test area, so both cut roads the same way. Every road is cut
into pieces (cells) of about 250 m: at map points where there are any, and where two map points are farther
apart than that, on the mapped line between them. Lengths are WGS84 geodesic, in whole millimetres.
"""

import math
from collections import defaultdict

import numpy as np
from pyproj import Geod
from scipy.spatial import cKDTree

WGS84 = Geod(ellps="WGS84")
E7 = 10_000_000

# Values that close a road to cars. The most specific tag present decides (motorcar, then
# motor_vehicle, then vehicle, then access), as OpenStreetMap's access rules say.
CLOSED = {"no", "private", "agricultural", "forestry", "emergency", "military", "official", "bus", "psv"}
ACCESS_ORDER = ("motorcar", "motor_vehicle", "vehicle", "access")


def car_allowed(tags: dict) -> bool:
    if tags.get("area") == "yes":
        return False
    for key in ACCESS_ORDER:
        if key in tags:
            return tags[key] not in CLOSED
    return True


def direction(tags: dict) -> int:
    """1: both ways; 2: only along the mapped order; 3: only against it."""
    oneway = tags.get("oneway", "")
    if oneway in ("yes", "true", "1"):
        return 2
    if oneway in ("-1", "reverse"):
        return 3
    if oneway == "no":
        return 1
    if tags.get("junction") in ("roundabout", "circular"):
        return 2
    return 1


def tunnel_kind(tags: dict) -> int:
    """0 none, 1 tagged, 2 only named a tunnel. As scripts/build_terrain.py decides for the stored road."""
    if tags.get("tunnel", "no") != "no":
        return 1
    if "tunnel" in (tags.get("name:en") or tags.get("name", "")).lower():
        return 2
    return 0


def road_label(tags: dict) -> str | None:
    """The road's numbers as shown on signs ("NH-3", "MDR-29"), else its name, else none."""
    ref = tags.get("ref", "").strip()
    if ref:
        parts = []
        for part in ref.replace(",", ";").split(";"):
            part = " ".join(part.split())
            letters = part.rstrip("0123456789ABab ").rstrip(" -")
            digits = part[len(letters):].strip(" -")
            parts.append(f"{letters}-{digits}" if letters and digits and letters.isalpha() else part)
        return " / ".join(p for p in parts if p)
    name = (tags.get("name:en") or tags.get("name") or "").strip()
    return name or None


def mapped_name(tags: dict) -> str | None:
    return (tags.get("name:en") or tags.get("name") or "").strip() or None


def geodesic_m(points: list) -> list[float]:
    """Length of each step of a line of (lon_e7, lat_e7, ...) points."""
    if len(points) < 2:
        return []
    lon = np.array([p[0] for p in points], dtype=float) / E7
    lat = np.array([p[1] for p in points], dtype=float) / E7
    _, _, steps = WGS84.inv(lon[:-1], lat[:-1], lon[1:], lat[1:])
    return [float(s) for s in np.atleast_1d(steps)]


def cut(points: list, cell_m: int) -> list[list]:
    """Cut one chain of (lon_e7, lat_e7, osm_node) map points into cells.

    A gap longer than `cell_m` is cut into equal parts on the geodesic, at new points with osm_node 0. Then
    the chain is cut at the map point where a cell would pass `cell_m`, once it holds at least half of it.
    """
    dense = [points[0]]
    for a, b, step in zip(points, points[1:], geodesic_m(points)):
        if step > cell_m:
            parts = math.ceil(step / cell_m)
            azimuth, _, _ = WGS84.inv(a[0] / E7, a[1] / E7, b[0] / E7, b[1] / E7)
            for k in range(1, parts):
                lon, lat, _ = WGS84.fwd(a[0] / E7, a[1] / E7, azimuth, step * k / parts)
                dense.append((round(lon * E7), round(lat * E7), 0))
        dense.append(b)
    steps = geodesic_m(dense)
    cells, current, held = [], [dense[0]], 0.0
    for point, step in zip(dense[1:], steps):
        if held + step > cell_m and held >= cell_m / 2:
            cells.append(current)
            current, held = [current[-1]], 0.0
        current.append(point)
        held += step
    cells.append(current)
    return cells


def chains(ways: list) -> list[dict]:
    """Split ways at every shared map point, so that roads meet only at chain ends."""
    uses = defaultdict(int)
    for _, _, nodes in ways:
        for i, node in enumerate(nodes):
            uses[node[0]] += 2 if i in (0, len(nodes) - 1) else 1
    out = []
    for way_id, tags, nodes in ways:
        nodes = [n for i, n in enumerate(nodes) if i == 0 or n[0] != nodes[i - 1][0]]
        start = 0
        for i in range(1, len(nodes)):
            if i == len(nodes) - 1 or uses[nodes[i][0]] > 1:
                if i > start:
                    out.append({"way": way_id, "tags": tags, "nodes": [tuple(n) for n in nodes[start:i + 1]]})
                start = i
    return out


def strongly_connected(edges: dict[int, set[int]]) -> list[set[int]]:
    """Tarjan's algorithm without recursion. Returns the components, largest first."""
    index, low, on_stack, stack, found = {}, {}, set(), [], []
    counter = 0
    for root in sorted(edges):
        if root in index:
            continue
        work = [(root, iter(sorted(edges.get(root, ()))))]
        index[root] = low[root] = counter
        counter += 1
        stack.append(root)
        on_stack.add(root)
        while work:
            node, children = work[-1]
            advanced = False
            for child in children:
                if child not in index:
                    index[child] = low[child] = counter
                    counter += 1
                    stack.append(child)
                    on_stack.add(child)
                    work.append((child, iter(sorted(edges.get(child, ())))))
                    advanced = True
                    break
                if child in on_stack:
                    low[node] = min(low[node], index[child])
            if advanced:
                continue
            work.pop()
            if work:
                low[work[-1][0]] = min(low[work[-1][0]], low[node])
            if low[node] == index[node]:
                component = set()
                while True:
                    member = stack.pop()
                    on_stack.discard(member)
                    component.add(member)
                    if member == node:
                        break
                found.append(component)
    return sorted(found, key=lambda c: (-len(c), min(c)))


def connected_part(pieces: list[dict]) -> tuple[list[dict], dict]:
    """Keep only the part where every junction can reach every other and come back."""
    edges = defaultdict(set)
    for piece in pieces:
        a, b = piece["nodes"][0][0], piece["nodes"][-1][0]
        way = direction(piece["tags"])
        if way in (1, 2):
            edges[a].add(b)
        if way in (1, 3):
            edges[b].add(a)
        edges.setdefault(a, set())
        edges.setdefault(b, set())
    components = strongly_connected(edges)
    largest = components[0] if components else set()
    kept = [p for p in pieces if p["nodes"][0][0] in largest and p["nodes"][-1][0] in largest]
    return kept, {"junctions": len(edges), "kept_junctions": len(largest), "components": len(components)}


class Outline:
    """The area's boundary rings: what is inside, and how far a point outside is from it."""

    def __init__(self, rings: list[list[list[int]]]):
        if not rings or any(len(r) < 4 or r[0] != r[-1] for r in rings):
            raise ValueError("the area's outline is not closed")
        self.rings = rings
        self.lat0 = math.radians(sum(p[1] for p in rings[0]) / len(rings[0]) / E7)
        edges = []
        for ring in rings:
            for a, b in zip(ring, ring[1:]):
                edges.append((a[0] / E7, a[1] / E7, b[0] / E7, b[1] / E7))
        self.edges = np.array(edges)
        dense = []
        for x1, y1, x2, y2 in edges:
            steps = max(1, math.ceil(math.hypot((x2 - x1) * math.cos(self.lat0), y2 - y1) * 111_000 / 100))
            for k in range(steps):
                dense.append((x1 + (x2 - x1) * k / steps, y1 + (y2 - y1) * k / steps))
        self.tree = cKDTree(self._metric(np.array(dense)))
        self.bounds = (
            min(p[0] for r in rings for p in r), min(p[1] for r in rings for p in r),
            max(p[0] for r in rings for p in r), max(p[1] for r in rings for p in r),
        )

    def _metric(self, lonlat: np.ndarray) -> np.ndarray:
        return np.column_stack((lonlat[:, 0] * 111_320 * math.cos(self.lat0), lonlat[:, 1] * 110_574))

    def inside(self, lon: np.ndarray, lat: np.ndarray) -> np.ndarray:
        """Even-odd rule over every ring, in bands of latitude so that it stays fast."""
        result = np.zeros(len(lon), dtype=bool)
        x1, y1, x2, y2 = self.edges.T
        low, high = np.minimum(y1, y2), np.maximum(y1, y2)
        band = 0.02
        keys = np.floor(lat / band).astype(int)
        for key in np.unique(keys):
            chosen = np.nonzero(keys == key)[0]
            bottom, top = key * band, (key + 1) * band
            near = (high >= bottom) & (low <= top) & (y1 != y2)
            if not near.any():
                continue
            ex1, ey1, ex2, ey2 = x1[near], y1[near], x2[near], y2[near]
            px, py = lon[chosen][:, None], lat[chosen][:, None]
            straddles = (ey1 > py) != (ey2 > py)
            crossing_x = ex1 + (py - ey1) * (ex2 - ex1) / (ey2 - ey1)
            result[chosen] = ((straddles & (px < crossing_x)).sum(axis=1) % 2) == 1
        return result

    def distance_m(self, lon: np.ndarray, lat: np.ndarray) -> np.ndarray:
        """Distance to the boundary line, within about 100 m."""
        distance, _ = self.tree.query(self._metric(np.column_stack((lon, lat))))
        return distance


def within_margin(pieces: list[dict], outline: Outline, margin_m: int) -> list[dict]:
    """Keep the roads whose every map point lies inside the area or within the margin around it."""
    points = np.array([(n[1], n[2]) for p in pieces for n in p["nodes"]], dtype=float) / E7
    if not len(points):
        return []
    inside = outline.inside(points[:, 0], points[:, 1])
    near = np.zeros(len(points), dtype=bool)
    outside = ~inside
    near[outside] = outline.distance_m(points[outside, 0], points[outside, 1]) <= margin_m
    allowed = inside | near
    kept, at = [], 0
    for piece in pieces:
        count = len(piece["nodes"])
        if allowed[at:at + count].all():
            kept.append(piece)
        at += count
    return kept


def build_network(
    area_id: str, ways: list, outline_rings: list, classes: list[str], cell_m: int, margin_m: int,
) -> tuple[dict, dict]:
    """From mapped ways ([way_id, tags, [[node, lon_e7, lat_e7], ...]]) to network.json content and a report."""
    outline = Outline(outline_rings)
    # A cheap first cut: ways with no point in the outline's box widened by the margin can't be kept.
    west, south, east, north = outline.bounds
    pad_lat = round(margin_m / 110_574 * E7 * 1.1)
    pad_lon = round(margin_m / (111_320 * math.cos(outline.lat0)) * E7 * 1.1)
    usable = [
        w for w in ways
        if w[1].get("highway") in classes and car_allowed(w[1]) and len(w[2]) >= 2
        and any(west - pad_lon <= n[1] <= east + pad_lon and south - pad_lat <= n[2] <= north + pad_lat for n in w[2])
    ]
    pieces = chains(usable)
    near = within_margin(pieces, outline, margin_m)
    kept, report = connected_part(near)
    report.update({"ways": len(ways), "usable_ways": len(usable), "chains": len(pieces), "chains_in_margin": len(near)})

    # Cut points: map points keep their OSM number; new ones are named by their chain and place in it.
    raw_cells = []
    for piece in sorted(kept, key=lambda p: (p["way"], p["nodes"][0][0], p["nodes"][-1][0], len(p["nodes"]))):
        nodes = [(n[1], n[2], n[0]) for n in piece["nodes"]]
        for number, cell in enumerate(cut(nodes, cell_m)):
            raw_cells.append((piece, number, cell))

    keys = {}
    for piece, number, cell in raw_cells:
        for position, point in enumerate((cell[0], cell[-1])):
            key = ("osm", point[2]) if point[2] else ("new", piece["way"], piece["nodes"][0][0], number + position, point[0], point[1])
            keys[key] = (point[0], point[1], point[2])
    order = sorted(keys, key=lambda k: (keys[k][0], keys[k][1], keys[k][2], k))
    number_of = {k: i for i, k in enumerate(order)}

    def node_key(piece, number, point):
        return ("osm", point[2]) if point[2] else ("new", piece["way"], piece["nodes"][0][0], number, point[0], point[1])

    class_list = sorted({p["tags"]["highway"] for p in kept})
    strings = sorted(
        {s for p in kept for s in (road_label(p["tags"]), mapped_name(p["tags"])) if s}
    )
    string_of = {s: i for i, s in enumerate(strings)}
    cells = {k: [] for k in ("a", "b", "mm", "cls", "label", "name", "oneway", "tunnel", "way", "shape")}
    for piece, number, cell in raw_cells:
        tags = piece["tags"]
        way = direction(tags)
        a = number_of[node_key(piece, number, cell[0])]
        b = number_of[node_key(piece, number + 1, cell[-1])]
        line = cell
        if way == 3:  # Only against the mapped order: store the piece the way it is driven.
            a, b, line = b, a, cell[::-1]
        if a == b:
            continue  # A closed loop of one cell; the chain's other cells still join its ends.
        length_mm = round(sum(geodesic_m(line)) * 1000)
        if length_mm <= 0:
            continue
        label, name = road_label(tags), mapped_name(tags)
        cells["a"].append(a)
        cells["b"].append(b)
        cells["mm"].append(length_mm)
        cells["cls"].append(class_list.index(tags["highway"]))
        cells["label"].append(string_of[label] if label else -1)
        cells["name"].append(string_of[name] if name else -1)
        cells["oneway"].append(0 if way == 1 else 1)
        cells["tunnel"].append(tunnel_kind(tags))
        cells["way"].append(piece["way"])
        cells["shape"].append([v for p in line[1:-1] for v in p])

    lon = np.array([keys[k][0] for k in order], dtype=float) / E7
    lat = np.array([keys[k][1] for k in order], dtype=float) / E7
    inside = outline.inside(lon, lat) if len(order) else np.zeros(0, dtype=bool)
    network = {
        "format": "ww.area-network.v1",
        "area_id": area_id,
        "classes": class_list,
        "strings": strings,
        "nodes": {
            "lon": [keys[k][0] for k in order],
            "lat": [keys[k][1] for k in order],
            "inside": [int(v) for v in inside],
            "osm": [keys[k][2] for k in order],
        },
        "cells": cells,
        "outline": outline_rings,
    }
    return network, report
