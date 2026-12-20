"""From two chosen places to a trip road the engine can use (E6, AP-10).

Finds the road on the prepared area, describes it, names it by a route key that the server can turn back
into exactly the same road, and makes the RouteAsset, WeatherMapping and TerrainAsset that today's engine
reads. Nothing here calls a provider, and no chosen position is kept or logged.

A route key reads `<area version>:<start cut point>:<end cut point>:<choice>`. Choice `a` is the quickest
road by road type; `b` is the quickest that stays under the height limit, offered only when `a` goes above.
"""

import math
import re
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path

from backend.domain.models import Route, Segment
from backend.domain.road_search import Graph, Locator, Path as RoadPath, distance_m, search

from .area_asset import TUNNEL_NAME_ONLY, Area, AreaAssetError, current_area, load_settings
from .route_asset import RouteAsset, Sample, WeatherMapping
from .terrain_asset import TerrainAsset, TerrainSample, Tunnel

E7 = 10_000_000
NEAR_PLACE_M = 1_000  # A road end this close to a place takes its name; farther, "Near ...".
NAMING_REACH_M = 15_000
LABEL_REACH_M = 500  # A place this close to the road can label it.
OFFER_REACH_M = 30_000  # How far to look for a road to offer when none is within the limit.
# Reaching a cut point from the chosen position is costed at walking pace, slower than any road, so that a
# trip starts and ends at the nearest usable cut point and never skips road to save time (run log D19).
OFF_ROAD_KMH = 5


class AreaRouteError(ValueError):
    """A refusal the traveller is told about. Carries no chosen position in its message."""

    def __init__(self, status: int, code: str, message: str, field: str | None = None, allowed: list | None = None):
        super().__init__(message)
        self.status, self.code, self.message, self.field, self.allowed = status, code, message, field, allowed


def unavailable() -> AreaRouteError:
    return AreaRouteError(503, "AREA_UNAVAILABLE", "Other roads aren't available right now. Shimla–Narkanda still works.")


@dataclass(frozen=True)
class AreaIndex:
    """A loaded area with what searching it needs. Built once per area version and kept."""

    area: Area
    graph: Graph
    locator: Locator
    settings: dict

    @property
    def limits(self) -> dict:
        return self.settings["limits"]

    @cached_property
    def low(self) -> "LowRoads":
        return low_roads(self)


@dataclass(frozen=True)
class LowRoads:
    """The roads that stay under the height limit, worked out once per loaded area."""

    blocked: list[bool]  # for each piece, whether it is above the limit or its height is unknown
    part: list[int]  # for each cut point, the connected part it is in when the blocked pieces are left out

    def may_connect(self, sources, targets) -> bool:
        """False means no road under the limit joins them. One-way roads are left to the search."""
        return not {self.part[n] for n in sources}.isdisjoint(self.part[n] for n in targets)


def low_roads(index: "AreaIndex") -> LowRoads:
    network, limit_cm = index.area.network, index.limits["high_road_m"] * 100
    # The same rule as high_cells, for every piece at once.
    blocked = [not tunnel and (height is None or height > limit_cm) for tunnel, height in zip(network.tunnel, index.area.heights_cm())]
    part = list(range(network.nodes))

    def root(node: int) -> int:
        while part[node] != node:
            part[node] = part[part[node]]
            node = part[node]
        return node

    for cell, high in enumerate(blocked):
        if not high:
            a, b = root(network.a[cell]), root(network.b[cell])
            if a != b:
                part[max(a, b)] = min(a, b)
    return LowRoads(blocked, [root(node) for node in range(network.nodes)])


def built_as_configured(manifest: dict) -> bool:
    """Whether an area was built with today's config/areas.json. The server and the website (which reads the
    built settings) must use the same limits, and a road key must name the same road (AT-07). A changed
    config/areas.json needs a new area build."""
    built, settings = manifest["settings"], load_settings()
    return all(built[name] == settings.get(name) for name in built)


def load_index(root: Path) -> AreaIndex:
    settings = load_settings()
    area = current_area(root, tuple(settings["road"]["classes"]))
    if not built_as_configured(area.manifest):
        raise AreaAssetError(f"{area.version} was built with other settings than config/areas.json")
    graph = Graph(area.network, settings["road"]["choice_speeds_kmh"])
    return AreaIndex(area, graph, Locator(area.network, graph.connected), settings)


