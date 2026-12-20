"""The Lambda bundle staged by scripts/build_lambda.py (the folder `sam build` packages).

Staging builds a wheel, so pip needs internet access to fetch setuptools, as for
scripts.check_package. No AWS is used.
"""

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tomllib
import uuid
from pathlib import Path

import pytest

from scripts import build_lambda
from scripts.build_lambda import STATIC_DATA, StagingError, check_bundle, is_cache_artifact, stage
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
    assert record["handlers"] == ["backend.jobs.handler.lambda_handler", "backend.api.lambda_entry.lambda_handler",
                                  "backend.jobs.area_handler.lambda_handler"]  # E6: the area forecast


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
from backend.jobs import area_handler
from backend.io.area_asset import current_area, load_settings
assert Path(area_handler.__file__).resolve().is_relative_to(bundle) and callable(area_handler.lambda_handler)
area = current_area(bundle / "data" / "areas", tuple(load_settings()["road"]["classes"]))
assert area.area_id == "himachal" and len(area.points) > 500, area.area_version
print("ok", len(points), loaded.response["route_version"])
"""


def ci_environment() -> dict:
    """This environment as a CI runner has it: Python writes bytecode unless told not to.

    Some developer machines set PYTHONDONTWRITEBYTECODE, which hid a CI-only failure:
    importing from a bundle wrote __pycache__ into it. Removing it here makes local runs
    behave like CI.
    """
    return {k: v for k, v in os.environ.items() if k != "PYTHONDONTWRITEBYTECODE"}


def cache_files(folder: Path) -> list[str]:
    return sorted(p.relative_to(folder).as_posix() for p in folder.rglob("*") if is_cache_artifact(p.name)
                  or "__pycache__" in p.parts)


def run_from_bundle(code: str, *args: str, cwd: Path) -> subprocess.CompletedProcess:
    """Run code that imports from a bundle without writing bytecode into it (-B)."""
    return subprocess.run([sys.executable, "-B", "-c", code, *args], cwd=cwd, env=ci_environment(),
                          capture_output=True, text=True, encoding="utf-8")


def test_both_handlers_import_and_read_the_bundled_data(staged, tmp_path):
    """Run from an empty folder, so only the bundle (not the repository) provides `backend`."""
    out, _ = staged
    done = run_from_bundle(IMPORT_CHECK, str(out), cwd=tmp_path)
    assert done.returncode == 0, done.stderr
    assert done.stdout.startswith("ok 5 shimla-narkanda-r1-")
    assert cache_files(out) == []  # The import check must not change the bundle it checks.
    check_bundle(out)


def test_without_dash_b_an_import_would_write_cache_files(staged, tmp_path):
    """Proves ci_environment() really lets Python write bytecode, so the test above means something."""
    out, _ = staged
    copy = tmp_path / "bundle"
    shutil.copytree(out, copy)
    done = subprocess.run([sys.executable, "-c", "import sys; sys.path.insert(0, sys.argv[1]); import backend.jobs.handler",
                           str(copy)], cwd=tmp_path, env=ci_environment(), capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
    assert cache_files(copy), "bytecode was not written, so the CI condition is not reproduced"
    with pytest.raises(StagingError, match="__pycache__"):
        check_bundle(copy)  # The check stays strict.


@pytest.mark.parametrize("name, expected", [
    ("backend/__pycache__/x.cpython-313.pyc", True), ("backend/api/__pycache__", True),
    ("backend/io/old.pyc", True), ("backend/io/old.pyo", True), ("data/route/__pycache__/x.json", True),
    ("backend\\jobs\\__pycache__\\h.cpython-314.pyc", True), (".pytest_cache/v/x", True),
    ("backend/io/store.py", False), ("data/route/current.json", False), ("backend/pycache_notes.py", False),
])
def test_cache_artifacts_are_recognised(name, expected):
    assert is_cache_artifact(name) is expected


def test_source_files_drop_cache_artifacts_even_if_git_lists_them(monkeypatch):
    """Not relying on .gitignore: a listing with cache files still yields none."""
    real = build_lambda._git
    extra = ["backend/__pycache__/resources.cpython-313.pyc", "backend/io/__pycache__/store.cpython-314.pyc",
             "backend/io/stale.pyo", "data/route/__pycache__/x.pyc"]

    def listing(*args):
        out = real(*args)
        return out + "\0".join(extra) + "\0" if args[0] == "ls-files" else out

    monkeypatch.setattr(build_lambda, "_git", listing)
    files = build_lambda.source_files()
    assert not any(is_cache_artifact(f) for f in files)
    assert "backend/io/store.py" in files and "data/route/current.json" in files


def test_staging_drops_cache_files_present_in_the_source_tree(monkeypatch):
    """Real cache files in backend/ and data/, listed as if not ignored, never reach the bundle."""
    planted = [ROOT / "backend/__pycache__/zz_planted.cpython-313.pyc", ROOT / "backend/io/zz_planted.pyo",
               ROOT / "data/route/__pycache__/zz_planted.cpython-314.pyc"]
    created = [p.parent for p in planted if not p.parent.exists()]
    real = build_lambda._git
    names = [p.relative_to(ROOT).as_posix() for p in planted]

    def listing(*args):
        out = real(*args)
        return out + "\0".join(names) + "\0" if args[0] == "ls-files" else out

    out = ROOT / "build" / f"test-cache-{uuid.uuid4().hex[:8]}"
    try:
        for path in planted:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"\x00stale bytecode")
        monkeypatch.setattr(build_lambda, "_git", listing)
        record = stage(out)
        assert cache_files(out) == []
        assert not any(is_cache_artifact(name) for name in record["files"])
        assert (out / "backend/io/store.py").is_file() and (out / "data/route/current.json").is_file()
    finally:
        shutil.rmtree(out, ignore_errors=True)
        for path in planted:
            path.unlink(missing_ok=True)
        for folder in created:
            shutil.rmtree(folder, ignore_errors=True)
    assert not any(p.exists() for p in planted)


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
