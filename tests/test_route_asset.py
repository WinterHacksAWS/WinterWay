"""The real Shimla-Narkanda route and its version format (T01, R01)."""

import hashlib
import json
from itertools import permutations

import pytest

from backend.domain.models import RouteError
from backend.domain.trip import Evaluator
from backend.io.open_meteo import distance_km
from backend.io.route_asset import current_route, encode, load_mapping, load_route, version_of
from scripts.common import CORRIDOR, ROOT, ROUTES
from tests.fixtures.two_segment import at, context, stub

ASSET = current_route(ROUTES)
FOLDER = ROUTES / ASSET.version
CONTENT = json.loads((FOLDER / "route.json").read_bytes())
EXTRACT = json.loads((ROOT / ASSET.manifest["source"]["extract"]).read_text(encoding="utf-8"))
TOWNS = ["SHIMLA", "DHALLI", "KUFRI", "FAGU", "THEOG", "MATIANA", "NARKANDA"]


def test_towns_are_in_order_and_chainage_starts_at_shimla():
    chainage = ASSET.route.waypoints
    assert list(chainage) == TOWNS
    assert chainage["SHIMLA"] == 0
    assert sorted(chainage.values()) == list(chainage.values())
    assert chainage["NARKANDA"] == ASSET.route.segments[-1].end_mm
    assert all(w["snap_distance_m"] <= CORRIDOR["snap_tolerance_m"]
               for w in ASSET.manifest["measurements"]["waypoints"])


def test_every_step_is_a_real_openstreetmap_road():
    """No straight-line joins: each step and each point exists in the OSM extract."""
    ways = [e for e in EXTRACT["elements"] if e["type"] == "way"]
    steps = {frozenset(s) for w in ways for s in zip(w["nodes"], w["nodes"][1:])}
    place = {n: (round(p["lon"] * 1e7), round(p["lat"] * 1e7))
             for w in ways for n, p in zip(w["nodes"], w["geometry"])}
    nodes = [v[3] for v in CONTENT["vertices"]]
    assert all(frozenset(s) in steps for s in zip(nodes, nodes[1:]))
    assert all(place[n] == (lon, lat) for lon, lat, _, n in CONTENT["vertices"])


def test_source_extract_matches_its_checksum():
    data = (ROOT / ASSET.manifest["source"]["extract"]).read_bytes()
    assert hashlib.sha256(data).hexdigest() == ASSET.manifest["source"]["extract_sha256"]


def test_length_agrees_with_a_separate_formula():
    """Great-circle distance on a sphere should be within 0.3% of the geodesic one."""
    points = [(v[0] / 1e7, v[1] / 1e7) for v in CONTENT["vertices"]]
    sphere_km = sum(distance_km(*a, *b) for a, b in zip(points, points[1:]))
    assert sphere_km == pytest.approx(ASSET.route.segments[-1].end_mm / 1e6, rel=0.003)


def test_city_approach_is_labelled_apart_from_nh5():
    dhalli = ASSET.route.waypoints["DHALLI"]
    for segment in ASSET.route.segments:
        expected = "CITY_APPROACH" if segment.end_mm <= dhalli else "NH5"
        assert ASSET.sections[segment.segment_id] == expected
    assert set(ASSET.sections.values()) == {"CITY_APPROACH", "NH5"}


def test_every_pair_of_towns_conserves_distance_both_ways():
    for a, b in permutations(TOWNS, 2):
        _, segments = ASSET.route.span(a, b)
        _, back = ASSET.route.span(b, a)
        apart = abs(ASSET.route.waypoints[a] - ASSET.route.waypoints[b])
        assert sum(s.length_mm for s in segments) == apart
        assert back == segments[::-1]


def test_segments_are_one_to_two_km():
    assert all(1_000_000 <= s.length_mm <= 2_000_000 for s in ASSET.route.segments)


def test_real_round_trip_takes_the_same_time_each_way():
    route_context = context(route=ASSET.route, exposure=stub())
    trip = Evaluator(route_context, "SHIMLA", "NARKANDA", "UNSPECIFIED").trip(at("08:00"), 120)
    out = trip.outbound.arrival - trip.outbound.departure
    assert out == trip.return_.arrival - trip.return_.departure
    assert out.total_seconds() == pytest.approx(60_639.623 * 3600 / 28_000, abs=0.001)


# --- Versioning -------------------------------------------------------------


def test_version_is_the_hash_of_the_file():
    data = (FOLDER / "route.json").read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    assert ASSET.version == f"shimla-narkanda-r1-{digest[:12]}"
    assert ASSET.manifest["content_sha256"] == digest
    assert encode(CONTENT) == data  # Already canonical.