@dataclass(frozen=True)
class Placement:
    road_lon_lat: tuple[float, float]
    distance_to_road_m: float
    near_place: str | None
    far_from_road: bool
    sources: dict[int, int]  # cut points to start from, with the cost of reaching each

    def wire(self) -> dict:
        return {
            "road_lon_lat": [round(self.road_lon_lat[0], 7), round(self.road_lon_lat[1], 7)],
            "distance_to_road_m": round(self.distance_to_road_m),
            "near_place": self.near_place,
            "far_from_road": self.far_from_road,
        }


def inside(outline, lon: float, lat: float) -> bool:
    """Even-odd rule over the area's rings."""
    x, y = lon * E7, lat * E7
    crossings = 0
    for ring in outline:
        for (x1, y1), (x2, y2) in zip(ring, ring[1:]):
            if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
                crossings += 1
    return crossings % 2 == 1


def place_name(index: AreaIndex, lon: float, lat: float) -> str | None:
    """The nearest town or village, as its own name when close, else "Near ...".

    A named pass within 1 km gives its own name; a pass is never used for "Near ..." (run log D19).
    """
    best = None
    for place in index.area.places:
        d = distance_m(lon, lat, place["lon_e7"] / E7, place["lat_e7"] / E7)
        if place["kind"] == "pass" and d > NEAR_PLACE_M:
            continue
        if d <= NAMING_REACH_M and (best is None or (d, place["place_id"]) < (best[0], best[1]["place_id"])):
            best = (d, place)
    if best is None:
        return None
    return best[1]["name"] if best[0] <= NEAR_PLACE_M else f"Near {best[1]['name']}"


