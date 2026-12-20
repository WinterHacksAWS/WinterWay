"""The EXPOSURE_NOT_ASSESSED release: owner exception to PRD 7.1 of 18 December 2026.

Conditions tested: every exposure value UNKNOWN or withheld; withheld values are
null, never zero; nothing implies a pass; timing and official access are still
given, separately; a mandatory notice; the public gate stays closed until a
frontend shows the notice; RULES behaviour unchanged. Weather and notices here
are made up. The replay tests run the stored replay through the private path
only; it is never served publicly.
"""

import copy
import hashlib
import json
import shutil
from dataclasses import replace
from datetime import UTC, datetime, timedelta

import jsonschema
import pytest

from backend.api import gates
from backend.api.boundary import assess_public
from backend.api.context import load_context, load_public
from backend.api.contract import validator
from backend.domain.assess import assess
from backend.domain.c1 import RulesError, load_rules
from backend.domain.models import EXPOSURE_NOT_ASSESSED_NOTICE, WITHHELD_WHEN_NOT_ASSESSED, TripInputs
from scripts.publish_records import publish
from tests.test_context_build import FETCHED, data, encode, make_candidate, notice, refused, request, sample_rules, segment_ids  # noqa: F401

APPROVAL = {"approved_by": "TEST", "approved_utc": "2026-01-01T00:00:00Z"}


def release(rules=(), release="EXPOSURE_NOT_ASSESSED", publishable=True, approval=APPROVAL):
    body = {
        "format": "ww.rules.v1", "ruleset_id": "TEST-NOT-ASSESSED", "release": release, "publishable": publishable,
        "approval": approval, "required_inputs": ["temperature_2m", "dew_point_2m", "precipitation"],
        "optional_inputs": ["snowfall"], "rules": list(rules),
        "default": {"rule_id": "TEST-default", "explanation": "TEST."},
    }
    return json.dumps(body).encode()


def approved(data_bytes):
    return load_rules(data_bytes, (hashlib.sha256(data_bytes).hexdigest(),))


NOT_ASSESSED = approved(release())
COLD = {"rule_id": "TEST-cold", "tier": "MODERATE", "explanation": "TEST.", "rationale": "test", "falsified_by": "test",
        "when": [{"input": "temperature_2m", "operator": "<=", "threshold": 2.5, "unit": "°C"}]}


# --- The rules file -----------------------------------------------------------------


def test_an_approved_not_assessed_release_loads():
    assert NOT_ASSESSED.publishable and NOT_ASSESSED.rules == ()
    assert NOT_ASSESSED.release == "EXPOSURE_NOT_ASSESSED" and NOT_ASSESSED.exposure_assessment == "EXPOSURE_NOT_ASSESSED"


@pytest.mark.parametrize("data_bytes,why", [
    (release([COLD]), "must hold no rule"),
    (release(approval=None), "who approved it"),
    (release(release="RULES"), "RULES release needs rules"),
    (release(release="DRAFT"), "never publishable"),
    (release(publishable=False), "only a DRAFT"),
    (release(release="ANYTHING"), "release must be one of"),
])
def test_bad_releases_are_refused(data_bytes, why):
    with pytest.raises(RulesError, match=why):
        approved(data_bytes)


def test_a_not_assessed_release_off_the_approved_list_is_refused():
    with pytest.raises(RulesError, match="approved list"):
        load_rules(release())


def test_a_file_without_a_release_is_refused():
    body = json.loads(release())
    del body["release"]
    with pytest.raises(RulesError, match="release must be one of"):
        approved(json.dumps(body).encode())


# --- Private paths: LIVE and HISTORICAL_REPLAY -----------------------------------------


def trip(data_dir, mode, rules=NOT_ASSESSED):
    loaded = load_context(data_dir, mode, rules)
    if mode == "LIVE":
        context = replace(loaded.context, evaluated_at=FETCHED)
        departure = FETCHED + timedelta(hours=2)
    else:
        context = loaded.context
        departure = datetime(2026, 1, 23, 4, tzinfo=UTC)  # inside the stored replay window
    result = assess(context, TripInputs("SHIMLA", "NARKANDA", departure, 120, 90, "UNSPECIFIED"))
    validator("AssessResponse").validate(result)
    return loaded, result


