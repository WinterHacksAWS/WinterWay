"""Property-test settings that do not depend on how busy the machine is.

Hypothesis limits each example to 200 ms of wall-clock time. An example here
needs about 1 ms of work, so that limit only ever fired when the operating
system paused the process, and it failed correct code. What it was meant to
catch, an engine that does too much, is now checked by counting evaluations
in test_engine.py. A test that hangs is stopped by faulthandler_timeout in
pyproject.toml, about a hundred times longer than the slowest test needs.
"""

from hypothesis import HealthCheck, settings

settings.register_profile("winterway", deadline=None, suppress_health_check=[HealthCheck.too_slow])
settings.load_profile("winterway")
