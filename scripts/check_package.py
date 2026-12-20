"""Prove the packaged backend starts on its own: python -m scripts.check_package

Builds the wheel, installs it in a new environment in a temporary folder, and
runs it there, away from the repository. Needs internet access for pip.
This checks the machine it runs on. It says nothing about Linux or Lambda.
"""

import platform
import subprocess
import sys
import tempfile
import venv
import zipfile
from pathlib import Path

from scripts.common import ROOT

SMOKE = '''
import importlib, pkgutil, sys
from datetime import UTC, datetime
import backend
assert "site-packages" in backend.__file__, backend.__file__
names = [m.name for m in pkgutil.walk_packages(backend.__path__, "backend.")]
for name in names:
    importlib.import_module(name)

from backend.api.boundary import ApiError, assess_public
from backend.domain.assess import assess
from backend.domain.models import (Context, Exposure, Provenance, Route, Segment, Tier, TripInputs, WeatherFreshness)
start = datetime(2026, 1, 1, tzinfo=UTC)
context = Context("package-check", "PACKAGE_CHECK", start, Route((Segment("A", 0, 1_400_000),), {"START": 0, "END": 1_400_000}),
                  lambda segment, passage: Exposure(Tier.LOW), start, datetime(2026, 1, 3, tzinfo=UTC),
                  WeatherFreshness.FRESH, Provenance.SIMULATED, False, {})
try:
    assess_public({"stay_minutes": "long"}, context)
except ApiError as error:
    assert (error.status, error.body["code"]) == (400, "VALIDATION_ERROR"), error.body
else:
    raise SystemExit("bad input was accepted")
result = assess(context, TripInputs("START", "END", datetime(2026, 1, 1, 6, tzinfo=UTC), 60, None, "UNSPECIFIED"))
assert result["status"] == "MODEL_CHECKS_PASS_ACCESS_UNVERIFIED", result["status"]
from backend.api.context import packaged_rules
packaged = packaged_rules()
assert packaged.publishable and packaged.release == "RULES", "the packaged rules must be an approved RULES release"
assert [r.rule_id for r in packaged.rules] == ["C1-FREEZING-PRECIPITATION", "C1-SNOWFALL-FORECAST", "C1-FREEZING-AIR"], "the packaged rules must be the owner's three levels (E8)"
from backend.api.context import public_not_assessed_allowed
assert public_not_assessed_allowed() is True, "the owner opened the exposure-not-assessed release to the public (E5)"
print(f"{len(names)} modules import, bad input is refused, a synthetic trip is assessed, the owner's three weather levels are packaged and approved")
'''


def run(*command, cwd) -> str:
    done = subprocess.run(command, cwd=cwd, capture_output=True, text=True, encoding="utf-8")
    if done.returncode:
        raise SystemExit(f"{' '.join(map(str, command))} failed:\n{done.stdout}{done.stderr}")
    return done.stdout.strip()


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="winterway-package-") as name:
        work = Path(name)
        # Build from a copy, so no build folders appear in the repository.
        tracked = run("git", "ls-files", "-co", "--exclude-standard", "-z", cwd=ROOT).split("\0")
        for file in filter(None, tracked):
            if (ROOT / file).is_file():
                (work / "src" / file).parent.mkdir(parents=True, exist_ok=True)
                (work / "src" / file).write_bytes((ROOT / file).read_bytes())
        run(sys.executable, "-m", "pip", "wheel", "-q", "--no-deps", "-w", work / "dist", work / "src", cwd=work)
        wheel = next((work / "dist").glob("*.whl"))
        files = zipfile.ZipFile(wheel).namelist()
        for needed in (
            "backend/contracts/ww.v1.schema.json", "backend/config/weather.json",
            "backend/config/c1_ruleset.json", "backend/config/approved_rulesets.json", "backend/config/release_gates.json",
            "backend/config/areas.json",
        ):
            if needed not in files:
                raise SystemExit(f"{needed} is not in the package")
        stray = [f for f in files if "test" in f or "fixture" in f or f.endswith((".yaml", ".mjs"))]
        if stray:
            raise SystemExit(f"files that must not ship: {stray}")
        venv.create(work / "env", with_pip=True)
        python = next(p for p in (work / "env/Scripts/python.exe", work / "env/bin/python") if p.exists())
        run(python, "-m", "pip", "install", "-q", wheel, cwd=work)
        print(run(python, "-c", SMOKE, cwd=work))
        print(f"{wheel.name}: {len(files)} files, checked on {platform.system()}, Python {platform.python_version()}")


if __name__ == "__main__":
    main()
