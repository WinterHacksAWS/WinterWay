"""Property-test settings that do not depend on how busy the machine is.

Hypothesis limits each example to 200 ms of wall-clock time. An example here
needs about 1 ms of work, so that limit only ever fired when the operating
system paused the process, and it failed correct code. What it was meant to
catch, an engine that does too much, is now checked by counting evaluations
in test_engine.py. A test that hangs is stopped by faulthandler_timeout in
pyproject.toml, about a hundred times longer than the slowest test needs.
"""

import pytest
from hypothesis import HealthCheck, settings

settings.register_profile("winterway", deadline=None, suppress_health_check=[HealthCheck.too_slow])
settings.load_profile("winterway")


@pytest.fixture
def closed_gate(monkeypatch):
    """Close the public release gate for one test, whatever config/release_gates.json says.

    The owner opened the gate on 20 December 2026 (decision E5). The closed case must stay tested.
    """
    from backend.api import gates

    closed = {"exposure_not_assessed_public": {"open": False, "frontend_disclosure_verified": False}}
    monkeypatch.setattr(gates, "load_json", lambda *a: closed)


NOT_ASSESSED_FILE = "tests/fixtures/rules/exposure_not_assessed.json"


def not_assessed_rules():
    """The owner's EXPOSURE_NOT_ASSESSED release (E2, E3), packaged from 18 to 20 December 2026.

    Still on the approved list, so it loads as the real release did; its code path stays tested.
    """
    from backend.domain.c1 import load_rules
    from backend.resources import load_json
    from scripts.common import ROOT

    approved = tuple(load_json("config", "approved_rulesets.json")["approved_sha256"])
    return load_rules((ROOT / NOT_ASSESSED_FILE).read_bytes(), approved)


def serve_not_assessed(patch: pytest.MonkeyPatch):
    """Make the API serve the archived EXPOSURE_NOT_ASSESSED release, as if it were still packaged."""
    from backend.api import area_context, context
    from scripts import local_api  # the preview imports the name itself

    rules = not_assessed_rules()
    for module in (context, area_context, local_api):
        patch.setattr(module, "packaged_rules", lambda: rules)
    return rules


@pytest.fixture
def not_assessed_release(monkeypatch):
    """The archived EXPOSURE_NOT_ASSESSED release, served for one test."""
    return serve_not_assessed(monkeypatch)


def use_earlier_window(patch) -> None:
    """The 48 hours offered before E9, under which the pilot answers were recorded."""
    from datetime import timedelta

    from backend.api import area_context, context

    for module in (context, area_context):
        patch.setattr(module, "LIVE_HORIZON", timedelta(hours=48))


@pytest.fixture
def earlier_window(monkeypatch):
    use_earlier_window(monkeypatch)
