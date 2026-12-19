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
