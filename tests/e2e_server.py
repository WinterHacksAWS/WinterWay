"""The real local API for the browser tests: python -m tests.e2e_server <live|closed|public|area> <port>

Uses the stored forecast with the clock fixed half an hour after it was fetched,
so the tests give the same answer on any day, with the packaged exposure rules (the owner's snowfall prototype since
20 December 2026). `closed` adds a made-up closure and a made-up restriction to a temporary copy of the data. `public`
answers as the public API with the archived rule-free release and its release gate closed, whatever
config/release_gates.json says: the owner opened it on 20 December 2026 (decision E5), the gate holds back only a
release that assesses nothing, and the closed case must stay tested. `area` (E6) adds the tiny MADE-UP area of tests/fixtures/tiny_area as data/areas, with
an INVENTED area forecast fetched at the stored forecast's time, and serves the area's place list and coverage at
/areas/ as the website's own address does in production (the preview forwards /areas here). Never shipped.
"""

import shutil
import sys
import tempfile
from datetime import timedelta
from pathlib import Path

import uvicorn
from starlette.routing import Mount
from starlette.staticfiles import StaticFiles

from backend.api import alerts, gates
from backend.api.context import load_context, packaged_rules
from backend.domain.timing import iso_utc
from backend.io.cap_alerts import Alerts
from scripts.common import ROOT
from scripts.local_api import create_app
from scripts.publish_records import publish
from tests.test_context_build import encode, notice, segment_ids


def main(scenario: str, port: int) -> None:
    with tempfile.TemporaryDirectory(prefix="winterway-e2e-") as name:
        data = Path(name)
        for part in ("route", "terrain", "evidence", "replay", "live"):
            shutil.copytree(ROOT / "data" / part, data / part)
        fetched = load_context(data, "LIVE", packaged_rules()).context.forecast_fetched
        if scenario == "closed":
            start = iso_utc(fetched)
            times = dict(start_utc=start, end_utc=iso_utc(fetched + timedelta(days=3)), published_utc=start, confirmed_utc=start, ingested_utc=start)
            closure = notice(data, "test-closure") | times
            restriction = notice(data, "test-restriction") | times | {"kind": "RESTRICTED", "segment_ids": ["r1.s030"], "text": "TEST restriction"}
            publish(encode(closure, restriction), data / "evidence", segment_ids(data))
        if scenario == "public":
            closed = {"exposure_not_assessed_public": {"open": False, "frontend_disclosure_verified": False}}
            gates.load_json = lambda *a: closed
            serve_archived_release()
        # The government feed as it looks with no alert in force, so the tests need no network.
        alerts._source = Alerts(lambda url: b"<html>CAP</html>")
        app = create_app(data, preview=scenario != "public", clock=lambda: fetched + timedelta(minutes=30))
        if scenario == "area":
            site = add_area(data, Path(name) / "site", fetched)
            app.router.routes.insert(0, Mount("/areas", StaticFiles(directory=site)))  # Before the API's catch-all route
        uvicorn.run(app, host="127.0.0.1", port=port, proxy_headers=False, log_level="warning")


def serve_archived_release() -> None:
    """The rule-free release of 18 December 2026, which the closed gate holds back, in every place the API loads rules."""
    from backend.api import area_context, context
    from scripts import local_api
    from tests.conftest import not_assessed_rules

    rules = not_assessed_rules()
    for module in (context, area_context, local_api):
        module.packaged_rules = lambda: rules


def add_area(data: Path, site: Path, fetched) -> Path:
    """The tiny made-up area and an invented forecast for it; returns the folder of its website files."""
    from backend.io.area_asset import BROWSER_FILES, current_area, load_settings
    from tests.area_testing import FIXTURE, publish_invented_forecast

    shutil.copytree(FIXTURE, data / "areas")
    area = current_area(data / "areas", tuple(load_settings()["road"]["classes"]))
    publish_invented_forecast(data, area, fetched)
    (site / area.version).mkdir(parents=True)
    for name in BROWSER_FILES:  # Only what the website loads, as in frontend/public/areas/
        shutil.copyfile(data / "areas" / area.version / name, site / area.version / name)
    return site


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]))