def placement(index: AreaIndex, lon: float, lat: float, field: str) -> Placement:
    """Where a chosen position meets the road, or a refusal (AR-04, AR-05)."""
    limits = index.limits
    if not inside(index.area.network.outline, lon, lat):
        raise AreaRouteError(422, "OUTSIDE_AREA", f"WinterWay covers {index.area.name} so far. This place is outside it.", field)
    nearest = index.locator.nearest_road(lon, lat, limits["max_road_distance_m"])
    if nearest is None:
        offer = index.locator.nearest_road(lon, lat, OFFER_REACH_M)
        if offer is None:
            raise AreaRouteError(422, "NO_ROAD_NEARBY", "There is no main road near this place.", field)
        distance, (x, y), _ = offer
        raise AreaRouteError(
            422, "NO_ROAD_NEARBY", f"The nearest main road is {distance / 1000:.1f} km away. Start from there instead?", field,
            [{"road_lon_lat": [round(x, 7), round(y, 7)], "distance_to_road_m": round(distance)}],
        )
    distance, _, _ = nearest
    nodes = index.locator.nearest_nodes(lon, lat, index.settings["road"]["nearby_cut_points"], limits["max_road_distance_m"] + 500)
    sources = {n: int(d * 1000 * 3600 // OFF_ROAD_KMH) for d, n in nodes}
    first = index.area.network.position(nodes[0][1])
    return Placement(first, distance, place_name(index, lon, lat), distance > limits["note_road_distance_m"], sources)


def high_cells(index: AreaIndex):
    limit_cm = index.limits["high_road_m"] * 100
    area = index.area

    def blocked(cell: int) -> bool:
        # A lower road must be known to stay below the limit: a piece without a height is never counted
        # as low (review AP-21). The built Himachal area has none (docs/evidence/area-himachal-points.md).
        height = area.terrain(cell).height_cm
        return not area.network.tunnel[cell] and (height is None or height > limit_cm)

    return blocked


def key_of(index: AreaIndex, path: RoadPath, choice: str) -> str:
    return f"{index.area.version}:{path.nodes[0]}:{path.nodes[-1]}:{choice}"


def exact(index: AreaIndex, start: int, end: int, choice: str) -> RoadPath | None:
    """The road between two cut points, the same way every time. A key always comes back to this."""
    return search(index.graph, {start: 0}, {end: 0}, index.low.blocked.__getitem__ if choice == "b" else None)


def check_length(index: AreaIndex, path: RoadPath) -> None:
    limits = index.limits
    if not limits["min_trip_m"] <= path.length_mm / 1000 <= limits["max_trip_m"]:
        km = path.length_mm / 1e6
        shown = f"{km:.1f}" if km < 10 else f"{km:.0f}"
        raise AreaRouteError(
            422, "TRIP_LENGTH_UNSUPPORTED",
            f"This road is {shown} km. WinterWay plans trips of {limits['min_trip_m'] // 1000} to {limits['max_trip_m'] // 1000} km each way.",
        )


def find_routes(index: AreaIndex, origin: tuple[float, float], destination: tuple[float, float]) -> dict:
    """POST /v1/routes, without the schema version: one or two roads between two positions."""
    there = placement(index, *origin, "origin")
    back = placement(index, *destination, "destination")
    found = search(index.graph, there.sources, back.sources)
    if found is None:
        raise AreaRouteError(422, "NO_ROUTE_FOUND", "We couldn't find a main road between these places.")
    if found.nodes[0] == found.nodes[-1]:
        found = RoadPath(found.nodes[:1], (), (), 0, 0)
    check_length(index, found)
    quickest = exact(index, found.nodes[0], found.nodes[-1], "a")
    options = [("a", quickest)]
    facts_a = facts(index, quickest, "a")
    if facts_a["high_road"]:
        # A place beyond a pass has no lower road. Knowing that first saves searching the whole area for one.
        lower = (
            search(index.graph, there.sources, back.sources, index.low.blocked.__getitem__)
            if index.low.may_connect(there.sources, back.sources) else None
        )
        if lower is not None:
            lower = exact(index, lower.nodes[0], lower.nodes[-1], "b")
        if lower is not None and lower.cells != quickest.cells:
            try:
                check_length(index, lower)
                options.insert(0, ("b", lower))
            except AreaRouteError:
                pass
    answers = []
    for position, (choice, path) in enumerate(options):
        described = facts_a if choice == "a" else facts(index, path, choice)
        answers.append({**described, "selected": position == 0, "geometry_coordinates_lon_lat": line_of(index, path)})
    return {
        "area_id": index.area.area_id, "area_version": index.area.version,
        "origin": there.wire(), "destination": back.wire(), "options": answers,
    }


def from_key(index: AreaIndex, key: str) -> tuple[RoadPath, str]:
    """The road a key names. A key of another area version is CONTEXT_CHANGED (AT-07)."""
    parts = key.split(":")
    if len(parts) != 4 or parts[3] not in ("a", "b") or not parts[1].isdigit() or not parts[2].isdigit():
        raise AreaRouteError(400, "VALIDATION_ERROR", "This is not a route key.", "route_key")
    version, start, end, choice = parts[0], int(parts[1]), int(parts[2]), parts[3]
    if not re.fullmatch(rf"{re.escape(index.area.area_id)}-r\d+-[0-9a-f]{{12}}", version):
        raise AreaRouteError(400, "VALIDATION_ERROR", "This is not a route key.", "route_key")  # Not even a version
    if version != index.area.version:
        raise AreaRouteError(409, "CONTEXT_CHANGED", "The road data has changed. Find the road again.", "route_key")
    if not (start < index.area.network.nodes and end < index.area.network.nodes) or start == end:
        raise AreaRouteError(400, "VALIDATION_ERROR", "This is not a route key.", "route_key")
    path = exact(index, start, end, choice)
    if path is None:
        raise AreaRouteError(422, "NO_ROUTE_FOUND", "We couldn't find a main road between these places.")
    check_length(index, path)
    return path, choice


# What a road is like.

def oriented(index: AreaIndex, path: RoadPath) -> list[list[tuple[float, float]]]:
    network = index.area.network
    return [network.line(c) if f else network.line(c)[::-1] for c, f in zip(path.cells, path.forward)]


def line_of(index: AreaIndex, path: RoadPath) -> list[list[float]]:
    out = []
    for line in oriented(index, path):
        for point in line[1:] if out else line:
            out.append([round(point[0], 7), round(point[1], 7)])
    if len(out) < 2:
        out = [list(index.area.network.position(path.nodes[0]))] * 2
    return out


def halfway(line: list[tuple[float, float]]) -> tuple[float, float]:
    steps = [distance_m(*a, *b) for a, b in zip(line, line[1:])]
    remaining = sum(steps) / 2
    for (a, b), step in zip(zip(line, line[1:]), steps):
        if remaining <= step and step > 0:
            share = remaining / step
            return a[0] + (b[0] - a[0]) * share, a[1] + (b[1] - a[1]) * share
        remaining -= step
    return line[-1]


def chainages(path: RoadPath, network) -> list[int]:
    out = [0]
    for cell in path.cells:
        out.append(out[-1] + network.length_mm[cell])
    return out


def on_road(index: AreaIndex, path: RoadPath, reach_m: float, kinds: tuple[str, ...]) -> list[tuple[dict, int, float]]:
    """Places of these kinds near the road: each with the boundary index it is nearest to, and how far."""
    network = index.area.network
    positions = [network.position(n) for n in path.nodes]
    lons, lats = [p[0] for p in positions], [p[1] for p in positions]
    pad = reach_m / 100_000 + 0.01
    found = []
    for place in index.area.places:
        if place["kind"] not in kinds:
            continue
        x, y = place["lon_e7"] / E7, place["lat_e7"] / E7
        if not (min(lons) - pad <= x <= max(lons) + pad and min(lats) - pad <= y <= max(lats) + pad):
            continue
        d, i = min((distance_m(x, y, *p), i) for i, p in enumerate(positions))
        if d <= reach_m:
            found.append((place, i, d))
    return found


def facts(index: AreaIndex, path: RoadPath, choice: str) -> dict:
    """RouteFacts: length, road names, highest point outside tunnels, passes, tunnels and the way back."""
    area, network = index.area, index.area.network
    roads, order = {}, []
    for cell in path.cells:
        label = network.text(network.label[cell])
        if label not in roads:
            roads[label] = 0
            order.append(label)
        roads[label] += network.length_mm[cell]
    at = chainages(path, network)
    highest = None
    unknown = False
    for i, cell in enumerate(path.cells):
        height = area.terrain(cell).height_cm
        if network.tunnel[cell]:
            continue
        if height is None:
            unknown = True
        elif highest is None or height > highest[0]:
            highest = (height, i)
    if unknown and (highest is None or highest[0] <= index.limits["high_road_m"] * 100):
        # A piece without a height and nothing known above the limit: the highest point is not known, never
        # a lower one. A known height over the limit is kept, so its notice is never hidden (review AP-21).
        highest = None
    passes = []
    for place, boundary, _ in sorted(on_road(index, path, LABEL_REACH_M, ("pass",)), key=lambda f: (f[1], f[0]["place_id"])):
        cell = path.cells[min(boundary, len(path.cells) - 1)] if path.cells else None
        height = area.terrain(cell).height_cm if cell is not None else None
        passes.append({"name": place["name"], "height_m": None if height is None else round(height / 100), "chainage_m": at[boundary] / 1000})
    highest_m = None if highest is None else round(highest[0] / 100)
    place = None
    if highest is not None:
        lon, lat = halfway(oriented(index, path)[highest[1]])
        # A named pass within 2 km of the highest point names it ("at Rohtang Pass").
        named = [p for p in passes if p["height_m"] is not None and abs(p["chainage_m"] * 1000 - at[highest[1]]) < 2_000_000]
        place = named[0]["name"] if named else place_name(index, lon, lat)
    high = highest is not None and highest[0] > index.limits["high_road_m"] * 100  # As high_cells: in cm
    notice = None
    if high:
        notice = index.settings["high_road_notice"].format(height=f"{highest_m:,}", place=place or "its highest point").replace(" at Near ", " near ")
    return {
        "route_key": key_of(index, path, choice) if path.cells else f"{area.version}:{path.nodes[0]}:{path.nodes[-1]}:{choice}",
        "choice": choice,
        "length_m": path.length_mm / 1000,
        "roads": [{"label": label, "length_m": roads[label] / 1000} for label in order],
        "highest_point_m": highest_m,
        "highest_point_place": place,
        "passes": passes,
        "tunnel_m": sum(network.length_mm[c] for c in path.cells if network.tunnel[c]) / 1000,
        "return_differs_m": return_differs(index, path, choice),
        "high_road": high,
        "high_road_notice": notice,
    }


def return_differs(index: AreaIndex, path: RoadPath, choice: str) -> int:
    """Metres of the legal way back that run farther than the limit from the way out (AR-09)."""
    if not path.cells:
        return 0
    back = exact(index, path.nodes[-1], path.nodes[0], choice)
    if back is None:
        return round(path.length_mm / 1000)
    if set(back.cells) == set(path.cells):
        return 0
    offset = index.limits["return_offset_m"]
    grid: dict[tuple[int, int], list[tuple[float, float]]] = {}
    for line in oriented(index, path):
        for a, b in zip(line, line[1:]):
            steps = max(1, math.ceil(distance_m(*a, *b) / 25))
            for k in range(steps + 1):
                p = (a[0] + (b[0] - a[0]) * k / steps, a[1] + (b[1] - a[1]) * k / steps)
                grid.setdefault((math.floor(p[0] / 0.005), math.floor(p[1] / 0.005)), []).append(p)
    network = index.area.network
    differs = 0
    for cell, forward in zip(back.cells, back.forward):
        if cell in set(path.cells):
            continue
        lon, lat = halfway(network.line(cell))
        x, y = math.floor(lon / 0.005), math.floor(lat / 0.005)
        near = min(
            (distance_m(lon, lat, *p) for dx in (-1, 0, 1) for dy in (-1, 0, 1) for p in grid.get((x + dx, y + dy), ())),
            default=math.inf,
        )
        if near > offset:
            differs += network.length_mm[cell]
    return round(differs / 1000)


# The trip road the engine reads.

@dataclass(frozen=True)
class TripRoad:
    asset: RouteAsset
    mapping: WeatherMapping
    terrain: TerrainAsset
    labels: dict[str, str]  # segment ID -> road label, or absent
    tunnel_m: dict[str, float]
    point_names: dict[str, str | None]
    point_rows: dict[str, dict]  # weather point ID -> the area point
    origin_name: str
    destination_name: str


def labels_along(index: AreaIndex, path: RoadPath, at: list[int]) -> dict[int, tuple[str, str]]:
    """Up to 8 named places at road boundaries: the two ends, then passes, towns and villages, 3 km apart."""
    road = index.settings["road"]
    network = index.area.network
    ends = {0: path.nodes[0], len(path.nodes) - 1: path.nodes[-1]}
    chosen = {}
    for boundary, node in ends.items():
        lon, lat = network.position(node)
        chosen[boundary] = (f"C{node}", place_name(index, lon, lat) or ("Start" if boundary == 0 else "End"))
    rank = {"pass": 0, "city": 1, "town": 1, "village": 2}
    candidates = sorted(
        on_road(index, path, LABEL_REACH_M, ("pass", "city", "town", "village")),
        key=lambda f: (rank[f[0]["kind"]], f[2], f[0]["place_id"]),
    )
    for place, boundary, _ in candidates:
        if len(chosen) >= road["max_labels"]:
            break
        if all(abs(at[boundary] - at[b]) >= road["label_spacing_m"] * 1000 for b in chosen):
            chosen[boundary] = (f"C{path.nodes[boundary]}", place["name"])
    return dict(sorted(chosen.items()))


def stretch_boundaries(index: AreaIndex, path: RoadPath, at: list[int], fixed: set[int]) -> list[int]:
    """Cell boundaries where stretches start: the ends, the labels, the ends of tunnels over 1 km, and
    cuts that keep stretches between 1 and 2 km."""
    road, network = index.settings["road"], index.area.network
    run = None
    for i, cell in enumerate(list(path.cells) + [None]):
        if cell is not None and network.tunnel[cell]:
            run = i if run is None else run
        elif run is not None:
            if at[i] - at[run] > road["long_tunnel_m"] * 1000:
                fixed |= {run, i}
            run = None
    fixed = sorted(fixed | {0, len(path.cells)})
    out = []
    for a, b in zip(fixed, fixed[1:]):
        out.append(a)
        length = at[b] - at[a]
        parts = max(1, math.ceil(length / (road["stretch_max_m"] * 1000)))
        last = a
        for k in range(1, parts):
            target = at[a] + length * k / parts
            cut = min(range(last + 1, b), key=lambda i: (abs(at[i] - target), i), default=None)
            if cut is not None and cut > last:
                out.append(cut)
                last = cut
    return out + [len(path.cells)]


def trip_road(index: AreaIndex, path: RoadPath, choice: str) -> TripRoad:
    """RouteAsset, WeatherMapping and TerrainAsset for one road, as the stored road gives them."""
    area, network = index.area, index.area.network
    key = key_of(index, path, choice)
    at = chainages(path, network)
    labels = labels_along(index, path, at)
    bounds = stretch_boundaries(index, path, at, set(labels))
    lines = oriented(index, path)
    segments, geometry, sections, midpoints, samples, terrain_samples = [], {}, {}, {}, [], []
    road_labels, tunnel_m, heights = {}, {}, {}
    for number, (first, last) in enumerate(zip(bounds, bounds[1:]), start=1):
        sid = f"S{number:03d}"
        segments.append(Segment(sid, at[first], at[last]))
        sections[sid] = "AREA_ROAD"
        joined = []
        for line in lines[first:last]:
            joined += line[1:] if joined else line
        geometry[sid] = tuple(joined)
        midpoints[sid] = halfway(joined)
        lengths = {}
        tunnel = 0
        known = []
        for i in range(first, last):
            cell = path.cells[i]
            middle = halfway(lines[i])
            sample = Sample(sid, (at[i] + at[i + 1]) // 2, middle[0], middle[1], network.length_mm[cell])
            samples.append(sample)
            row = area.terrain(cell)
            terrain_samples.append(TerrainSample(
                sid, sample.chainage_mm, middle[0], middle[1], sample.weight_mm,
                None if row.height_cm is None else row.height_cm / 100, row.filling, row.editing,
                None if row.error_cm is None else row.error_cm / 100,
                tuple(None if a is None else a / 100 for a in row.angles), row.patched,
            ))
            label = network.text(network.label[cell])
            lengths[label] = lengths.get(label, 0) + network.length_mm[cell]
            if network.tunnel[cell]:
                tunnel += network.length_mm[cell]
            if row.height_cm is not None:
                known.append((row.height_cm, network.length_mm[cell]))
        road_labels[sid] = max(lengths.items(), key=lambda kv: (kv[1], kv[0] or ""))[0]
        tunnel_m[sid] = tunnel / 1000
        heights[sid] = round(sum(h * w for h, w in known) / sum(w for _, w in known)) / 100 if known else None
    tunnels, run = [], None
    for i, cell in enumerate(list(path.cells) + [None]):
        if cell is not None and network.tunnel[cell]:
            run = i if run is None else run
        elif run is not None:
            first_cell = path.cells[run]
            tunnels.append(Tunnel(
                at[run], at[i], network.text(network.name[first_cell]) or "", network.way[first_cell],
                "NAME_ONLY" if network.tunnel[first_cell] == TUNNEL_NAME_ONLY else "TAGGED",
            ))
            run = None
    waypoints = {wid: at[boundary] for boundary, (wid, _) in labels.items()}
    names = {wid: name for wid, name in labels.values()}
    places = {wid: network.position(path.nodes[boundary]) for boundary, (wid, _) in labels.items()}
    asset = RouteAsset(
        version=key, route=Route(tuple(segments), waypoints), names=names, sections=sections, geometry=geometry,
        samples=tuple(samples), manifest={"area_version": area.version, "route_key": key}, places=places, midpoints=midpoints,
    )
    point_of, used = {}, {}
    for sid, (lon, lat) in midpoints.items():
        point = nearest_point(index, lon, lat)
        point_of[sid] = point["weather_point_id"]
        used[point["weather_point_id"]] = point
    ordered = sorted(used)
    mapping = WeatherMapping(
        f"{area.version}:points",
        tuple({"weather_point_id": p, "lon": used[p]["lon_e7"] / E7, "lat": used[p]["lat_e7"] / E7} for p in ordered),
        point_of,
    )
    terrain = TerrainAsset(f"{area.version}:terrain", key, tuple(terrain_samples), heights, tuple(tunnels))
    first_name, last_name = labels[0][1], labels[len(path.cells)][1]
    return TripRoad(
        asset, mapping, terrain, road_labels, tunnel_m, {p: used[p]["name"] for p in ordered}, used, first_name, last_name,
    )


def nearest_point(index: AreaIndex, lon: float, lat: float) -> dict:
    """The forecast point nearest a stretch's middle; the point ID settles a tie (as on the stored road)."""
    best = None
    for point in index.area.points:
        x, y = point["lon_e7"] / E7, point["lat_e7"] / E7
        if abs(x - lon) > 0.4 or abs(y - lat) > 0.4:
            continue
        d = distance_m(lon, lat, x, y)
        if best is None or (d, point["weather_point_id"]) < (best[0], best[1]["weather_point_id"]):
            best = (d, point)
    if best is None:
        best = min((distance_m(lon, lat, p["lon_e7"] / E7, p["lat_e7"] / E7), p["weather_point_id"], p) for p in index.area.points)[::2]
    return best[1]
