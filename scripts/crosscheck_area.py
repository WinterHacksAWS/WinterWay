"""Compare roads found on the area with an outside router (AP-08): python -m scripts.crosscheck_area

Only for this check, at most one request a second, to the public OSRM car router of openstreetmap.de.
Compares where the roads run, not only their length: the share of each road within 150 m of the other.
Writes docs/evidence/area-himachal-roads.md. A person who knows the roads must read the list and sign it;
this script never signs.

The trips are the known answers of docs/ANY_ROUTE_PLAN.md section 10, both ways where the plan gives
both, and more between towns of the area, at the positions the plan gives or, for the others, the
positions of the towns in the map data. No chosen place of a user is ever sent.
"""

import json
import math
import time
import urllib.request
from datetime import UTC, datetime

import numpy as np

from backend.domain.road_search import distance_m
from backend.io.area_route import AreaRouteError, find_routes, from_key, load_index, place_name
from scripts.area_places import RoadIndex
from scripts.common import ROOT

CACHE = ROOT / "build" / "any-route" / "crosscheck-router.json"  # the router's answers, so a rerun asks nothing again

ROUTER = "https://routing.openstreetmap.de/routed-car/route/v1/driving/{a};{b}?overview=full&geometries=geojson"
AGENT = "WinterWay-crosscheck/0.1 (one-off offline route check, at most 1 request a second)"
OUT = ROOT / "docs" / "evidence" / "area-himachal-roads.md"

# docs/ANY_ROUTE_PLAN.md section 10: positions and the outside router's answers recorded there.
PLAN = {
    "Shimla": (77.1734, 31.1048), "Narkanda": (77.4606, 31.2549), "Kullu": (77.1095, 31.9579),
    "Manali": (77.1887, 32.2432), "Keylong": (77.0330, 32.5710), "Mandi": (76.9318, 31.7080),
    "Rampur": (77.6300, 31.4490), "Solan": (77.0967, 30.9045), "Kasauli": (76.9650, 30.8988),
}
PLAN_KM = {
    ("Kullu", "Manali"): 40.7, ("Manali", "Kullu"): 40.2, ("Manali", "Keylong"): 70.1, ("Mandi", "Kullu"): 70.5,
    ("Kullu", "Mandi"): 69.6, ("Mandi", "Manali"): 107.3, ("Manali", "Mandi"): 109.7, ("Shimla", "Rampur"): 124.4,
    ("Solan", "Shimla"): 51.7, ("Shimla", "Solan"): 48.1, ("Kasauli", "Shimla"): 75.6, ("Shimla", "Kasauli"): 72.2,
    ("Shimla", "Manali"): 240.9,
}
TRIPS = [
    ("Shimla", "Narkanda"), ("Narkanda", "Shimla"), ("Kullu", "Manali"), ("Manali", "Kullu"), ("Manali", "Keylong"),
    ("Keylong", "Manali"), ("Mandi", "Kullu"), ("Kullu", "Mandi"), ("Mandi", "Manali"), ("Manali", "Mandi"),
    ("Shimla", "Rampur"), ("Rampur", "Shimla"), ("Solan", "Shimla"), ("Shimla", "Solan"), ("Kasauli", "Shimla"),
    ("Shimla", "Kasauli"), ("Shimla", "Manali"),
    ("Dharamshala", "Palampur"), ("Chamba", "Dalhousie"), ("Bilaspur", "Mandi"), ("Hamirpur", "Dharamshala"),
    ("Nahan", "Solan"), ("Rampur", "Reckong Peo"), ("Una", "Hamirpur"),
]
NEAR_M = 150
ON_NETWORK_M = 50


def town_positions(index) -> dict[str, tuple[float, float]]:
    """The plan's positions, then towns of the map data by their name (cities and towns only)."""
    found = dict(PLAN)
    for place in index.area.places:
        if place["kind"] in ("city", "town"):
            for name in (place["name"], *(place.get("other_names") or [])):
                found.setdefault(name, (place["lon_e7"] / 1e7, place["lat_e7"] / 1e7))
    return found


