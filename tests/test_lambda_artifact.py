"""The real `sam build` output in .aws-sam/build. Skipped when it has not been built.

Build it with:
    python -m scripts.build_lambda
    sam build --template infra/template.yaml --build-dir .aws-sam/build

What this proves without AWS or Docker:
- every artifact holds the package, the static data folders (areas included, E6) and no data/live;
- the only native extension (rpds) is a Linux x86-64 ELF from a manylinux wheel for CPython 3.13;
- both handlers, the package and every third-party module they use import from the
  artifact, except that the Linux rpds library cannot load on Windows: for this
  import check only, the test environment's rpds stands in for it (see the report);
- the bundled data is read from the artifact, and the API writes its cache where told.
A true import on Linux needs the Lambda base image (Docker); see infra/README.md.
"""

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

from scripts.build_lambda import STATIC_DATA, check_bundle
from scripts.common import ROOT
from tests.test_build_lambda import cache_files, run_from_bundle

BUILD = ROOT / ".aws-sam" / "build"
FUNCTIONS = ("ForecastIngestionFn", "CoreApiFn", "AreaForecastFn")  # E6 added the third
# Skipped only when nothing was built. An output without the area function fails, as it is out of date.
pytestmark = pytest.mark.skipif(not all((BUILD / f).is_dir() for f in FUNCTIONS[:2]),
                                reason="no sam build output; run scripts.build_lambda then sam build")


@pytest.fixture(params=FUNCTIONS)
def artifact(request) -> Path:
    return BUILD / request.param


def test_the_artifact_has_its_files_and_no_live_data(artifact):
    check_bundle(artifact, built=True)
    assert sorted(p.name for p in (artifact / "data").iterdir()) == sorted(STATIC_DATA)
    assert not (artifact / "data" / "live").exists()
    assert not any("live" in p.parts for p in (artifact / "data").rglob("*"))


def test_the_artifact_is_not_stale(artifact):
    """Every packaged backend file equals today's source (contracts and config are relocated)."""
    relocated = {"backend/contracts/": "contracts/", "backend/config/": "config/"}
    for path in (artifact / "backend").rglob("*"):
        if not path.is_file():
            continue
        name = path.relative_to(artifact).as_posix()
        source = next((name.replace(a, b, 1) for a, b in relocated.items() if name.startswith(a)), name)
        assert path.read_bytes() == (ROOT / source).read_bytes(), f"{name} is stale: rebuild"
    for path in (artifact / "data").rglob("*"):
        if path.is_file():
            assert path.read_bytes() == (ROOT / path.relative_to(artifact)).read_bytes()


def test_the_build_record_matches_what_was_packaged(artifact):
    record = json.loads((artifact / "winterway-build.json").read_text(encoding="utf-8"))
    for name, digest in record["files"].items():
        assert hashlib.sha256((artifact / name).read_bytes()).hexdigest() == digest, name


def test_only_runtime_dependencies_were_installed(artifact):
    installed = sorted(p.name.split("-")[0].lower() for p in artifact.glob("*.dist-info"))
    assert installed == ["attrs", "jsonschema", "jsonschema_specifications", "referencing", "rpds_py"]
    for absent in ("boto3", "botocore", "moto", "pytest", "fastapi", "numpy", "yaml", "hypothesis"):
        assert not (artifact / absent).exists(), absent


def test_the_native_extension_is_built_for_lambda(artifact):
    native = sorted(p.relative_to(artifact).as_posix() for p in artifact.rglob("*") if p.suffix in (".so", ".pyd", ".dll"))
    assert len(native) == 1 and native[0].startswith("rpds/rpds.cpython-313-x86_64-linux-gnu")
    header = (artifact / native[0]).read_bytes()[:20]
    assert header[:4] == b"\x7fELF" and header[4] == 2  # 64-bit ELF.
    assert int.from_bytes(header[18:20], "little") == 0x3E  # x86-64, matching Architectures: [x86_64].
    [wheel] = artifact.glob("rpds_py-*.dist-info/WHEEL")
    tags = {line.split(": ", 1)[1] for line in wheel.read_text().splitlines() if line.startswith("Tag: ")}
    assert tags and all(t.startswith("cp313-cp313-manylinux") and t.endswith("x86_64") for t in tags)
    # manylinux_2_17 needs glibc >= 2.17; python3.13 runs on Amazon Linux 2023 (glibc 2.34).
    assert all(int(t.split("_")[2]) <= 34 for t in tags if t.startswith("cp313-cp313-manylinux_2_"))


IMPORT_CHECK = r"""
import json, sys
from pathlib import Path
artifact, cache = Path(sys.argv[1]).resolve(), Path(sys.argv[2])
import rpds  # Windows stand-in for the Linux library, loaded before the artifact joins the path.
sys.path.insert(0, str(artifact))
from backend.jobs import handler
from backend.api import lambda_entry
from backend.api.context import load_context, packaged_rules
import jsonschema, referencing, attrs, jsonschema_specifications, backend
for module in (handler, lambda_entry, backend, jsonschema, referencing, attrs, jsonschema_specifications):
    assert Path(module.__file__).resolve().is_relative_to(artifact), module.__file__
assert not Path(rpds.__file__).resolve().is_relative_to(artifact)

data = artifact / "data"
points = handler.weather_points(data)
assert len(points) == 5, points
loaded = load_context(data, "HISTORICAL_REPLAY", packaged_rules())

class NoPointer:
    def read_pointer(self):
        return None

root = lambda_entry.prepare_data({"WW_STATIC_DATA": str(data), "WW_CACHE_DIR": str(cache)}, NoPointer())
assert root == cache / "data", root
assert sorted(p.name for p in root.iterdir()) == ["areas", "evidence", "live", "replay", "route", "terrain"]
assert (root / "areas" / "current.json").read_bytes() == (data / "areas" / "current.json").read_bytes()  # linked, E6
from backend.jobs import area_handler
assert Path(area_handler.__file__).resolve().is_relative_to(artifact)
assert list((root / "live").iterdir()) == []
print(json.dumps({"points": len(points), "route_version": loaded.response["route_version"]}))
"""


def test_both_handlers_import_and_work_from_the_artifact(artifact, tmp_path):
    done = run_from_bundle(IMPORT_CHECK, str(artifact), str(tmp_path / "winterway"), cwd=tmp_path)
    assert done.returncode == 0, done.stderr
    assert cache_files(artifact) == []  # Never leave bytecode in what sam deploy uploads.
    result = json.loads(done.stdout)
    assert result["points"] == 5 and result["route_version"].startswith("shimla-narkanda-r1-")


def test_the_built_template_points_at_the_artifacts():
    """Each function's own CodeUri (which overrides Globals) names its built folder."""
    text = (BUILD / "template.yaml").read_text(encoding="utf-8")
    function_uris = [line.strip() for line in text.splitlines() if line.startswith("      CodeUri:")]
    assert function_uris == [f"CodeUri: {name}" for name in FUNCTIONS]
