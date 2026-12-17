"""City road against the NH-5 bypass, from one start: python -m scripts.compare_bypass

A driver at our Shimla start must first reach the bypass. This takes the
shortest public road to it, then follows NH-5 all the way to Dhalli. Writes
docs/evidence/m2-bypass.json.
"""

import heapq
import json

from backend.io.route_asset import current_route
from scripts.build_route import Osm, shortest_path
from scripts.common import EVIDENCE, ROUTES, fetch, now_utc, write_json
from scripts.fetch_osm import OVERPASS

BOX = "31.055,77.125,31.125,77.235"  # Shimla and the whole bypass.
CLASSES = "trunk|primary|secondary|tertiary|unclassified|residential|living_street|service|road"


def distances(graph, start: int) -> dict[int, float]:
    """Shortest distance from one node to every node it can reach."""
    best, queue = {start: 0.0}, [(0.0, start)]
    while queue:
        distance, node = heapq.heappop(queue)
        if distance > best[node]:
            continue
        for neighbour, metres, _ in graph[node]:
            if distance + metres < best.get(neighbour, float("inf")):
                best[neighbour] = distance + metres
                heapq.heappush(queue, (distance + metres, neighbour))
    return best


def main() -> None:
    asset = current_route(ROUTES)
    vertices = json.loads((ROUTES / asset.version / "route.json").read_bytes())["vertices"]
    dhalli_mm = asset.route.waypoints["DHALLI"]
    start = vertices[0][3]
    dhalli = next(v[3] for v in vertices if v[2] == dhalli_mm)

    query = f'[out:json][timeout:170];way["highway"~"^({CLASSES})$"]({BOX});out meta geom;'
    osm = Osm(json.loads(fetch(OVERPASS, {"data": query})))
    roads, nh5 = osm.edges(None), osm.edges("NH5")
    to_join, along = distances(roads, start), distances(nh5, dhalli)
    ours = {v[3] for v in vertices}
    join = min((n for n in along if n in to_join and n not in ours), key=lambda n: (to_join[n], n))
    _, ways = shortest_path(roads, start, join)
    names = dict.fromkeys(osm.ways[w]["tags"].get("name", "unnamed road") for w in ways)

    city_m, total = dhalli_mm / 1000, to_join[join] + along[join]
    write_json(
        EVIDENCE / "m2-bypass.json",
        {
            "checked_utc": now_utc(),
            "route_version": asset.version,
            "osm_data_as_of_utc": osm.base,
            "both_start_at_osm_node": start,
            "both_end_at_osm_node": dhalli,
            "city_road_m": round(city_m),
            "bypass_route_m": round(total),
            "bypass_route_is_longer_by_m": round(total - city_m),
            "of_which_reaching_the_bypass_m": round(to_join[join]),
            "of_which_along_nh5_m": round(along[join]),
            "roads_used_to_reach_it": list(names),
            "note": "The route to the bypass is the shortest on the map. Whether every road on it is open to visitors was not checked.",
        },
    )


if __name__ == "__main__":
    main()
