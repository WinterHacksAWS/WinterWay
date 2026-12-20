"""AP-09, AT-06, AT-07: the road search follows mapped roads in allowed directions, the same way every time."""

import json
import random
import subprocess
import sys
import time
from pathlib import Path

import pytest

from backend.domain.road_search import Graph, Locator, distance_m, search
from backend.io.area_asset import current_area, load_settings
from tests.make_tiny_area import FIXTURE

ROOT = Path(__file__).resolve().parents[1]
SETTINGS = load_settings()
CLASSES = tuple(SETTINGS["road"]["classes"])
SPEEDS = SETTINGS["road"]["choice_speeds_kmh"]
REAL = ROOT / "data" / "areas"


@pytest.fixture(scope="module")
def tiny():
    area = current_area(FIXTURE, CLASSES)
    graph = Graph(area.network, SPEEDS)
    return area, graph, Locator(area.network, graph.connected)


def ends(locator, lon, lat):
    return {n: int(d * 1000 * 3600 // 25) for d, n in locator.nearest_nodes(lon, lat, 8, 2500)}


def labels(area, path):
    seen = []
    for cell in path.cells:
        label = area.network.text(area.network.label[cell])
        if not seen or seen[-1] != label:
            seen.append(label)
    return seen


def high(area, limit_m=3000):
    def blocked(cell):
        height = area.terrain(cell).height_cm
        return height is not None and height > limit_m * 100 and not area.network.tunnel[cell]
    return blocked


AVALON, CEDAR, DELTA = (76.5005, 32.0008), (76.7004, 31.9995), (76.7002, 32.1003)


def test_the_tiny_area_gives_the_expected_roads(tiny):
    area, graph, locator = tiny
    path = search(graph, ends(locator, *AVALON), ends(locator, *CEDAR))
    assert labels(area, path) == ["TR-1", "PR-2"]
    assert 18_500_000 < path.length_mm < 19_000_000  # 0.2 degrees of longitude at 32 N is 18.9 km
    assert path.length_mm == sum(area.network.length_mm[c] for c in path.cells)
    # The road over the pass is quicker; with a limit of 3,000 m the low road round it is found.
    over = search(graph, ends(locator, *CEDAR), ends(locator, *DELTA))
    assert labels(area, over) == ["SR-3"]
    assert max(area.terrain(c).height_cm or 0 for c in over.cells) > 300_000
    low = search(graph, ends(locator, *CEDAR), ends(locator, *DELTA), high(area))
    assert labels(area, low) == ["Low Road"] and low.length_mm > over.length_mm


def test_every_step_exists_and_goes_the_allowed_way(tiny):
    area, graph, locator = tiny
    network = area.network
    for there, back in ((AVALON, DELTA), (DELTA, AVALON)):
        path = search(graph, ends(locator, *there), ends(locator, *back))
        for (a, b), cell, forward in zip(zip(path.nodes, path.nodes[1:]), path.cells, path.forward):
            assert (network.a[cell], network.b[cell]) == ((a, b) if forward else (b, a))
            assert forward or not network.oneway[cell]


def test_the_divided_road_is_driven_on_the_right_carriageway(tiny):
    area, graph, locator = tiny
    east = search(graph, ends(locator, *AVALON), ends(locator, *CEDAR))
    west = search(graph, ends(locator, *CEDAR), ends(locator, *AVALON))
    east_ways = {area.network.way[c] for c in east.cells}
    west_ways = {area.network.way[c] for c in west.cells}
    assert 102 in east_ways and 103 not in east_ways
    assert 103 in west_ways and 102 not in west_ways


def test_a_place_on_the_wrong_side_of_a_divided_road_still_starts_well(tiny):
    """The nearest cut point is on the westbound carriageway; driving east must not start with a U-turn."""
    area, graph, locator = tiny
    place = (76.560, 32.0004)  # just north of the westbound carriageway
    nearest = locator.nearest_nodes(*place, 1, 2500)[0][1]
    path = search(graph, ends(locator, *place), ends(locator, *CEDAR))
    assert area.network.way[path.cells[0]] == 102 or path.nodes[0] != nearest
    assert path.length_mm < 14_500_000


def test_no_path_gives_none(tiny):
    area, graph, locator = tiny
    assert search(graph, ends(locator, *AVALON), {}) is None
    everything = lambda cell: True  # noqa: E731
    assert search(graph, ends(locator, *AVALON), ends(locator, *CEDAR), everything) is None


def test_ties_are_settled_by_cut_point_number():
    """Two equal roads between the same two points: the one through the lower cut point number wins."""
    from array import array
    from types import SimpleNamespace

    network = SimpleNamespace(
        classes=("primary",), nodes=4, cells=4,
        a=array("i", [0, 0, 1, 2]), b=array("i", [2, 1, 3, 3]),
        length_mm=array("i", [1000] * 4), road_class=array("b", [0] * 4), oneway=array("b", [0] * 4),
        lon_e7=array("i", [0, 10, 10, 20]), lat_e7=array("i", [0, 10, -10, 0]),
    )
    network.position = lambda n: (network.lon_e7[n] / 1e7, network.lat_e7[n] / 1e7)
    path = search(Graph(network, {"primary": 40}), {0: 0}, {3: 0})
    assert path.nodes == (0, 1, 3)


SCRIPT = """
import json, sys
sys.path.insert(0, {root!r})
from backend.domain.road_search import Graph, Locator, search
from backend.io.area_asset import current_area, load_settings
s = load_settings()
area = current_area(__import__('pathlib').Path({folder!r}), tuple(s['road']['classes']))
g = Graph(area.network, s['road']['choice_speeds_kmh']); loc = Locator(area.network, g.connected)
e = lambda p: {{n: int(d * 1000 * 3600 // 25) for d, n in loc.nearest_nodes(*p, 8, 2500)}}
out = []
for a, b in {pairs!r}:
    p = search(g, e(a), e(b))
    out.append([p.nodes[0], p.nodes[-1], list(p.cells)] if p else None)
print(json.dumps(out))
"""


def run_elsewhere(folder: Path, pairs: list) -> list:
    code = SCRIPT.format(root=str(ROOT), folder=str(folder), pairs=pairs)
    return json.loads(subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True).stdout)


def test_the_same_request_gives_the_same_road_in_two_processes():
    pairs = [(AVALON, CEDAR), (CEDAR, AVALON), (DELTA, AVALON), ((76.58, 32.03), DELTA)]
    first, second = run_elsewhere(FIXTURE, pairs), run_elsewhere(FIXTURE, pairs)
    assert first == second and None not in first


def real_area():
    if not (REAL / "current.json").exists():
        pytest.skip("no built area in data/areas (python -m scripts.build_area)")
    area = current_area(REAL, CLASSES)
    graph = Graph(area.network, SPEEDS)
    return area, graph, Locator(area.network, graph.connected)


def random_trips(area, count, seed=20261220):
    """Pairs of cut points inside the area, 2 to 150 km apart in a straight line."""
    rng = random.Random(seed)
    inside = [n for n in range(area.network.nodes) if area.network.inside[n]]
    pairs = []
    while len(pairs) < count:
        a, b = rng.choice(inside), rng.choice(inside)
        d = distance_m(*area.network.position(a), *area.network.position(b))
        if 2_000 < d < 120_000:
            pairs.append((area.network.position(a), area.network.position(b)))
    return pairs


def test_200_random_roads_follow_the_map_and_take_under_half_a_second():
    area, graph, locator = real_area()
    network = area.network
    slowest = 0.0
    for there, back in random_trips(area, 200):
        started = time.perf_counter()
        path = search(graph, ends(locator, *there), ends(locator, *back))
        slowest = max(slowest, time.perf_counter() - started)
        assert path is not None
        for (a, b), cell, forward in zip(zip(path.nodes, path.nodes[1:]), path.cells, path.forward):
            assert (network.a[cell], network.b[cell]) == ((a, b) if forward else (b, a))
            assert forward or not network.oneway[cell]
            assert network.classes[network.road_class[cell]] in CLASSES
    assert slowest < 0.5, slowest


def test_real_roads_are_the_same_in_two_processes():
    area, _, _ = real_area()
    pairs = random_trips(area, 20, seed=7)
    assert run_elsewhere(REAL, pairs) == run_elsewhere(REAL, pairs)


def test_a_piece_without_a_height_is_never_counted_as_a_lower_road():
    """Review AP-21: the lower road (AD-6) avoids pieces whose height is unknown; tunnels never count."""
    from types import SimpleNamespace

    from backend.io.area_route import high_cells

    heights = {0: 250_000, 1: None, 2: 310_000, 3: None}
    tunnel = {0: False, 1: False, 2: False, 3: True}
    area = SimpleNamespace(terrain=lambda c: SimpleNamespace(height_cm=heights[c]), network=SimpleNamespace(tunnel=tunnel))
    blocked = high_cells(SimpleNamespace(limits={"high_road_m": 3000}, area=area))
    assert [blocked(c) for c in range(4)] == [False, True, True, False]


def test_knowing_there_is_no_lower_road_never_changes_the_answer():
    """The connected parts only save a search that would find nothing."""
    import random
    from pathlib import Path

    from backend.io.area_route import high_cells, load_index

    index = load_index(Path(__file__).parents[1] / "data" / "areas")
    is_high = high_cells(index)
    cells = random.Random(3).sample(range(index.area.network.cells), 2000)
    assert all(index.low.blocked[c] == is_high(c) for c in cells)
    nodes = [n for n in range(index.area.network.nodes) if index.graph.connected[n]]
    pick, apart = random.Random(5), 0
    for a, b in (pick.sample(nodes, 2) for _ in range(60)):
        if not index.low.may_connect([a], [b]):
            apart += 1
            assert search(index.graph, {a: 0}, {b: 0}, index.low.blocked.__getitem__) is None
    assert apart  # Otherwise this checked nothing.