def closure(data_dir, provenance, start, end):
    record = notice(data_dir, provenance=provenance)
    record.update(start_utc=start, end_utc=end, published_utc=start, confirmed_utc=start, ingested_utc=start)
    publish(encode(record), data_dir / "evidence", segment_ids(data_dir))


def no_exposure_claims(result):
    """Condition 6: nothing withheld is a number, and nothing implies a pass."""
    assert result["exposure_assessment"] == "EXPOSURE_NOT_ASSESSED"
    assert result["exposure_notice"] == EXPOSURE_NOT_ASSESSED_NOTICE
    assert result["source_limitations"][0] == EXPOSURE_NOT_ASSESSED_NOTICE
    assert result["withheld_fields"] == list(WITHHELD_WHEN_NOT_ASSESSED)
    for name in ("distance_by_tier_m", "new_high_on_return_m", "unknown_pair_m", "jrm", "overrun_result", "adjustment"):
        assert result[name] is None, name  # None, so it can never be read as 0
    assert result["delay_cases"] == [] and result["contiguous_ranges"] == []
    assert result["comparison_segment_id"] is None
    assert result["model_pass"] is False and result["complete"] is False
    assert result["status"] in ("NOT_ADVISABLE_OFFICIAL", "INSUFFICIENT_DATA")
    assert "MODEL_CHECKS_PASS" not in json.dumps(result) and "HIGH_EXPOSURE" not in json.dumps(result)
    traversals = result["outbound"]["traversals"] + result["return"]["traversals"]
    assert {t["exposure_tier"] for t in traversals} == {"UNKNOWN"}
    assert all(t["contributing_factors"] == [] for t in traversals)
    assert {p["outbound_tier"] for p in result["segment_pairs"]} == {"UNKNOWN"}
    assert all(p["new_high_on_return"] is None for p in result["segment_pairs"])
    assert {t["effect"] for t in result["traces"]} == {"UNKNOWN"}
    codes = {w["code"] for w in result["warnings"]}
    assert "EXPOSURE_NOT_ASSESSED" in codes and not codes & {"DATA_MISSING", "HIGH_EXPOSURE", "ELEVATED_EXPOSURE", "MODERATE_EXPOSURE"}
    assert not (result["critical_segment"] or {}).get("issue", "OFFICIAL_BLOCK").endswith("EXPOSURE")
    # Timing is still given.
    assert result["home_arrival_utc"] > result["return_departure_utc"] > result["destination_arrival_utc"]


@pytest.mark.parametrize("mode", ["LIVE", "HISTORICAL_REPLAY"])
def test_missing_official_records_give_timing_and_separate_unknowns(data, mode):
    loaded, result = trip(data, mode)
    no_exposure_claims(result)
    assert result["status"] == "INSUFFICIENT_DATA" and result["critical_segment"] is None
    assert result["access_summary"] == "UNKNOWN" and result["official_records"] == []
    codes = {w["code"] for w in result["warnings"]}
    assert {"EXPOSURE_NOT_ASSESSED", "ACCESS_UNVERIFIED"} <= codes  # two different unknowns, both stated
    assert loaded.response["exposure_assessment"] == "EXPOSURE_NOT_ASSESSED"
    assert loaded.response["exposure_notice"] == EXPOSURE_NOT_ASSESSED_NOTICE
    assert loaded.response["capabilities"]["outlook"] is False
    validator("ContextResponse").validate(loaded.response)


