"""The Lambda bundle staged by scripts/build_lambda.py (the folder `sam build` packages).

Staging builds a wheel, so pip needs internet access to fetch setuptools, as for
scripts.check_package. No AWS is used.
"""

import hashlib
import json
import shutil
import subprocess
import sys
import tomllib
import uuid
from pathlib import Path

import pytest

from scripts import build_lambda
from scripts.build_lambda import STATIC_DATA, StagingError, check_bundle, stage
from scripts.common import ROOT


@pytest.fixture(scope="module")
def staged():
    out = ROOT / "build" / f"test-lambda-{uuid.uuid4().hex[:8]}"
    try:
        yield out, stage(out)
    finally:
        shutil.rmtree(out, ignore_errors=True)


def tracked(prefix: str) -> set[str]:
    return {f for f in build_lambda.source_files() if f.startswith(prefix)}


def test_the_package_has_its_contract_and_settings_where_it_reads_them(staged):
    out, _ = staged
    assert (out / "backend/contracts/ww.v1.schema.json").read_bytes() == (ROOT / "contracts/ww.v1.schema.json").read_bytes()
    for name in ("weather.json", "c1_ruleset.json", "approved_rulesets.json", "release_gates.json"):
        assert (out / "backend/config" / name).read_bytes() == (ROOT / "config" / name).read_bytes()
    assert not (out / "contracts").exists() and not (out / "config").exists()  # Only the package layout.


def test_every_backend_module_is_staged(staged):
    out, _ = staged
    source = {p.relative_to(ROOT).as_posix() for p in (ROOT / "backend").rglob("*.py")}
    assert source <= {p.relative_to(out).as_posix() for p in (out / "backend").rglob("*.py")}


def test_exactly_the_tracked_static_data_is_staged_and_never_live(staged):
    out, _ = staged
    expected = set().union(*(tracked(f"data/{name}/") for name in STATIC_DATA))
    staged_data = {p.relative_to(out).as_posix() for p in (out / "data").rglob("*") if p.is_file()}
    assert staged_data == expected
    for name in expected:
        assert (out / name).read_bytes() == (ROOT / name).read_bytes()
    assert tracked("data/live/"), "the repository holds a live snapshot, so this test would catch it"
    assert not (out / "data/live").exists()
    assert sorted(p.name for p in (out / "data").iterdir()) == sorted(STATIC_DATA)


def test_only_the_runtime_dependencies_are_required(staged):
    out, record = staged
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    lines = (out / "requirements.txt").read_text(encoding="utf-8").split()
    assert lines == project["dependencies"] == record["requirements"] == ["jsonschema==4.26.0"]
    assert not any(name in " ".join(lines) for name in ("pytest", "boto3", "moto", "fastapi", "numpy", "rasterio"))


def test_nothing_else_is_staged(staged):
    out, _ = staged
    assert sorted(p.name for p in out.iterdir()) == ["backend", "data", "requirements.txt", "winterway-build.json"]
    names = [p.relative_to(out).as_posix() for p in out.rglob("*")]
    for forbidden in (".git", ".venv", "node_modules", "tests/", "frontend", "scripts/", "__pycache__", ".pyc", ".env"):
        assert not any(forbidden in name for name in names), forbidden


def test_the_build_record_matches_the_files(staged):
    out, record = staged
    assert record == json.loads((out / "winterway-build.json").read_text(encoding="utf-8"))
    files = {p.relative_to(out).as_posix() for p in out.rglob("*") if p.is_file()} - {"winterway-build.json"}
    assert set(record["files"]) == files
    for name, digest in record["files"].items():
        assert hashlib.sha256((out / name).read_bytes()).hexdigest() == digest
    assert len(record["git_commit"]) == 40
    assert record["handlers"] == ["backend.jobs.handler.lambda_handler", "backend.api.lambda_entry.lambda_handler"]


IMPORT_CHECK = r"""
import sys
from pathlib import Path
bundle = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(bundle))
from backend.jobs import handler
from backend.api import lambda_entry
from backend.api.context import load_context, packaged_rules
for module in (handler, lambda_entry):
    assert Path(module.__file__).resolve().is_relative_to(bundle), module.__file__
assert callable(handler.lambda_handler) and callable(lambda_entry.lambda_handler)
points = handler.weather_points(bundle / "data")
assert [p["weather_point_id"] for p in points] == ["SHIMLA", "KUFRI", "THEOG", "MATIANA", "NARKANDA"], points
loaded = load_context(bundle / "data", "HISTORICAL_REPLAY", packaged_rules())
print("ok", len(points), loaded.response["route_version"])
"""


def test_both_handlers_import_and_read_the_bundled_data(staged, tmp_path):
    """Run from an empty folder, so only the bundle (not the repository) provides `backend`."""
    out, _ = staged
    done = subprocess.run([sys.executable, "-c", IMPORT_CHECK, str(out)], cwd=tmp_path,
                          capture_output=True, text=True, encoding="utf-8")
    assert done.returncode == 0, done.stderr
    assert done.stdout.startswith("ok 5 shimla-narkanda-r1-")


@pytest.mark.parametrize("plant", [
    "data/live/current.json", "data/research/x.json", "tests/test_x.py", "backend/secret.pem",
    "node_modules/x/index.js", ".venv/pyvenv.cfg", "backend/__pycache__/x.pyc",
])
def test_the_check_catches_anything_forbidden(staged, tmp_path, plant):
    out, _ = staged
    copy = tmp_path / "bundle"
    shutil.copytree(out, copy)
    (copy / plant).parent.mkdir(parents=True, exist_ok=True)
    (copy / plant).write_text("x")
    with pytest.raises(StagingError):
        check_bundle(copy)


@pytest.mark.parametrize("remove", ["backend/config/weather.json", "data/replay", "requirements.txt"])
def test_the_check_catches_anything_missing(staged, tmp_path, remove):
    out, _ = staged
    copy = tmp_path / "bundle"
    shutil.copytree(out, copy)
    target = copy / remove
    shutil.rmtree(target) if target.is_dir() else target.unlink()
    with pytest.raises(StagingError):
        check_bundle(copy)


def test_a_built_folder_may_hold_third_party_packages(staged, tmp_path):
    out, _ = staged
    copy = tmp_path / "built"
    shutil.copytree(out, copy)
    (copy / "jsonschema").mkdir()
    (copy / "jsonschema" / "__init__.py").write_text("")
    (copy / "rpds").mkdir()
    (copy / "rpds" / "rpds.cpython-313-x86_64-linux-gnu.so").write_bytes(b"\x7fELF")
    check_bundle(copy, built=True)
    with pytest.raises(StagingError):
        check_bundle(copy)  # Not allowed before sam build.


def test_staging_refuses_to_write_outside_build(tmp_path):
    with pytest.raises(StagingError, match="refusing"):
        stage(tmp_path / "elsewhere")
    with pytest.raises(StagingError, match="refusing"):
        stage(ROOT / "backend")
    assert (ROOT / "backend" / "__init__.py").is_file()
