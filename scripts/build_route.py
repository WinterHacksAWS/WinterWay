"""Build and validate a versioned route: python -m scripts.build_route [--from-extract]

Every vertex is an OpenStreetMap node and every step between two vertices is a
step that exists inside an OpenStreetMap way. Nothing is joined with a straight
line. A failed check stops the build before any file is written.

--from-extract rebuilds from the committed extract instead of data/raw, which
reproduces the same version.
"""

import argparse
import heapq
import json
from collections import defaultdict
from pathlib import Path

from pyproj import Geod, __version__ as pyproj_version

from backend.io.route_asset import FORMAT, MANIFEST_FORMAT, encode, load_route, version_of
from scripts.common import CORRIDOR, RAW, ROUTES, now_utc, settings_digest, sha256, write_json

WGS84 = Geod(ellps="WGS84")
WAY_TAGS = ("highway", "name", "ref", "oneway", "access", "vehicle", "motor_vehicle", "motorcar", "tunnel", "bridge", "lanes")


class Osm:
    """The roads a car may use, as a graph of real OSM nodes."""

    def __init__(self, content: dict):
        self.base = content["osm3s"]["timestamp_osm_base"]
        self.places = {e["id"]: e for e in content["elements"] if e["type"] == "node"}
        self.ways = {
            e["id"]: e
            for e in content["elements"]
            if e["type"] == "way" and _drivable(e["tags"])
        }
        self.position = {
            node: (point["lon"], point["lat"])
            for way in self.ways.values()
            for node, point in zip(way["nodes"], way["geometry"], strict=True)
        }

    def length(self, nodes: list[int]) -> float:
        points = [self.position[n] for n in nodes]
        return sum(WGS84.inv(*a, *b)[2] for a, b in zip(points, points[1:]))

    def edges(self, ref: str | None):
        """Neighbouring nodes on roads that carry `ref`, or on any road if it is None."""
        graph = defaultdict(list)
        for way in self.ways.values():
            if ref and ref not in way["tags"].get("ref", "").split(";"):
                continue
            for a, b in zip(way["nodes"], way["nodes"][1:]):
                metres = self.length([a, b])
                graph[a].append((b, metres, way["id"]))
                graph[b].append((a, metres, way["id"]))
        return graph

    def snap(self, graph, lon: float, lat: float) -> tuple[int, float]:
        node = min(graph, key=lambda n: (WGS84.inv(*self.position[n], lon, lat)[2], n))
        return node, WGS84.inv(*self.position[node], lon, lat)[2]


def _drivable(tags: dict) -> bool:
    # Any level of the OSM access hierarchy that bars the road leaves it out.
    blocked = ("no", "private")
    return all(tags.get(key) not in blocked for key in ("access", "vehicle", "motor_vehicle", "motorcar"))


def shortest_path(graph, start: int, end: int) -> tuple[list[int], list[int]]:
    """Node list and, for each step, the ID of the way it runs along."""
    best, previous, queue = {start: 0.0}, {}, [(0.0, start)]
    while queue:
        distance, node = heapq.heappop(queue)
        if node == end:
            break
        if distance > best[node]:
            continue
        for neighbour, metres, way in graph[node]:
            if distance + metres < best.get(neighbour, float("inf")):
                best[neighbour] = distance + metres
                previous[neighbour] = (node, way)
                heapq.heappush(queue, (distance + metres, neighbour))
    if end not in best:
        raise SystemExit(f"no connected road between OSM nodes {start} and {end}")
    nodes, ways = [end], []
    while nodes[-1] != start:
        node, way = previous[nodes[-1]]
        nodes.append(node)
        ways.append(way)
    return nodes[::-1], ways[::-1]


def trace_route(osm: Osm, config: dict):
    """Follow the configured waypoints along real roads."""
    order = [w["waypoint_id"] for w in config["waypoints"]]
    graphs, section_of_leg, snaps = {}, {}, {}
    for section in config["sections"]:
        graph = osm.edges(section["required_ref"])
        first, last = order.index(section["from"]), order.index(section["to"])
        for i in range(first, last):
            graphs[i], section_of_leg[i] = graph, section["section"]
        # A waypoint shared by two sections snaps to the later, more specific road.
        for waypoint in config["waypoints"][first : last + 1]:
            place = osm.places[waypoint["osm_place_node"]]
            snaps[waypoint["waypoint_id"]] = osm.snap(graph, place["lon"], place["lat"])

    nodes, ways, sections = [snaps[order[0]][0]], [], []
    for i, (a, b) in enumerate(zip(order, order[1:])):
        leg_nodes, leg_ways = shortest_path(graphs[i], snaps[a][0], snaps[b][0])
        nodes += leg_nodes[1:]
        ways += leg_ways
        sections += [section_of_leg[i]] * len(leg_ways)
    return nodes, ways, sections, snaps


