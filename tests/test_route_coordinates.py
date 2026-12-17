"""The coordinates the loader hands to the map, terrain and weather (T01)."""

import hashlib
import json

import pytest

from backend.domain.models import RouteError
from backend.io.open_meteo import distance_km
from backend.io.route_asset import current_route, encode, load_mapping, load_route, version_of
from scripts.common import ROUTES

ASSET = current_route(ROUTES)
FOLDER = ROUTES / ASSET.version
MAPPING = load_mapping(FOLDER, ASSET)

# Road points from OpenStreetMap, longitude first. Written here by hand so that
# a decoding mistake cannot also change the expected value.
ROAD = {
    "SHIMLA": (77.1702173, 31.1037091),
    "DHALLI": (77.2127451, 31.1078222),
    "KUFRI": (77.2635837, 31.1012238),
    "FAGU": (77.3032488, 31.0872616),
    "THEOG": (77.3588512, 31.1195820),
    "MATIANA": (77.3994562, 31.2078537),
    "NARKANDA": (77.4608391, 31.2550019),
}


def test_every_town_decodes_to_its_road_point():
    starts = {s.start_mm: ASSET.geometry[s.segment_id][0] for s in ASSET.route.segments}
    last = ASSET.route.segments[-1]
    starts[last.end_mm] = ASSET.geometry[last.segment_id][-1]
    decoded = {name: starts[chainage] for name, chainage in ASSET.route.waypoints.items()}
    assert decoded == ROAD


def test_weather_points_decode_to_their_towns():
    decoded = {p["weather_point_id"]: (p["lon"], p["lat"]) for p in MAPPING.points}
    assert decoded == {name: ROAD[name] for name in ("SHIMLA", "KUFRI", "THEOG", "MATIANA", "NARKANDA")}


def test_segment_lines_join_and_match_their_length():
    previous = None
    for s in ASSET.route.segments:
        line = ASSET.geometry[s.segment_id]
        assert previous in (None, line[0])
        previous = line[-1]
        km = sum(distance_km(*a, *b) for a, b in zip(line, line[1:]))
        assert km == pytest.approx(s.length_mm / 1e6, rel=0.003)


def test_samples_lie_on_their_segment():
    for sample in ASSET.samples:
        line = ASSET.geometry[sample.segment_id]
        nearest = min(distance_km(sample.lon, sample.lat, *p) for p in line)
        assert nearest < 0.07  # The longest step between road points is 126 m.


def test_segments_use_the_nearest_weather_point():
    for s in ASSET.route.segments:
        line = ASSET.geometry[s.segment_id]
        middle = line[len(line) // 2]
        chosen = ROAD[MAPPING.point_of[s.segment_id]]
        best = min(distance_km(*middle, p["lon"], p["lat"]) for p in MAPPING.points)
        # The builder uses the exact halfway point, so allow for the next road point.
        assert distance_km(*middle, *chosen) <= best + 0.3


# --- Damaged, malformed and incomplete files --------------------------------


def signed(folder, edit):
    """Change the content, then sign it correctly, so only its meaning is wrong."""
    content = json.loads((FOLDER / "route.json").read_bytes())
    edit(content)
    data = encode(content)
    manifest = {**ASSET.manifest, "route_version": version_of(data),
                "content_sha256": hashlib.sha256(data).hexdigest()}
    (folder / "route.json").write_bytes(data)
    (folder / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    return folder


@pytest.mark.parametrize(
    "edit",
    [
        lambda c: c["vertices"][3].__setitem__(0, 2_000_000_000),  # beyond 180 degrees
        lambda c: c["vertices"][3].__setitem__(1, -950_000_000),  # beyond the pole
        lambda c: c["samples"][3].__setitem__(2, 2_000_000_000),
        lambda c: c["vertices"][3].__setitem__(0, "77.1"),
        lambda c: c["vertices"][3].__setitem__(0, None),
        lambda c: c["vertices"][3].pop(),
        lambda c: c["samples"][3].pop(),
        lambda c: c.update(vertices=[]),
        lambda c: c.update(segments=[]),
        lambda c: c.pop("samples"),
        lambda c: c["segments"][0].pop("first_vertex"),
        lambda c: c["segments"][-1].update(last_vertex=10**6),
        lambda c: c["waypoints"][0].update(vertex=10**6),
    ],
)
def test_malformed_content_gives_a_route_error(tmp_path, edit):
    with pytest.raises(RouteError):
        load_route(signed(tmp_path, edit))


@pytest.mark.parametrize("name", ["route.json", "manifest.json"])
@pytest.mark.parametrize("damage", [lambda b: b"", lambda b: b[:-40], lambda b: b"[]", lambda b: b"\xff\xfe", None])
def test_damaged_files_give_a_route_error(tmp_path, name, damage):
    for file in ("route.json", "manifest.json"):
        (tmp_path / file).write_bytes((FOLDER / file).read_bytes())
    if damage is None:
        (tmp_path / name).unlink()
    else:
        (tmp_path / name).write_bytes(damage((FOLDER / name).read_bytes()))
    with pytest.raises(RouteError):
        load_route(tmp_path)


@pytest.mark.parametrize(
    "edit",
    [
        lambda c: c["segments"].pop("r1.s001"),
        lambda c: c["segments"].update({"r1.s001": "NOWHERE"}),
        lambda c: c.pop("points"),
        lambda c: c["points"][0].pop("lat_e7"),
    ],
)
def test_malformed_weather_mapping_gives_a_route_error(tmp_path, edit):
    content = json.loads((FOLDER / "weather-mapping.json").read_bytes())
    edit(content)
    (tmp_path / "weather-mapping.json").write_bytes(encode(content))
    with pytest.raises(RouteError):
        load_mapping(tmp_path, ASSET)
