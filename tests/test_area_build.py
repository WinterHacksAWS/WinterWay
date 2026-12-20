"""The built area in the repository (AP-07, AT-22): present, pinned, one version, the browser's copies the
same as the server's, its size as written down, and, where the build inputs are on this computer, built
again byte for byte."""

import gzip
import hashlib
import json
import shutil
from pathlib import Path

import pytest

from backend.io.area_asset import BROWSER_FILES, FILES, current_area, load_settings
from tests.pilot_cases import ROOT

AREAS = ROOT / "data" / "areas"
BROWSER = ROOT / "frontend" / "public" / "areas"
CLASSES = tuple(load_settings()["road"]["classes"])
MAX_BYTES = 25_000_000  # scripts/README.md: the first version is 22.6 MB; each new one stays in git for good
INPUTS = ROOT / "build" / "any-route"


def pinned() -> str:
    return json.loads((AREAS / "current.json").read_text(encoding="utf-8"))["area_version"]


def test_the_area_is_in_the_repository_and_pinned():
    area = current_area(AREAS, CLASSES)
    assert area.version == pinned() and area.area_id == "himachal"
    assert all(check["passed"] for check in area.manifest["checks"])


def test_only_the_pinned_version_is_kept():
    version = pinned()
    assert sorted(p.name for p in AREAS.iterdir() if p.is_dir()) == [version]
    assert sorted(p.name for p in BROWSER.iterdir() if p.is_dir()) == [version]


def test_the_browser_files_are_the_server_files():
    version = pinned()
    assert sorted(p.name for p in (BROWSER / version).iterdir()) == sorted(BROWSER_FILES)
    for name in BROWSER_FILES:
        assert (BROWSER / version / name).read_bytes() == (AREAS / version / name).read_bytes()


def test_the_size_is_as_written_down():
    version = pinned()
    files = sorted(p.name for p in (AREAS / version).iterdir())
    assert files == sorted({*FILES, "manifest.json"})
    total = sum((AREAS / version / name).stat().st_size for name in files)
    assert total < MAX_BYTES, total
    readme = (ROOT / "scripts" / "README.md").read_text(encoding="utf-8")
    assert version in readme


def test_the_licences_are_named():
    sources = current_area(AREAS, CLASSES).manifest["sources"]
    licences = " ".join(s["licence"] for s in sources)
    assert "ODbL" in licences and "Copernicus" in licences


def _digest(folder: Path) -> dict[str, str]:
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(folder.iterdir())}


@pytest.mark.skipif(
    not (INPUTS / "himachal-osm.json.gz").exists() or not (INPUTS / "terrain" / "himachal").exists(),
    reason="the build inputs (python -m scripts.area_roads and scripts.area_terrain) are not on this computer",
)
def test_building_again_gives_the_same_bytes(tmp_path):
    """AT-22 on the real area: the same inputs give the same version and the same files."""
    from scripts import build_area
    from scripts.area_terrain import load_rows

    area = build_area.area_settings("himachal")
    extract = json.loads(gzip.decompress((INPUTS / "himachal-osm.json.gz").read_bytes()))
    manifest = json.loads((AREAS / pinned() / "manifest.json").read_text(encoding="utf-8"))
    version, _ = build_area.assemble(
        tmp_path / "areas", area_id="himachal", name=area["name"], revision=area["revision"], ways=extract["ways"],
        outline_rings=extract["outline"]["rings"], raw_places=extract["places"],
        terrain_rows=lambda positions: load_rows("himachal", positions), sources=manifest["sources"],
        built_from=manifest["built_from"], browser=tmp_path / "browser", expected_km=area["expected_inside_main_road_km"],
    )
    assert version == pinned()
    assert _digest(tmp_path / "areas" / version) == _digest(AREAS / version)
    assert (tmp_path / "areas" / "current.json").read_bytes() == (AREAS / "current.json").read_bytes()
    shutil.rmtree(tmp_path / "areas")