@pytest.mark.parametrize("mode,provenance,start,end", [
    ("LIVE", "REAL", "2026-01-01T00:00:00Z", "2026-01-05T00:00:00Z"),
    ("HISTORICAL_REPLAY", "HISTORICAL", "2026-01-20T00:00:00Z", "2026-01-30T00:00:00Z"),
])
def test_an_official_closure_still_blocks_without_any_exposure_claim(data, mode, provenance, start, end):
    closure(data, provenance, start, end)
    _, result = trip(data, mode)
    no_exposure_claims(result)
    assert result["status"] == "NOT_ADVISABLE_OFFICIAL"
    assert result["blocking_record_ids"] == ["test-closure"]
    assert result["critical_segment"]["issue"] == "OFFICIAL_BLOCK"
    assert result["critical_segment"]["segment_id"] == "r1.s001"
    assert "OFFICIAL_BLOCK" in {w["code"] for w in result["warnings"]}


@pytest.mark.parametrize("mode", ["LIVE", "HISTORICAL_REPLAY"])
def test_unreadable_official_records_refuse_the_context(data, mode):
    pointer = data / "evidence" / "current.json"
    pointer.write_text("{not json", encoding="utf-8")
    assert refused(lambda: load_context(data, mode, NOT_ASSESSED)) == (503, "ROUTE_UNAVAILABLE")


# --- The schema itself rejects exposure claims -------------------------------------------


@pytest.fixture(scope="module")
def unassessed_response(tmp_path_factory):
    folder = tmp_path_factory.mktemp("na")
    from tests.test_context_build import DATA, store_weather
    for part in ("route", "terrain", "evidence", "replay"):
        shutil.copytree(DATA / part, folder / part)
    store_weather(folder)
    return trip(folder, "LIVE")[1]


@pytest.mark.parametrize("edit", [
    lambda r: r.update(distance_by_tier_m={"outbound": dict.fromkeys(("LOW", "MODERATE", "ELEVATED", "HIGH", "UNKNOWN"), 0.0),
                                           "return": dict.fromkeys(("LOW", "MODERATE", "ELEVATED", "HIGH", "UNKNOWN"), 0.0)}),
    lambda r: r.update(new_high_on_return_m=0.0),
    lambda r: r.update(unknown_pair_m=0.0),
    lambda r: r.update(model_pass=True),
    lambda r: r.update(status="MODEL_CHECKS_PASS_ACCESS_UNVERIFIED"),
    lambda r: r.update(status="HIGH_EXPOSURE"),
    lambda r: r.update(exposure_notice=None),
    lambda r: r.update(exposure_notice=""),
    lambda r: r.update(withheld_fields=[]),
    lambda r: r.update(warnings=[w for w in r["warnings"] if w["code"] != "EXPOSURE_NOT_ASSESSED"]),
    lambda r: r["outbound"]["traversals"][0].update(exposure_tier="LOW"),
    lambda r: r["segment_pairs"][0].update(new_high_on_return=False),
    lambda r: r.update(critical_segment={"segment_id": "r1.s001", "leg": "OUTBOUND", "issue": "DATA_MISSING",
                                         "passage_utc": r["outbound"]["traversals"][0]["passage_utc"]}),
], ids=["zero-distances", "zero-new-high", "zero-unknown-pairs", "model-pass", "pass-status", "high-status",
        "no-notice", "empty-notice", "no-withheld-list", "no-warning", "low-tier", "false-new-high", "exposure-critical"])
def test_the_contract_rejects_any_exposure_claim(unassessed_response, edit):
    changed = copy.deepcopy(unassessed_response)
    edit(changed)
    with pytest.raises(jsonschema.ValidationError):
        validator("AssessResponse").validate(changed)


def test_an_assessed_response_cannot_carry_the_notice_or_withhold(unassessed_response):
    changed = copy.deepcopy(unassessed_response)
    changed["exposure_assessment"] = "ASSESSED"
    with pytest.raises(jsonschema.ValidationError):
        validator("AssessResponse").validate(changed)


# --- The public gate -----------------------------------------------------------------------


def test_the_release_gate_is_open_in_the_repository():
    # Opened by the owner on 20 December 2026 (decision E5). Closed cases use the closed_gate fixture.
    assert gates.public_not_assessed_allowed() is True