def build_content(osm: Osm, config: dict, nodes, sections, snaps) -> dict:
    """The versioned part: geometry, waypoints, segments and samples."""
    points = [osm.position[n] for n in nodes]
    chainage, total = [0], 0.0
    for a, b in zip(points, points[1:]):
        total += WGS84.inv(*a, *b)[2]
        chainage.append(round(total * 1000))  # Round the running total, never each step.
    e7 = [(round(lon * 1e7), round(lat * 1e7)) for lon, lat in points]

    waypoints = [
        {"waypoint_id": w["waypoint_id"], "name": w["name"], "vertex": nodes.index(snaps[w["waypoint_id"]][0])}
        for w in config["waypoints"]
    ]

    cuts = [waypoints[0]["vertex"]]
    for before, after in zip(waypoints, waypoints[1:]):
        first, last = before["vertex"], after["vertex"]
        length = chainage[last] - chainage[first]
        parts = max(1, round(length / 1000 / config["segment_target_m"]))
        for part in range(1, parts):
            # Cut at the mapped node nearest the even split, so no point is invented.
            goal = chainage[first] + length * part // parts
            cuts.append(min(range(first + 1, last), key=lambda v: abs(chainage[v] - goal)))
        cuts.append(last)

    segments, samples = [], []
    for number, (first, last) in enumerate(zip(cuts, cuts[1:]), start=1):
        segment_id = f"r{config['revision']}.s{number:03d}"
        segments.append(
            {"segment_id": segment_id, "section": sections[first], "first_vertex": first, "last_vertex": last}
        )
        start, length = chainage[first], chainage[last] - chainage[first]
        count = max(1, round(length / 1000 / config["sample_spacing_m"]))
        edges = [start + length * k // count for k in range(count + 1)]
        for low, high in zip(edges, edges[1:]):
            centre = (low + high) // 2
            lon, lat = _between(e7, chainage, first, last, centre)
            samples.append([segment_id, centre, lon, lat, high - low])

    return {
        "format": FORMAT,
        "corridor_id": config["corridor_id"],
        "revision": config["revision"],
        "crs": "EPSG:4326",
        "vertices": [[lon, lat, c, n] for (lon, lat), c, n in zip(e7, chainage, nodes)],
        "waypoints": waypoints,
        "segments": segments,
        "samples": samples,
    }


def _between(e7, chainage, first, last, target):
    """The point at `target` on the mapped line between two neighbouring nodes."""
    after = next(v for v in range(first + 1, last + 1) if chainage[v] >= target)
    before = after - 1
    share = (target - chainage[before]) / (chainage[after] - chainage[before])
    return tuple(round(a + (b - a) * share) for a, b in zip(e7[before], e7[after]))


def run_checks(osm: Osm, config: dict, content: dict, nodes, ways, sections, snaps) -> list[dict]:
    real_steps = {
        frozenset(step) for w in osm.ways.values() for step in zip(w["nodes"], w["nodes"][1:])
    }
    used = {w: osm.ways[w]["tags"] for w in ways}
    refs = {s["section"]: s["required_ref"] for s in config["sections"]}
    chainage = [v[2] for v in content["vertices"]]
    lengths = [chainage[s["last_vertex"]] - chainage[s["first_vertex"]] for s in content["segments"]]
    gaps = [b - a for a, b in zip(chainage, chainage[1:])]
    order = [w["vertex"] for w in content["waypoints"]]
    worst = max(snaps.values(), key=lambda s: s[1])[1]
    low, high = config["segment_min_m"] * 1000, config["segment_max_m"] * 1000

    def wrong_ref(way, section):
        return refs[section] and refs[section] not in used[way].get("ref", "").split(";")

    results = [
        ("every_step_is_an_osm_road", all(frozenset(s) in real_steps for s in zip(nodes, nodes[1:])),
         f"{len(nodes) - 1} steps, longest {max(gaps) / 1000:.1f} m"),
        ("no_node_visited_twice", len(set(nodes)) == len(nodes), f"{len(nodes)} nodes"),
        ("waypoints_in_order", order == sorted(set(order)) and order[0] == 0 and order[-1] == len(nodes) - 1,
         " > ".join(w["waypoint_id"] for w in content["waypoints"])),
        ("waypoints_near_the_road", worst <= config["snap_tolerance_m"],
         f"farthest {worst:.0f} m, limit {config['snap_tolerance_m']} m"),
        ("section_roads_have_required_ref", not any(wrong_ref(w, s) for w, s in zip(ways, sections)),
         "every step of the NH5 section is tagged NH5"),
        ("usable_in_both_directions", all(t.get("oneway", "no") == "no" for t in used.values()),
         f"{len(used)} ways, none tagged one-way"),
        ("segment_lengths_in_range", all(low <= x <= high for x in lengths),
         f"{len(lengths)} segments, {min(lengths) / 1000:.0f} to {max(lengths) / 1000:.0f} m"),
        ("lengths_conserved", sum(lengths) == chainage[-1] == sum(s[4] for s in content["samples"]),
         "segments and samples both add up to the route length"),
    ]
    return [{"check": name, "passed": bool(ok), "detail": detail} for name, ok, detail in results]


def describe_ways(osm: Osm, content: dict, ways, sections) -> list[dict]:
    """The named roads used, in driving order, with where each one starts and ends."""
    rows = []
    for i, (way, section) in enumerate(zip(ways, sections)):
        start, end = content["vertices"][i][2] / 1000, content["vertices"][i + 1][2] / 1000
        if rows and (rows[-1]["osm_way_id"], rows[-1]["section"]) == (way, section):
            rows[-1]["to_m"] = end
            continue
        source = osm.ways[way]
        tags = {k: source["tags"][k] for k in WAY_TAGS if k in source["tags"]}
        rows.append(
            {"osm_way_id": way, "version": source["version"], "edited": source["timestamp"],
             "section": section, "from_m": start, "to_m": end, "tags": tags}
        )
    return rows


def compare_bypass(osm: Osm, config: dict, snaps, city_m: float):
    """The length of the NH-5 bypass alone. scripts/compare_bypass.py compares like with like."""
    graph = osm.edges("NH5")
    place = osm.places[config["waypoints"][0]["osm_place_node"]]
    start, gap = osm.snap(graph, place["lon"], place["lat"])
    nodes, ways = shortest_path(graph, start, snaps["DHALLI"][0])
    bypass_m = osm.length(nodes)
    return set(ways), {
        "what": "NH-5 only, from its nearest point to the Shimla place node, to Dhalli",
        "starts_from_shimla_place_node_m": round(gap),
        "bypass_to_dhalli_m": round(bypass_m, 1),
        "city_road_to_dhalli_m": round(city_m, 1),
        "note": "These two lengths start at different places. For a comparison from one start, see docs/evidence/m2-bypass.json.",
    }


def extract(osm: Osm, keep: set[int], config: dict) -> dict:
    """Only the ways and place nodes this version relies on."""
    places = [osm.places[w["osm_place_node"]] for w in config["waypoints"]]
    return {
        "licence": "Open Database License (ODbL) 1.0",
        "attribution": "© OpenStreetMap contributors, https://www.openstreetmap.org/copyright",
        "osm3s": {"timestamp_osm_base": osm.base},
        "elements": [
            {
                "type": "way", "id": w["id"], "version": w["version"], "timestamp": w["timestamp"],
                "tags": {k: w["tags"][k] for k in WAY_TAGS if k in w["tags"]},
                "nodes": w["nodes"],
                "geometry": [{"lat": p["lat"], "lon": p["lon"]} for p in w["geometry"]],
            }
            for w in (osm.ways[i] for i in sorted(keep))
        ]
        + [
            {
                "type": "node", "id": p["id"], "version": p["version"], "timestamp": p["timestamp"],
                "lat": p["lat"], "lon": p["lon"],
                "tags": {k: p["tags"][k] for k in ("name", "place") if k in p["tags"]},
            }
            for p in places
        ],
    }


def build(osm: Osm, config: dict):
    """Returns route.json bytes, the manifest body and the source extract."""
    nodes, ways, sections, snaps = trace_route(osm, config)
    content = build_content(osm, config, nodes, sections, snaps)
    checks = run_checks(osm, config, content, nodes, ways, sections, snaps)
    failed = [c for c in checks if not c["passed"]]
    if failed:
        raise SystemExit("route rejected:\n" + "\n".join(f"  {c['check']}: {c['detail']}" for c in failed))

    chainage = [v[2] for v in content["vertices"]]
    at = {w["waypoint_id"]: chainage[w["vertex"]] / 1000 for w in content["waypoints"]}
    order = list(at)
    bypass_ways, bypass = compare_bypass(osm, config, snaps, at["DHALLI"])
    source = extract(osm, set(ways) | bypass_ways, config)
    section_of_leg = {
        a: next(s["section"] for s in content["segments"] if s["first_vertex"] == w["vertex"])
        for a, w in zip(order, content["waypoints"][:-1])
    }
    roads = describe_ways(osm, content, ways, sections)
    early_nh5 = sum(
        r["to_m"] - r["from_m"] for r in roads
        if r["section"] == "CITY_APPROACH" and "NH5" in r["tags"].get("ref", "").split(";")
    )
    tunnels = [r for r in roads if r["tags"].get("tunnel") == "yes"]

    manifest = {
        "method": {
            "path": "shortest connected path over OSM main roads between consecutive waypoints; NH5-tagged ways only after Dhalli",
            "length": "WGS84 geodesic between neighbouring OSM nodes, measured horizontally",
            "waypoints": "OSM place node snapped to the nearest OSM node on the road",
            "tool": f"pyproj {pyproj_version}",
        },
        "measurements": {
            "route_length_m": chainage[-1] / 1000,
            "legs": [
                {"from": a, "to": b, "section": section_of_leg[a], "length_m": round(at[b] - at[a], 3)}
                for a, b in zip(order, order[1:])
            ],
            "waypoints": [
                {
                    "waypoint_id": w["waypoint_id"], "chainage_m": at[w["waypoint_id"]],
                    "road_lon_lat": list(osm.position[snaps[w["waypoint_id"]][0]]),
                    "road_osm_node": snaps[w["waypoint_id"]][0],
                    "place_osm_node": w["osm_place_node"],
                    "snap_distance_m": round(snaps[w["waypoint_id"]][1], 1),
                }
                for w in config["waypoints"]
            ],
            "vertices": len(nodes), "segments": len(content["segments"]), "samples": len(content["samples"]),
        },
        "checks": checks,
        "bypass_comparison": bypass,
        "roads": roads,
        "limitations": [
            "Distances are horizontal. Slopes make the driven distance slightly longer.",
            f"The city approach ends at Dhalli. Its last {early_nh5:.0f} m are already tagged NH5 in OSM.",
            f"OSM tags {len(tunnels)} short tunnels, {sum(t['to_m'] - t['from_m'] for t in tunnels):.0f} m in total. Terrain shade is not implemented yet, so nothing treats them specially.",
            "One-way and access rules come from OSM tags only. Local traffic orders were not checked.",
        ],
    }
    return encode(content), manifest, source


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--from-extract", action="store_true")
    parser.add_argument("--refresh-manifest", action="store_true", help="rewrite the manifest of an unchanged route")
    args = parser.parse_args()

    extract_path = ROUTES / "source" / f"osm-{CORRIDOR['corridor_id']}-r{CORRIDOR['revision']}.json"
    source_path = extract_path if args.from_extract else RAW / "osm-corridor.json"
    data, body, source = build(Osm(json.loads(source_path.read_text(encoding="utf-8"))), CORRIDOR)
    version = version_of(data)

    others = [p.name for p in ROUTES.glob(f"{CORRIDOR['corridor_id']}-r{CORRIDOR['revision']}-*") if p.name != version]
    if others:
        raise SystemExit(f"{others[0]} already uses this revision. Raise `revision` in config/corridor.json.")

    folder: Path = ROUTES / version
    if (folder / "route.json").exists() and not args.refresh_manifest:
        load_route(folder)
        print(version, "already built and verified")
        return

    extract_path.parent.mkdir(parents=True, exist_ok=True)
    compact = json.dumps(source, separators=(",", ":"), ensure_ascii=False) + "\n"
    extract_path.write_text(compact, encoding="utf-8", newline="\n")
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "route.json").write_bytes(data)
    write_json(
        folder / "manifest.json",
        {
            "format": MANIFEST_FORMAT,
            "route_version": version,
            "content_sha256": sha256(data),
            "build_settings_sha256": settings_digest(CORRIDOR),
            "built_utc": now_utc(),
            "source": {
                "name": "OpenStreetMap",
                "licence": source["licence"],
                "attribution": source["attribution"],
                "osm_data_as_of_utc": source["osm3s"]["timestamp_osm_base"],
                "extract": f"data/route/source/{extract_path.name}",
                "extract_sha256": sha256(extract_path.read_bytes()),
            },
            **body,
        },
    )
    pin = sha256((folder / "manifest.json").read_bytes())
    write_json(ROUTES / "current.json", {"route_version": version, "manifest_sha256": pin})
    load_route(folder)
    print(version)


if __name__ == "__main__":
    main()
