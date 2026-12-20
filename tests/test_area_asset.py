"""AP-03, AT-22: an area's files load only when whole, checked and of a known kind; the same content
always makes the same version."""

import gzip
import hashlib
import json
import shutil

import pytest

from backend.io import area_asset
from backend.io.area_asset import AreaAssetError, current_area, load_area, load_settings
from tests.make_tiny_area import FIXTURE, OUTLINE, SOURCES, places, terrain, ways

CLASSES = tuple(load_settings()["road"]["classes"])


def tiny():
    return current_area(FIXTURE, CLASSES)


@pytest.fixture
def copy(tmp_path):
    shutil.copytree(FIXTURE, tmp_path / "areas")
    root = tmp_path / "areas"
    version = json.loads((root / "current.json").read_text())["area_version"]
    return root, root / version


def test_the_tiny_area_loads_with_what_the_plan_asks_for():
    area = tiny()
    network = area.network
    assert area.area_id == "tiny" and area.version.startswith("tiny-r1-")
    assert "MADE-UP" in area.manifest["sources"][0]["name"]
    assert network.cells > 30 and network.nodes > 30
    assert any(network.oneway[c] for c in range(network.cells))
    assert any(network.tunnel[c] == area_asset.TUNNEL_TAGGED for c in range(network.cells))
    assert any(area.terrain(c).height_cm is None for c in range(network.cells))
    assert sum(area.terrain(c).height_cm is None for c in range(network.cells)) == 1
    elms = [p for p in area.places if p["name"] == "Elm"]
    assert len(elms) == 2 and {p["near"] for p in elms} == {"Avalon", "Cedar"}
    # A cut point made between two map points far apart, which has no OSM number.
    assert 0 in network.osm_node
    labels = {network.text(network.label[c]) for c in range(network.cells)}
    assert {"TR-1", "PR-2", "SR-3", "Low Road", "Village Lane"} <= labels
    assert not labels & {"Loose Lane", "Not a main road", "Closed Road"}
    assert all(0 <= p < len(area.points) for p in area.cell_point)
    assert {p["kind"] for p in area.places} == {"town", "village", "pass"}
    assert "Outer" not in {p["name"] for p in area.places}  # outside the outline


def test_building_twice_from_the_same_files_gives_the_same_version(tmp_path):
    from scripts.build_area import assemble

    versions = []
    for run in ("one", "two"):
        version, _ = assemble(
            tmp_path / run, area_id="tiny", name="Made-up test area", revision=1, ways=ways(), outline_rings=OUTLINE,
            raw_places=places(), terrain_rows=terrain, sources=SOURCES,
            built_from={"made_by": "tests/make_tiny_area.py", "invented": True},
        )
        versions.append(version)
    assert versions[0] == versions[1] == tiny().version
    for name in area_asset.FILES + ("manifest.json",):
        one, two = ((tmp_path / run / versions[0] / name).read_bytes() for run in ("one", "two"))
        assert one == two, name  # The same bytes on the same computer
        assert unpacked(name, one) == unpacked(name, (FIXTURE / versions[0] / name).read_bytes()), name


def unpacked(name: str, raw: bytes):
    """What a stored file holds, whichever zlib packed it. Python 3.14 on Windows uses zlib-ng, which packs the
    same content into other bytes; the version comes from the unpacked content, so it does not change."""
    if name.endswith(".gz"):
        return gzip.decompress(raw)
    if name == "manifest.json":
        manifest = json.loads(raw)
        for file, entry in manifest["files"].items():
            if file.endswith(".gz"):
                del entry["bytes"], entry["sha256"]  # Of the packed bytes; content_sha256 stays
        return manifest
    return raw


