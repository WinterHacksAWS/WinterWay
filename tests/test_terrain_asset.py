"""M3 stage 4: the stored terrain (R02, T02; audit findings F10, F12, L7)."""

import json
import shutil
from collections import Counter

import pytest

from backend.io.route_asset import current_route
from backend.io.terrain_asset import (
    DIRECTIONS,
    TerrainAssetError,
    current_terrain,
    parse_terrain,
)
from scripts.common import EVIDENCE, RAW, ROOT, ROUTES

TERRAIN = ROOT / "data" / "terrain"
ASSET = current_route(ROUTES)
LAND = current_terrain(TERRAIN, ASSET)
DATA = (TERRAIN / LAND.version / "terrain.json").read_bytes()
EVIDENCE_TERRAIN = json.loads((EVIDENCE / "m2-terrain.json").read_text(encoding="utf-8"))


def test_every_road_sample_has_terrain_without_mapping_libraries():
    assert [(s.segment_id, s.chainage_mm) for s in LAND.samples] == [(s.segment_id, s.chainage_mm) for s in ASSET.samples]
    assert len(LAND.samples) == 242
    assert all(s.height_m is not None and len(s.horizon_deg) == DIRECTIONS for s in LAND.samples)
    assert all(a is not None for s in LAND.samples for a in s.horizon_deg)
    assert set(LAND.segment_height_m) == {s.segment_id for s in ASSET.route.segments}


def test_quality_flags_match_the_evidence_report():
    stated = EVIDENCE_TERRAIN["quality_at_samples"]["patched_samples"]
    patched = [s for s in LAND.samples if s.patched]
    assert [(s.segment_id, s.chainage_mm / 1000) for s in patched] == [(p["segment_id"], p["chainage_m"]) for p in stated]
    assert len(patched) == 35 and len({s.segment_id for s in patched}) == 19
    missing = sum(s.height_error_m is None for s in LAND.samples)
    assert missing == EVIDENCE_TERRAIN["quality_at_samples"]["samples_without_an_error_estimate"]
    share = sum(map(sum, (s.patched_directions for s in LAND.samples))) / (len(LAND.samples) * DIRECTIONS)
    assert share == pytest.approx(EVIDENCE_TERRAIN["horizon_deg"]["share_set_by_patched_ground"], abs=0.002)


def test_horizons_match_the_evidence_report():
    angles = sorted(a for s in LAND.samples for a in s.horizon_deg)
    stated = EVIDENCE_TERRAIN["horizon_deg"]["all_directions"]
    assert angles[len(angles) // 2] == pytest.approx(stated["median"], abs=0.02)
    assert angles[-1] == pytest.approx(stated["max"], abs=0.02)


def test_both_tunnels_are_listed_including_the_untagged_parts():
    by_basis = Counter((t.name, t.basis) for t in LAND.tunnels)
    assert by_basis == {
        ("Victory Tunnel", "NAME_ONLY"): 1, ("Victory Tunnel", "TAGGED"): 1,
        ("Dhalli Tunnel", "NAME_ONLY"): 1, ("Dhalli Tunnel", "TAGGED"): 1,
    }
    assert [t for t in LAND.tunnels if t.name == "Dhalli Tunnel"][0].from_mm == 5_897_665
    # The sample the audit found 50 m too high lies on the untagged stretch.
    high = next(s for s in LAND.samples if s.chainage_mm == 5_955_993)
    assert any(t.from_mm <= high.chainage_mm <= t.to_mm and t.basis == "NAME_ONLY" for t in LAND.tunnels)


def test_segment_height_is_weighted_by_road_length():
    segment = LAND.of("r1.s001")
    expected = sum(s.height_m * s.weight_mm for s in segment) / sum(s.weight_mm for s in segment)
    assert LAND.segment_height_m["r1.s001"] == pytest.approx(expected, abs=0.01)


def stored(tmp_path):
    shutil.copytree(TERRAIN / LAND.version, tmp_path / LAND.version)
    shutil.copy(TERRAIN / "current.json", tmp_path / "current.json")
    return tmp_path


def test_a_changed_byte_is_refused(tmp_path):
    root = stored(tmp_path)
    (root / LAND.version / "terrain.json").write_bytes(DATA.replace(b'"first_m":30', b'"first_m":31'))
    with pytest.raises(TerrainAssetError, match="pinned"):
        current_terrain(root, ASSET)


@pytest.mark.parametrize("pointer", ["{}", "not json", '{"terrain_version": "x", "sha256": "y"}'])
def test_a_missing_pin_is_refused(tmp_path, pointer):
    (tmp_path / "current.json").write_text(pointer, encoding="utf-8")
    with pytest.raises(TerrainAssetError):
        current_terrain(tmp_path, ASSET)


@pytest.mark.parametrize(
    "edit",
    [
        lambda c: c.update(format="other"),
        lambda c: c.update(route_version="shimla-narkanda-r1-000000000000"),
        lambda c: c["settings"].update(azimuth_step_deg=10),
        lambda c: c["samples"].pop(),
        lambda c: c["samples"][3].__setitem__(1, 0),
        lambda c: c["samples"][3][6].pop(),
        lambda c: c["samples"][3][6].__setitem__(0, 9001),
        lambda c: c["samples"][3][6].__setitem__(0, None),
        lambda c: c["samples"][3].__setitem__(7, "2" * 72),
        lambda c: c["segment_height_cm"].pop("r1.s001"),
        lambda c: c["tunnels"][0].update(basis="GUESS"),
        lambda c: c["tunnels"][0].update(to_mm=0),
        lambda c: c.pop("samples"),
    ],
)
def test_damaged_content_is_refused_with_a_label(edit):
    content = json.loads(DATA)
    edit(content)
    with pytest.raises(TerrainAssetError):
        parse_terrain(json.dumps(content).encode(), ASSET)


def test_rebuilding_from_the_recorded_tiles_gives_identical_bytes():
    pytest.importorskip("rasterio", reason="install the gis extra to rebuild terrain")
    if not (RAW / "Copernicus_DSM_COG_10_N31_00_E077_00_DEM.tif").exists():
        pytest.skip("the raw tiles are not on this machine")
    from backend.io.route_asset import encode
    from scripts import build_terrain

    surfaces, checksums = build_terrain.open_layers()
    assert encode(build_terrain.build(ASSET, surfaces, checksums)) == DATA


@pytest.mark.parametrize("key", ["access", "vehicle", "motor_vehicle", "motorcar"])
@pytest.mark.parametrize("value", ["no", "private"])
def test_the_road_builder_leaves_out_barred_roads(key, value):
    pytest.importorskip("pyproj", reason="install the gis extra to test the route builder")
    from scripts.build_route import WAY_TAGS, _drivable

    assert key in WAY_TAGS
    assert not _drivable({"highway": "primary", key: value})
    assert _drivable({"highway": "primary", key: "yes"})
