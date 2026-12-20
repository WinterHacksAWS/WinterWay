"""Find the road between two places on an area's network (E6, AR-06, AP-09).

A plain calculation: a network, start and end, and an optional height limit in; a path of whole road
pieces out. It obeys one-way roads. Costs are whole microseconds from the rough choice speeds by road type
(config/areas.json), which only choose the road and are never shown. Equal costs are settled by cut point
number, so the same request gives the same road in every process.

Nothing here reads a file or calls a service.
"""

import heapq
import math
from dataclasses import dataclass

EARTH_M = 6_371_008.8
E7 = 10_000_000
NEAR_BUCKET_DEG = 0.01  # About 1.1 km north to south.


def distance_m(lon1: float, lat1: float, lon2: float, lat2: float) -> float:
    """Great-circle distance. Within 0.5% of the WGS84 geodesic, which is enough for finding and checking."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    h = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lon2 - lon1) / 2) ** 2
    return 2 * EARTH_M * math.asin(min(1.0, math.sqrt(h)))


@dataclass(frozen=True)
class Path:
    nodes: tuple[int, ...]  # cut points, start to end
    cells: tuple[int, ...]  # road pieces in the order driven
    forward: tuple[bool, ...]  # True where a piece is driven from its a to its b
    cost_us: int
    length_mm: int


class Graph:
    """Who can drive where: for each cut point, the pieces leaving it, in a fixed order."""

    def __init__(self, network, speeds_kmh: dict[str, int]):
        self.network = network
        fastest = max(speeds_kmh.values())
        speed = [speeds_kmh[c.removesuffix("_link")] for c in network.classes]
        self.fastest_kmh = fastest
        out = [[] for _ in range(network.nodes)]
        self.cost_us = []
        for cell in range(network.cells):
            cost = network.length_mm[cell] * 3600 // speed[network.road_class[cell]]
            self.cost_us.append(cost)
            out[network.a[cell]].append((network.b[cell], cell, True))
            if not network.oneway[cell]:
                out[network.b[cell]].append((network.a[cell], cell, False))
        for edges in out:
            edges.sort()
        self.out = out
        self.connected = [bool(edges) for edges in out]
        self._lon_rad = self._lat_rad = self._cos_lat = None  # made on the first search

    def _radians(self) -> tuple[list[float], list[float], list[float]]:
        if self._lat_rad is None:
            network = self.network
            self._lon_rad = [math.radians(v / E7) for v in network.lon_e7]
            self._lat_rad = [math.radians(v / E7) for v in network.lat_e7]
            self._cos_lat = [math.cos(v) for v in self._lat_rad]
        return self._lon_rad, self._lat_rad, self._cos_lat


def search(graph: Graph, sources: dict[int, int], targets: dict[int, int], blocked=None) -> Path | None:
    """The cheapest path from any source to any target.

    `sources` and `targets` map cut points to an extra cost for starting or ending there (the way from the
    chosen place to the road). `blocked(cell)` leaves a piece out, for the height limit. None if no path.
    """
    if not sources or not targets:
        return None
    network = graph.network
    lon_rad, lat_rad, cos_lat = graph._radians()
    # The bound is measured to the middle of the targets, less the targets' spread, which stays a lower
    # bound and is consistent (each road piece costs at least its straight length at the fastest speed).
    middle = min(targets, key=lambda n: (sum(distance_m(*network.position(n), *network.position(m)) for m in targets), n))
    spread = max(distance_m(*network.position(middle), *network.position(m)) for m in targets)
    cheapest_end = min(targets.values())
    m_lon, m_lat, m_cos = lon_rad[middle], lat_rad[middle], cos_lat[middle]
    scale = 2 * EARTH_M * 990 * 3600 / graph.fastest_kmh
    spread_us = spread * 990 * 3600 / graph.fastest_kmh
    bounds: dict[int, int] = {}

    def bound(node: int) -> int:
        known = bounds.get(node)
        if known is None:
            h = math.sin((lat_rad[node] - m_lat) / 2) ** 2 + cos_lat[node] * m_cos * math.sin((lon_rad[node] - m_lon) / 2) ** 2
            known = int(max(0.0, scale * math.asin(min(1.0, math.sqrt(h))) - spread_us)) + cheapest_end
            bounds[node] = known
        return known

    best = {}
    previous = {}
    heap = []
    for node in sorted(sources):
        cost = sources[node]
        if cost < best.get(node, cost + 1):
            best[node] = cost
            previous[node] = None
            heapq.heappush(heap, (cost + bound(node), cost, node))
    sink = -1
    while heap:
        estimate, cost, node = heapq.heappop(heap)
        if node == sink:
            break
        if cost > best.get(node, cost):
            continue
        if node in targets:
            total = cost + targets[node]
            if total < best.get(sink, total + 1):
                best[sink] = total
                previous[sink] = (node, None, True)
                heapq.heappush(heap, (total, total, sink))
        for there, cell, forward in graph.out[node]:
            if blocked is not None and blocked(cell):
                continue
            reached = cost + graph.cost_us[cell]
            if reached < best.get(there, reached + 1):
                best[there] = reached
                previous[there] = (node, cell, forward)
                heapq.heappush(heap, (reached + bound(there), reached, there))
    if sink not in best:
        return None
    end = previous[sink][0]
    nodes, cells, forward = [end], [], []
    node = end
    while previous[node] is not None:
        before, cell, ahead = previous[node]
        nodes.append(before)
        cells.append(cell)
        forward.append(ahead)
        node = before
    nodes.reverse(), cells.reverse(), forward.reverse()
    return Path(
        tuple(nodes), tuple(cells), tuple(forward), best[sink] - targets[end] - sources[nodes[0]],
        sum(network.length_mm[c] for c in cells),
    )


class Locator:
    """Which cut points and road lines are near a position, from a grid of about 1 km squares."""

    def __init__(self, network, connected: list[bool]):
        self.network = network
        self.nodes: dict[tuple[int, int], list[int]] = {}
        self.cells: dict[tuple[int, int], list[int]] = {}
        for node in range(network.nodes):
            if connected[node]:
                self.nodes.setdefault(self._key(*network.position(node)), []).append(node)
        for cell in range(network.cells):
            line = network.line(cell)
            lons, lats = [p[0] for p in line], [p[1] for p in line]
            (x0, y0), (x1, y1) = self._key(min(lons), min(lats)), self._key(max(lons), max(lats))
            for x in range(x0, x1 + 1):
                for y in range(y0, y1 + 1):
                    self.cells.setdefault((x, y), []).append(cell)

    @staticmethod
    def _key(lon: float, lat: float) -> tuple[int, int]:
        return math.floor(lon / NEAR_BUCKET_DEG), math.floor(lat / NEAR_BUCKET_DEG)

    def _around(self, index: dict, lon: float, lat: float, reach_m: float) -> list[int]:
        steps_lat = math.ceil(reach_m / 111_000 / NEAR_BUCKET_DEG)
        steps_lon = math.ceil(reach_m / (111_000 * math.cos(math.radians(lat))) / NEAR_BUCKET_DEG)
        x, y = self._key(lon, lat)
        found = set()
        for dx in range(-steps_lon, steps_lon + 1):
            for dy in range(-steps_lat, steps_lat + 1):
                found.update(index.get((x + dx, y + dy), ()))
        return sorted(found)

    def nearest_nodes(self, lon: float, lat: float, count: int, reach_m: float) -> list[tuple[float, int]]:
        """Up to `count` connected cut points within `reach_m`, nearest first, then by number."""
        found = [(distance_m(lon, lat, *self.network.position(n)), n) for n in self._around(self.nodes, lon, lat, reach_m)]
        return sorted(f for f in found if f[0] <= reach_m)[:count]

    def nearest_road(self, lon: float, lat: float, reach_m: float) -> tuple[float, tuple[float, float], int] | None:
        """The nearest point on any road line within `reach_m`: distance, (lon, lat) and the piece."""
        scale = math.cos(math.radians(lat))
        best = None
        for cell in self._around(self.cells, lon, lat, reach_m):
            line = self.network.line(cell)
            for (x1, y1), (x2, y2) in zip(line, line[1:]):
                # Project in a flat plane around the position; good to a metre within a few kilometres.
                ax, ay, bx, by = (x1 - lon) * scale, y1 - lat, (x2 - lon) * scale, y2 - lat
                dx, dy = bx - ax, by - ay
                share = 0.0 if dx == dy == 0 else max(0.0, min(1.0, -(ax * dx + ay * dy) / (dx * dx + dy * dy)))
                px, py = x1 + (x2 - x1) * share, y1 + (y2 - y1) * share
                d = distance_m(lon, lat, px, py)
                if best is None or (d, cell) < (best[0], best[2]):
                    best = (d, (px, py), cell)
        return best if best is not None and best[0] <= reach_m else None