def test_a_changed_byte_is_refused(copy):
    root, folder = copy
    data = bytearray((folder / "terrain.bin.gz").read_bytes())
    data[len(data) // 2] ^= 1
    (folder / "terrain.bin.gz").write_bytes(bytes(data))
    with pytest.raises(AreaAssetError, match="checksum"):
        current_area(root, CLASSES)


def test_a_missing_file_is_refused(copy):
    root, folder = copy
    (folder / "places.json").unlink()
    with pytest.raises(AreaAssetError, match="missing or damaged"):
        current_area(root, CLASSES)


def test_a_manifest_that_is_not_the_pinned_one_is_refused(copy):
    root, folder = copy
    manifest = json.loads((folder / "manifest.json").read_text())
    manifest["name"] = "Somewhere else"
    (folder / "manifest.json").write_text(json.dumps(manifest))
    with pytest.raises(AreaAssetError, match="not the pinned one"):
        current_area(root, CLASSES)


def rewrite(folder, change):
    """Change the manifest and give its folder the new manifest's own checksums, as a careless build would."""
    manifest = json.loads((folder / "manifest.json").read_text())
    change(manifest)
    (folder / "manifest.json").write_text(json.dumps(manifest))
    return load_area(folder, CLASSES)


def test_a_wrong_format_is_refused(copy):
    with pytest.raises(AreaAssetError, match="unsupported area format"):
        rewrite(copy[1], lambda m: m.update(format="ww.area.v2"))


def test_a_failed_build_check_is_refused(copy):
    with pytest.raises(AreaAssetError, match="failed or missing build check"):
        rewrite(copy[1], lambda m: m["checks"][0].update(passed=False))


def test_a_folder_that_is_not_its_version_is_refused(copy):
    root, folder = copy
    moved = folder.with_name("tiny-r1-000000000000")
    folder.rename(moved)
    with pytest.raises(AreaAssetError, match="not the version"):
        load_area(moved, CLASSES)


def rebuild_network(tmp_path, change):
    """Write the tiny area again with a changed network, through the normal writer, so checksums are right."""
    area = tiny()
    folder = FIXTURE / area.version
    network = json.loads(gzip.decompress((folder / "network.json.gz").read_bytes()))
    change(network)
    rows = [area.terrain(c) for c in range(area.network.cells)]
    manifest = json.loads((folder / "manifest.json").read_text())
    content = {n: json.loads((folder / n).read_text(encoding="utf-8")) for n in ("points.json", "places.json", "coverage.json")}
    version = area_asset.write_area(
        tmp_path, area_id="tiny", name=manifest["name"], revision=1, network=network, terrain=rows,
        points=content["points.json"], places=content["places.json"], coverage=content["coverage.json"],
        sources=manifest["sources"], settings=manifest["settings"], checks=manifest["checks"], built_from={},
    )
    return tmp_path / version


def test_an_unknown_road_type_is_refused(tmp_path):
    folder = rebuild_network(tmp_path, lambda n: n["classes"].__setitem__(0, "motorway"))
    with pytest.raises(AreaAssetError, match="unknown road type"):
        load_area(folder, CLASSES)


def test_a_piece_naming_a_missing_cut_point_is_refused(tmp_path):
    folder = rebuild_network(tmp_path, lambda n: n["cells"]["b"].__setitem__(0, 10**6))
    with pytest.raises(AreaAssetError, match="does not exist"):
        load_area(folder, CLASSES)


def test_an_open_outline_is_refused(tmp_path):
    folder = rebuild_network(tmp_path, lambda n: n["outline"][0].pop())
    with pytest.raises(AreaAssetError, match="outline"):
        load_area(folder, CLASSES)


def test_damaged_compressed_content_is_refused(copy):
    root, folder = copy
    broken = (folder / "network.json.gz").read_bytes()[:-20]
    (folder / "network.json.gz").write_bytes(broken)
    manifest = json.loads((folder / "manifest.json").read_text())
    manifest["files"]["network.json.gz"].update(bytes=len(broken), sha256=hashlib.sha256(broken).hexdigest())
    (folder / "manifest.json").write_text(json.dumps(manifest))
    with pytest.raises(AreaAssetError):
        load_area(folder, CLASSES)


def test_unknown_terrain_is_none_never_zero():
    area = tiny()
    gap = next(c for c in range(area.network.cells) if area.terrain(c).height_cm is None)
    row = area.terrain(gap)
    assert row.error_cm is None and set(row.angles) == {None} and not any(row.patched)
    other = area.terrain((gap + 1) % area.network.cells)
    assert other.height_cm and None not in other.angles


def test_the_version_comes_from_the_content_not_the_compressed_bytes():
    area = tiny()
    recorded = {n: e["content_sha256"] for n, e in area.manifest["files"].items()}
    assert area.version == area_asset.version_name("tiny", 1, recorded)
    assert area.manifest["content_digest"] == area_asset.content_digest(recorded)
