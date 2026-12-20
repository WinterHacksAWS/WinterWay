"""Owner decision D1 (18 December 2026): every exposure category stays UNKNOWN.

That release (E2, E3) was packaged until the owner approved the snowfall prototype on 20 December
2026 (tests/test_c1_snowfall_prototype.py). It is still on the approved list and its code path is
still in the product, so these tests keep it pinned, served from tests/fixtures/rules/.
The weather used here is made up (see tests/test_context_build.py).
"""

import json
from dataclasses import replace
from datetime import timedelta

from backend.api.context import load_context, load_public
from backend.domain.assess import assess
from backend.domain.models import TripInputs
from tests.conftest import not_assessed_rules
from tests.test_context_build import FETCHED, data, refused  # noqa: F401 - `data` is a fixture


def test_the_archived_release_holds_no_rule():
    rules = not_assessed_rules()  # the approved E2/E3 release
    assert rules.rules == () and rules.publishable is True and rules.release == "EXPOSURE_NOT_ASSESSED"
    assert rules.exposure_assessment == "EXPOSURE_NOT_ASSESSED"


def _trip(data):
    loaded = load_context(data, "LIVE", not_assessed_rules())
    loaded = replace(loaded, context=replace(loaded.context, evaluated_at=FETCHED))
    return assess(loaded.context, TripInputs("SHIMLA", "NARKANDA", loaded.hours[0] + timedelta(hours=2), 120, None, "UNSPECIFIED"))


def test_every_segment_is_unknown_and_no_trip_passes(data):
    result = _trip(data)
    assert {t["effect"] for t in result["traces"]} == {"UNKNOWN"}
    assert result["status"] == "INSUFFICIENT_DATA" and result["model_pass"] is False
    assert "MODEL_CHECKS_PASS" not in json.dumps(result)
    assert all(t["exposure_tier"] == "UNKNOWN" for leg in ("outbound", "return") for t in result[leg]["traversals"])
    assert result["distance_by_tier_m"] is None  # withheld, never a table of zeros


def test_access_stays_separate_from_exposure(data):
    result = _trip(data)
    segments = result["outbound"]["traversals"] + result["return"]["traversals"]
    # Exposure says nothing about access: with no official records, access is UNKNOWN too, never OPEN.
    assert {s["accessibility"] for s in segments} == {"UNKNOWN"}


def test_the_public_api_serves_nothing_while_its_gate_is_closed(data, closed_gate, not_assessed_release):
    assert refused(lambda: load_public(data, "LIVE")) == (503, "RULES_NOT_PUBLISHABLE")
    assert refused(lambda: load_public(data, "HISTORICAL_REPLAY")) == (503, "RULES_NOT_PUBLISHABLE")