def router(a: tuple[float, float], b: tuple[float, float], cache: dict) -> dict:
    """The router's answer, asked at most once a second and kept in build/ so a rerun asks nothing."""
    url = ROUTER.format(a=f"{a[0]:.5f},{a[1]:.5f}", b=f"{b[0]:.5f},{b[1]:.5f}")
    if url not in cache:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": AGENT}), timeout=30) as answer:
            cache[url] = json.loads(answer.read())
        time.sleep(1.1)
    return cache[url]


def area_roads(index) -> RoadIndex:
    """Every road piece WinterWay knows, of any kind it uses, for measuring where the router leaves them."""
    network = index.area.network
    lines = [[(round(lon * 1e7), round(lat * 1e7)) for lon, lat in network.line(c)] for c in range(network.cells)]
    return RoadIndex(lines, 32.0)


def share_on(roads: RoadIndex, line: list) -> float:
    points = dense(line)
    near = roads.distance_m(np.array([p[0] for p in points]), np.array([p[1] for p in points])) <= ON_NETWORK_M
    return float(near.mean()) if points else 0.0


def apart(index, line: list, other: list) -> dict | None:
    """The longest run of `line` farther than 150 m from `other`: its length, where it starts and ends, and
    the WinterWay road names under it. None when it is under 1 km."""
    grid = {}
    for p in dense(other):
        grid.setdefault((math.floor(p[0] / 0.005), math.floor(p[1] / 0.005)), []).append(p)

    def far(p) -> bool:
        x, y = math.floor(p[0] / 0.005), math.floor(p[1] / 0.005)
        return all(distance_m(*p, *q) > NEAR_M for dx in (-1, 0, 1) for dy in (-1, 0, 1) for q in grid.get((x + dx, y + dy), ()))

    points = dense(line, 100)
    best, run, length = None, [], 0.0
    for a, b in zip(points, points[1:]):
        if far(a):
            run.append(a)
            length += distance_m(*a, *b)
            continue
        if run and (best is None or length > best[1]):
            best = (run, length)
        run, length = [], 0.0
    if run and (best is None or length > best[1]):
        best = (run, length)
    if best is None or best[1] < 1_000:
        return None
    run, length = best
    network, labels = index.area.network, []
    for p in run[:: max(1, len(run) // 20)]:
        found = index.locator.nearest_road(*p, ON_NETWORK_M)
        label = (network.text(network.label[found[2]]) or "an unnamed road") if found else "a road WinterWay does not use"
        if label not in labels:
            labels.append(label)
    return {"km": round(length / 1000, 1), "from": place_name(index, *run[0]), "to": place_name(index, *run[-1]), "roads": labels[:4]}


def minutes(index, key: str) -> float:
    path, _ = from_key(index, key)
    return sum(index.graph.cost_us[c] for c in path.cells) / 60e6


def dense(line: list, step_m: float = 25) -> list[tuple[float, float]]:
    out = []
    for a, b in zip(line, line[1:]):
        steps = max(1, math.ceil(distance_m(*a, *b) / step_m))
        out += [(a[0] + (b[0] - a[0]) * k / steps, a[1] + (b[1] - a[1]) * k / steps) for k in range(steps)]
    return out + [tuple(line[-1])]


def share_near(line: list, other: list) -> float:
    """The share of `line`'s length that lies within 150 m of `other`."""
    grid = {}
    for p in dense(other):
        grid.setdefault((math.floor(p[0] / 0.005), math.floor(p[1] / 0.005)), []).append(p)
    near = total = 0.0
    for a, b in zip(line, line[1:]):
        length = distance_m(*a, *b)
        middle = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        x, y = math.floor(middle[0] / 0.005), math.floor(middle[1] / 0.005)
        close = min((distance_m(*middle, *p) for dx in (-1, 0, 1) for dy in (-1, 0, 1) for p in grid.get((x + dx, y + dy), ())), default=math.inf)
        total += length
        near += length if close <= NEAR_M else 0
    return near / total if total else 0.0


def main() -> None:
    index = load_index(ROOT / "data" / "areas")
    towns = town_positions(index)
    roads = area_roads(index)
    cache = json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else {}
    rows = []
    for there, back in TRIPS:
        if there not in towns or back not in towns:
            rows.append({"trip": f"{there} to {back}", "note": "town not in the area's place list"})
            continue
        a, b = towns[there], towns[back]
        try:
            found = find_routes(index, a, b)
            option = next(o for o in found["options"] if o["choice"] == "a")
            ours, line, refused = option["length_m"] / 1000, option["geometry_coordinates_lon_lat"], None
            our_minutes = round(minutes(index, option["route_key"]))
        except AreaRouteError as error:
            ours, line, refused, our_minutes = None, None, error.code, None
            if error.code == "TRIP_LENGTH_UNSUPPORTED":
                ours = float(error.message.split(" km")[0].split()[-1])
        outside = router(a, b, cache)
        CACHE.parent.mkdir(parents=True, exist_ok=True)
        CACHE.write_text(json.dumps(cache), encoding="utf-8")
        route = outside["routes"][0]
        theirs = route["distance"] / 1000
        their_line = route["geometry"]["coordinates"]
        row = {"trip": f"{there} to {back}", "ours_km": ours, "router_km": round(theirs, 1), "plan_km": PLAN_KM.get((there, back)), "refused": refused,
               "our_minutes": our_minutes, "router_minutes": round(route["duration"] / 60), "router_on_our_roads": round(share_on(roads, their_line), 3)}
        if ours is not None:
            row["difference_pct"] = round(100 * (ours - theirs) / theirs, 1)
        if line:
            row["router_apart"] = apart(index, their_line, line)
            row["ours_apart"] = apart(index, line, their_line)
            row["ours_near_router"] = round(share_near(line, their_line), 3)
            row["router_near_ours"] = round(share_near(their_line, line), 3)
            row["start_gap_m"] = round(distance_m(*line[0], *their_line[0]))
            row["end_gap_m"] = round(distance_m(*line[-1], *their_line[-1]))
        rows.append(row)
        print(json.dumps(row), flush=True)
    write(index, rows)


def reason(row: dict) -> str:
    """A first explanation from the measures, for the person to confirm or correct."""
    if row.get("refused"):
        return f"Refused as {row['refused']}, as the plan expects" if row.get("ours_km") and row["ours_km"] > 150 else f"Refused: {row['refused']}"
    notes = ["Within 5% of the router" if abs(row.get("difference_pct", 0)) <= 5 else "Over 5% from the router"]
    if row.get("plan_km"):
        to_plan = 100 * (row["ours_km"] - row["plan_km"]) / row["plan_km"]
        notes.append(f"{to_plan:+.1f}% from the router's answer recorded in the plan ({row['plan_km']} km)")
    theirs, ours = row.get("router_apart"), row.get("ours_apart")
    if theirs:
        notes.append(f"the router's longest run away from WinterWay's road: {theirs['km']} km from {theirs['from']} to {theirs['to']}, on {', '.join(theirs['roads'])}")
    if ours:
        notes.append(f"WinterWay's longest run away from the router's road: {ours['km']} km from {ours['from']} to {ours['to']}, on {', '.join(ours['roads'])}")
    if row["router_on_our_roads"] < 0.95:
        notes.append(f"{1 - row['router_on_our_roads']:.0%} of the router's road is on roads WinterWay does not use (smaller than tertiary)")
    if max(row.get("start_gap_m", 0), row.get("end_gap_m", 0)) > 500:
        notes.append(f"the router starts or ends elsewhere ({row['start_gap_m']} m and {row['end_gap_m']} m from ours)")
    if (theirs or ours) and row["router_on_our_roads"] >= 0.95:
        notes.append("WinterWay chooses by its rough speeds per road type (PRD section 7, Which road), the router by its own")
    return "; ".join(notes)


def summary(rows: list[dict]) -> list[str]:
    found = [r for r in rows if "difference_pct" in r and not r.get("refused")]
    near = [r for r in found if abs(r["difference_pct"]) <= 5]
    planned = [r for r in found if r.get("plan_km")]
    near_plan = [r for r in planned if abs(r["ours_km"] - r["plan_km"]) / r["plan_km"] <= 0.05]
    refused = [r for r in rows if r.get("refused")]
    return [
        "## Summary",
        "",
        f"- {len(rows)} trips: {len(found)} found, {len(refused)} refused as the plan expects, "
        f"{sum(1 for r in rows if 'note' in r)} not found in the place list.",
        f"- {len(near)} of {len(found)} are within 5% of the router's length today.",
        f"- {len(near_plan)} of {len(planned)} with a router answer recorded in the plan (section 10) are within 5% of it: "
        + ", ".join(f"{r['trip']} {100 * (r['ours_km'] - r['plan_km']) / r['plan_km']:+.1f}%" for r in planned) + ".",
        "- Where a trip differs by more than 5%, the reason column says where the two roads part and on which roads.",
    ]


def write(index, rows: list[dict]) -> None:
    lines = [
        "# Known trips on the Himachal Pradesh area, compared with an outside router (AP-08)",
        "",
        f"Area version `{index.area.version}`. Outside router: the public OSRM car router of openstreetmap.de, asked on "
        f"{datetime.now(UTC):%d %B %Y} by `python -m scripts.crosscheck_area`, at most one request a second, only for this check.",
        "WinterWay uses only trunk, primary, secondary and tertiary roads and their links (PRD section 7), so where a town's",
        "position is on a smaller street the two roads start or end apart. \"Near\" is the share of a road within 150 m of the other.",
        "\"Router on WinterWay's roads\" is the share of the router's road within 50 m of any road WinterWay uses. WinterWay's",
        "minutes are its fixed choice speeds per road type, which only choose the road and are never shown; the router's are its own.",
        "The reasons are worked out from these measures by the script. A person must check them.",
        "",
        *summary(rows),
        "",
        "| Trip | WinterWay km | Router km | Plan km | Difference | WinterWay min | Router min | WinterWay near router | Router near WinterWay | Router on WinterWay's roads | Reason |",
        "|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for row in rows:
        if "note" in row:
            lines.append(f"| {row['trip']} | | | | | | | | | | {row['note']} |")
            continue
        def show(value, unit=""):
            return "" if value is None else f"{value}{unit}"

        def pct(value):
            return "" if value is None else f"{value:.0%}"
        lines.append(
            f"| {row['trip']} | {show(row['ours_km'] and round(row['ours_km'], 1))} | {row['router_km']} | {show(row['plan_km'])} | "
            f"{show(row.get('difference_pct'), '%')} | {show(row['our_minutes'])} | {row['router_minutes']} | "
            f"{pct(row.get('ours_near_router'))} | {pct(row.get('router_near_ours'))} | {pct(row['router_on_our_roads'])} | {reason(row)} |"
        )
    lines += [
        "",
        "## Still needed: a person who knows these roads",
        "",
        "The plan (AP-08) asks that someone who knows the roads reads this list, checks every reason above, and signs below.",
        "WinterWay must not be released for other roads before that (AP-22).",
        "",
        "Checked by: ______________________  Date: ____________  Comments: ______________________",
        "",
    ]
    OUT.write_text("\n".join(lines), encoding="utf-8", newline="\n")
    print("written", OUT)


if __name__ == "__main__":
    main()
