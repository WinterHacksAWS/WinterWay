"""Stage the Lambda code bundle for `sam build`: python -m scripts.build_lambda

Writes build/lambda/ (git-ignored), which infra/template.yaml uses as CodeUri for
both functions:

    build/lambda/backend/...              the installed package layout: backend/contracts
                                          and backend/config come from contracts/ and config/
    build/lambda/data/route|terrain|evidence|replay/...   tracked files only
    build/lambda/requirements.txt         the runtime dependencies in pyproject.toml, nothing else
    build/lambda/winterway-build.json     what went in: git commit, file list and checksums

`sam build` then copies this folder and installs requirements.txt with Linux
(manylinux) wheels for python3.13. data/live is never staged: the live forecast
comes only from S3 through the DynamoDB pointer (docs/AWS_INGESTION_HANDOFF.md §16.4).

The package is built from a wheel, as scripts.check_package does, not copied from
the source tree: in the repository the contract and settings are at the root,
and only the wheel puts them where backend.resources looks first.
Needs internet access for pip to fetch setuptools. Touches nothing outside build/.
"""

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import tomllib
import zipfile
from pathlib import Path, PurePosixPath

from scripts.common import ROOT

OUT = ROOT / "build" / "lambda"
STATIC_DATA = ("route", "terrain", "evidence", "replay")
HANDLERS = ("backend.jobs.handler", "backend.api.lambda_entry")
# Never in the bundle, whatever happens upstream. Checked again after staging.
FORBIDDEN_PARTS = {".git", ".venv", ".venv-sam", "node_modules", "tests", "frontend", "scripts", "__pycache__",
                   ".aws-sam", "live"}
FORBIDDEN_SUFFIXES = (".pem", ".key", ".env", ".pyc")
REQUIRED = (
    "backend/__init__.py", "backend/resources.py",
    "backend/jobs/handler.py", "backend/jobs/ingest.py",
    "backend/api/lambda_entry.py", "backend/api/handler.py",
    "backend/io/aws_store.py", "backend/io/store.py",
    "backend/contracts/ww.v1.schema.json",
    "backend/config/weather.json", "backend/config/c1_ruleset.json",
    "backend/config/approved_rulesets.json", "backend/config/release_gates.json",
    "data/route/current.json", "data/terrain/current.json",
    "data/evidence/current.json", "data/replay/current.json",
    "requirements.txt",
)


class StagingError(Exception):
    pass


def _git(*args: str) -> str:
    done = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
    if done.returncode:
        raise StagingError(f"git {' '.join(args)} failed: {done.stderr.strip()}")
    return done.stdout


def source_files() -> list[str]:
    """Tracked plus new, not-ignored files: what a commit of the working tree would hold."""
    return sorted(f for f in _git("ls-files", "-co", "--exclude-standard", "-z").split("\0") if f)


def runtime_requirements() -> list[str]:
    """[project].dependencies only. Dev and gis extras never reach Lambda."""
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    requirements = list(project["dependencies"])
    if any("==" not in r for r in requirements):
        raise StagingError("every runtime dependency must be pinned with ==")
    return requirements


def build_wheel(files: list[str], work: Path) -> Path:
    source = work / "src"
    for name in files:
        if (ROOT / name).is_file():
            (source / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / name, source / name)
    done = subprocess.run(
        [sys.executable, "-m", "pip", "wheel", "-q", "--no-deps", "-w", str(work / "dist"), str(source)],
        capture_output=True, text=True, encoding="utf-8",
    )
    if done.returncode:
        raise StagingError(f"pip wheel failed:\n{done.stdout}{done.stderr}")
    return next((work / "dist").glob("winterway-*.whl"))


def stage(out: Path = OUT) -> dict:
    """Build the bundle in `out`, replacing what was there. Returns the build record."""
    out = out.resolve()
    if ROOT / "build" not in out.parents:
        raise StagingError(f"refusing to write outside {ROOT / 'build'}: {out}")
    files = source_files()
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)

    with tempfile.TemporaryDirectory(prefix="winterway-lambda-") as name:
        wheel = build_wheel(files, Path(name))
        with zipfile.ZipFile(wheel) as archive:
            for member in archive.namelist():
                if member.startswith("backend/") and not member.endswith("/"):
                    target = out / member
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_bytes(archive.read(member))

    for folder in STATIC_DATA:
        prefix = f"data/{folder}/"
        for name in (f for f in files if f.startswith(prefix)):
            target = out / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / name, target)

    requirements = runtime_requirements()
    (out / "requirements.txt").write_text("\n".join(requirements) + "\n", encoding="utf-8")

    record = {
        "git_commit": _git("rev-parse", "HEAD").strip(),
        "git_dirty": bool(_git("status", "--porcelain").strip()),
        "requirements": requirements,
        "static_data": list(STATIC_DATA),
        "handlers": [f"{module}.lambda_handler" for module in HANDLERS],
        "files": {
            path.relative_to(out).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in sorted(out.rglob("*")) if path.is_file()
        },
    }
    (out / "winterway-build.json").write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    check_bundle(out)
    return record


def check_bundle(folder: Path, *, built: bool = False) -> list[str]:
    """Problems with a staged (or, with built=True, a `sam build`) folder; raises if any.

    built=True also allows the installed third-party packages SAM adds.
    """
    problems = [f"missing {name}" for name in REQUIRED if not (folder / name).is_file()]
    for name in STATIC_DATA:
        if not any((folder / "data" / name).rglob("*.json")):
            problems.append(f"data/{name} has no files")
    if (folder / "data" / "live").exists():
        problems.append("data/live must not be packaged")
    for path in folder.rglob("*"):
        relative = PurePosixPath(path.relative_to(folder).as_posix())
        ours = relative.parts[0] in ("backend", "data") or len(relative.parts) == 1
        if not ours:
            continue  # Third-party packages installed by sam build.
        if FORBIDDEN_PARTS.intersection(relative.parts) or relative.name.endswith(FORBIDDEN_SUFFIXES):
            problems.append(f"must not be packaged: {relative}")
        if relative.parts[0] == "data" and len(relative.parts) > 1 and relative.parts[1] not in STATIC_DATA:
            problems.append(f"unexpected data folder: {relative}")
    top = {p.name for p in folder.iterdir()}
    allowed = {"backend", "data", "requirements.txt", "winterway-build.json"}
    if not built and top - allowed:
        problems.append(f"unexpected top-level entries: {sorted(top - allowed)}")
    if problems:
        raise StagingError("; ".join(problems))
    return problems


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check-built", type=Path, help="check a sam build output folder instead of staging")
    arguments = parser.parse_args()
    if arguments.check_built:
        check_bundle(arguments.check_built, built=True)
        print(f"{arguments.check_built}: required files present, no data/live, nothing forbidden")
        return
    record = stage()
    print(f"{OUT.relative_to(ROOT)}: {len(record['files'])} files from {record['git_commit'][:7]}"
          f"{' (with uncommitted changes)' if record['git_dirty'] else ''}; requirements {record['requirements']}")


if __name__ == "__main__":
    main()