@pytest.mark.parametrize("mode", ["LIVE", "HISTORICAL_REPLAY"])
def test_a_closed_gate_keeps_the_release_private(data, mode, closed_gate):
    assert refused(lambda: load_public(data, mode, rules=NOT_ASSESSED)) == (503, "RULES_NOT_PUBLISHABLE")
    loaded = load_context(data, mode, NOT_ASSESSED)
    day = "2026-01-01" if mode == "LIVE" else "2026-01-23"
    call = lambda: assess_public(request(loaded, travel_date_local=day), loaded.context, FETCHED)
    assert refused(call) == (503, "RULES_NOT_PUBLISHABLE")


def test_an_open_gate_serves_live_but_never_an_unaccepted_replay(data, monkeypatch):
    monkeypatch.setattr(gates, "load_json", lambda *a: {"exposure_not_assessed_public": {"open": True, "frontend_disclosure_verified": True}})
    loaded = load_public(data, "LIVE", rules=NOT_ASSESSED)
    assert loaded.response["exposure_notice"] == EXPOSURE_NOT_ASSESSED_NOTICE
    result = assess_public(request(loaded, departure_time_local="09:30"), loaded.context, FETCHED)
    no_exposure_claims(result)
    make_candidate(data)
    assert refused(lambda: load_public(data, "HISTORICAL_REPLAY", rules=NOT_ASSESSED)) == (503, "REPLAY_UNAVAILABLE")


@pytest.mark.parametrize("gate", [
    {"open": True, "frontend_disclosure_verified": False},
    {"open": False, "frontend_disclosure_verified": True},
    {"open": "true", "frontend_disclosure_verified": True},
    {},
])
def test_only_an_exactly_open_gate_opens(monkeypatch, gate):
    monkeypatch.setattr(gates, "load_json", lambda *a: {"exposure_not_assessed_public": gate})
    assert gates.public_not_assessed_allowed() is False


# --- RULES behaviour is unchanged ------------------------------------------------------------


def test_a_rules_release_still_gives_the_full_assessment(data):
    _, result = trip(data, "LIVE", sample_rules(publishable=True))
    assert result["exposure_assessment"] == "ASSESSED" and result["exposure_notice"] is None
    assert result["withheld_fields"] == [] and result["distance_by_tier_m"] is not None
    assert result["jrm"] is not None and result["adjustment"] is not None and len(result["delay_cases"]) == 3
    assert "EXPOSURE_NOT_ASSESSED" not in {w["code"] for w in result["warnings"]}


def test_the_engine_refuses_to_answer_if_an_unassessed_trip_could_pass():
    """Unreachable with real rules; pins the guard that would stop such an answer."""
    from types import SimpleNamespace

    from backend.domain.assess import _check_not_assessed
    from backend.domain.models import Tier, TripStatus

    unknown = SimpleNamespace(exposure=SimpleNamespace(tier=Tier.UNKNOWN))
    for status, passed, tier in [
        (TripStatus.MODEL_CHECKS_PASS_ACCESS_UNVERIFIED, True, Tier.UNKNOWN),
        (TripStatus.HIGH_EXPOSURE, False, Tier.UNKNOWN),
        (TripStatus.INSUFFICIENT_DATA, False, Tier.LOW),
    ]:
        bad = SimpleNamespace(model_pass=passed, status=status,
                              traversals=(SimpleNamespace(exposure=SimpleNamespace(tier=tier)), unknown))
        with pytest.raises(RuntimeError):
            _check_not_assessed(bad)
    _check_not_assessed(SimpleNamespace(model_pass=False, status=TripStatus.INSUFFICIENT_DATA, traversals=(unknown,)))


def test_every_unassessed_trip_goes_through_the_guard(data, monkeypatch):
    import backend.domain.assess as engine

    seen = []
    real = engine._check_not_assessed
    monkeypatch.setattr(engine, "_check_not_assessed", lambda t: seen.append(t) or real(t))
    trip(data, "LIVE")
    assert len(seen) == 1
