"""AP-04: which mapped roads are kept, which way they may be driven, and how they are cut."""

import math

import numpy as np
import pytest

from scripts.area_network import (
    Outline, build_network, car_allowed, chains, connected_part, cut, direction, geodesic_m, road_label, tunnel_kind,
)
from tests.make_tiny_area import OUTLINE, ways

E7 = 10_000_000


@pytest.mark.parametrize(("tags", "allowed"), [
    ({"highway": "primary"}, True),
    ({"highway": "primary", "access": "private"}, False),
    ({"highway": "primary", "access": "no", "motor_vehicle": "yes"}, True),
    ({"highway": "primary", "motorcar": "no", "access": "yes"}, False),
    ({"highway": "primary", "vehicle": "agricultural"}, False),
    ({"highway": "primary", "access": "destination"}, True),
    ({"highway": "primary", "area": "yes"}, False),
])
def test_roads_closed_to_cars_are_left_out(tags, allowed):
    assert car_allowed(tags) is allowed


@pytest.mark.parametrize(("tags", "way"), [
    ({}, 1), ({"oneway": "yes"}, 2), ({"oneway": "1"}, 2), ({"oneway": "-1"}, 3),
    ({"junction": "roundabout"}, 2), ({"junction": "roundabout", "oneway": "no"}, 1),
])
def test_direction(tags, way):
    assert direction(tags) == way


@pytest.mark.parametrize(("tags", "label"), [
    ({"ref": "NH3"}, "NH-3"), ({"ref": "NH 3"}, "NH-3"), ({"ref": "NH-3"}, "NH-3"),
    ({"ref": "NH3;NH21"}, "NH-3 / NH-21"), ({"ref": "MDR 29"}, "MDR-29"),
    ({"name": "Mall Road"}, "Mall Road"), ({"name": "x", "name:en": "Hill Road"}, "Hill Road"), ({}, None),
])
def test_road_labels(tags, label):
    assert road_label(tags) == label


def test_tunnels_tagged_or_only_named():
    assert tunnel_kind({"tunnel": "yes"}) == 1
    assert tunnel_kind({"tunnel": "building_passage"}) == 1
    assert tunnel_kind({"name": "Atal Tunnel"}) == 2
    assert tunnel_kind({"tunnel": "no", "name": "Main Road"}) == 0


def straight(start_lon, count, step_deg, lat=32.0, first_id=1):
    return [(round((start_lon + k * step_deg) * E7), round(lat * E7), first_id + k) for k in range(count)]


def test_cells_are_cut_at_map_points_and_keep_every_millimetre():
    points = straight(76.5, 30, 0.0004)  # map points about 38 m apart
    cells = cut(points, 250)
    assert all(c[0][2] and c[-1][2] for c in cells)  # cut only at map points
    lengths = [sum(geodesic_m(c)) for c in cells]
    assert all(lengths[i] <= 375 for i in range(len(cells)))
    assert all(lengths[i] >= 125 for i in range(len(cells) - 1))
    assert math.isclose(sum(lengths), sum(geodesic_m(points)), rel_tol=1e-9)
    assert [c[-1] for c in cells[:-1]] == [c[0] for c in cells[1:]]


def test_a_long_gap_between_map_points_is_cut_on_the_line():
    """The Atal Tunnel's map points are 8.6 km apart: the cells inside must still be about 250 m."""
    points = [straight(77.0, 1, 0)[0], (round(77.09 * E7), round(32.0 * E7), 2)]  # about 8.5 km
    cells = cut(points, 250)
    lengths = [sum(geodesic_m(c)) for c in cells]
    assert len(cells) == math.ceil(sum(geodesic_m(points)) / 250)
    assert max(lengths) <= 250 and min(lengths) > 240
    assert all(c[-1][2] == 0 for c in cells[:-1]) and cells[-1][-1][2] == 2


def test_ways_are_split_where_they_meet():
    a = [[1, 0, 0], [2, 10, 0], [3, 20, 0]]
    b = [[2, 10, 0], [4, 10, 10]]
    pieces = chains([[10, {}, a], [11, {}, b]])
    assert sorted((p["way"], [n[0] for n in p["nodes"]]) for p in pieces) == [(10, [1, 2]), (10, [2, 3]), (11, [2, 4])]


def test_only_the_part_that_reaches_everywhere_and_back_is_kept():
    pieces = [
        {"way": 1, "tags": {}, "nodes": [(1, 0, 0), (2, 0, 0)]},
        {"way": 2, "tags": {}, "nodes": [(2, 0, 0), (3, 0, 0)]},
        {"way": 3, "tags": {"oneway": "yes"}, "nodes": [(3, 0, 0), (4, 0, 0)]},  # a one-way dead end
        {"way": 4, "tags": {}, "nodes": [(8, 0, 0), (9, 0, 0)]},  # a loose bit
    ]
    kept, report = connected_part(pieces)
    assert [p["way"] for p in kept] == [1, 2] and report["components"] == 3


def test_the_outline_knows_inside_and_distance():
    outline = Outline(OUTLINE)
    lon = np.array([76.6, 76.77, 76.40, 76.76])
    lat = np.array([32.1, 32.1, 32.1, 32.0])
    assert list(outline.inside(lon, lat))[:3] == [True, False, False]
    distance = outline.distance_m(lon[:3], lat[:3])
    assert distance[1] == pytest.approx(0.01 * 111_320 * math.cos(math.radians(32.1)), abs=120)
    with pytest.raises(ValueError, match="not closed"):
        Outline([OUTLINE[0][:-1]])


def test_the_margin_keeps_a_road_that_leaves_the_area_briefly_and_drops_one_far_away():
    far = [999, {"highway": "tertiary"}, [[5001, round(77.5 * E7), round(32.0 * E7)], [5002, round(77.51 * E7), round(32.0 * E7)]]]
    network, report = build_network("tiny", ways() + [far], OUTLINE, ["trunk", "primary", "secondary", "tertiary"], 250, 30_000)
    assert 999 not in network["cells"]["way"]
    assert 109 in network["cells"]["way"]  # the low road, partly outside the outline
    assert 0 in network["nodes"]["inside"] and 1 in network["nodes"]["inside"]


def test_the_same_files_give_the_same_network_twice():
    first = build_network("tiny", ways(), OUTLINE, ["trunk", "primary", "secondary", "tertiary"], 250, 30_000)
    second = build_network("tiny", list(reversed(ways())), OUTLINE, ["trunk", "primary", "secondary", "tertiary"], 250, 30_000)
    assert first == second