def test_one_folder_per_revision_and_each_is_valid():
    folders = [p.parent for p in ROUTES.glob("*/route.json")]
    assert all(load_route(f).version == f.name for f in folders)
    revisions = [load_route(f).manifest["route_version"].rsplit("-", 1)[0] for f in folders]
    assert len(set(revisions)) == len(revisions)


def store(folder, content, **manifest):
    """Write content with a manifest that honestly describes it, unless overridden."""
    data = encode(content)
    body = {**ASSET.manifest, "route_version": version_of(data),
            "content_sha256": hashlib.sha256(data).hexdigest(), **manifest}
    (folder / "route.json").write_bytes(data)
    (folder / "manifest.json").write_text(json.dumps(body), encoding="utf-8")
    return folder


def changed(edit):
    content = json.loads(json.dumps(CONTENT))
    edit(content)
    return content


def test_moving_one_point_by_a_centimetre_changes_the_version(tmp_path):
    moved = changed(lambda c: c["vertices"][100].__setitem__(0, c["vertices"][100][0] + 1))
    assert version_of(encode(moved)) != ASSET.version
    with pytest.raises(RouteError, match="does not describe"):
        load_route(store(tmp_path, moved, route_version=ASSET.version))


def test_wrong_checksum_is_rejected(tmp_path):
    with pytest.raises(RouteError, match="checksum"):
        load_route(store(tmp_path, CONTENT, content_sha256="0" * 64))


@pytest.mark.parametrize(
    "edit",
    [
        lambda c: c["vertices"][5].__setitem__(2, 0),  # chainage runs backwards
        lambda c: c["segments"].pop(),  # road not fully covered
        lambda c: c["segments"].pop(10),  # hole in the middle
        lambda c: c["segments"][0].__setitem__("section", "BYPASS"),
        lambda c: c["waypoints"][2].__setitem__("vertex", c["waypoints"][2]["vertex"] + 1),
        lambda c: c["samples"].pop(),  # weights no longer add up
        lambda c: c.__setitem__("format", "ww.route.v2"),
    ],
)
def test_inconsistent_content_is_rejected_even_with_a_matching_hash(tmp_path, edit):
    with pytest.raises(RouteError):
        load_route(store(tmp_path, changed(edit)))


def test_floats_cannot_enter_the_versioned_content():
    with pytest.raises(TypeError):
        encode({"vertices": [[77.1]]})


# --- Weather mapping --------------------------------------------------------


def test_every_segment_has_a_weather_point():
    mapping = load_mapping(FOLDER, ASSET)
    assert [p["weather_point_id"] for p in mapping.points] == CORRIDOR["weather_points"]
    order = [mapping.point_of[s.segment_id] for s in ASSET.route.segments]
    assert list(dict.fromkeys(order)) == CORRIDOR["weather_points"]


def test_mapping_for_another_route_is_rejected(tmp_path):
    content = json.loads((FOLDER / "weather-mapping.json").read_bytes())
    content["route_version"] = "shimla-narkanda-r1-000000000000"
    (tmp_path / "weather-mapping.json").write_bytes(encode(content))
    with pytest.raises(RouteError):
        load_mapping(tmp_path, ASSET)


# --- Builder (needs the gis extra) ------------------------------------------


def builder():
    pytest.importorskip("pyproj", reason="install the gis extra to test the route builder")
    from scripts import build_route

    return build_route


def test_rebuilding_from_the_extract_gives_identical_bytes():
    b = builder()
    data, _, _ = b.build(b.Osm(EXTRACT), CORRIDOR)
    assert data == (FOLDER / "route.json").read_bytes()


def broken_extract(edit):
    copy = json.loads(json.dumps(EXTRACT))
    edit({e["id"]: e for e in copy["elements"]}, copy)
    return copy


def test_builder_refuses_a_gap_instead_of_bridging_it():
    b = builder()

    def remove_road(_, copy):  # The NH-5 way between Theog and Matiana.
        copy["elements"] = [e for e in copy["elements"] if e["id"] != 55447575]

    with pytest.raises(SystemExit, match="no connected road"):
        b.build(b.Osm(broken_extract(remove_road)), CORRIDOR)


@pytest.mark.parametrize(
    "edit, failure",
    [
        (lambda by_id, _: by_id[55447575]["tags"].update(oneway="yes"), "usable_in_both_directions"),
        (lambda by_id, _: by_id[956636270].update(lat=31.12), "waypoints_near_the_road"),
    ],
)
def test_builder_refuses_unsuitable_roads(edit, failure):
    b = builder()
    with pytest.raises(SystemExit, match=failure):
        b.build(b.Osm(broken_extract(edit)), CORRIDOR)
