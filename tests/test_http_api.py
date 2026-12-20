"""M4: the API over HTTP. Road and terrain are real; the weather and notices here are made up."""

import json
import logging

import pytest
from fastapi.testclient import TestClient

from backend.api import gates, handler
from backend.api.contract import validator
from backend.domain.models import EXPOSURE_NOT_ASSESSED_NOTICE
from scripts.local_api import PREVIEW, create_app
from scripts.publish_records import publish
from tests.test_context_build import FETCHED, data, encode, notice, segment_ids  # noqa: F401

LOCAL = {"base_url": "http://127.0.0.1:8000", "client": ("127.0.0.1", 50000)}


def client(data_dir, preview=True, **changes):
    return TestClient(create_app(data_dir, preview, clock=lambda: FETCHED), **{**LOCAL, **changes})


@pytest.fixture
def preview(data):  # noqa: F811
    return client(data)


def trip(context_id):
    return {
        "schema_version": "ww.v1", "context_id": context_id, "mode": "LIVE",
        "origin_waypoint_id": "SHIMLA", "destination_waypoint_id": "NARKANDA",
        "travel_date_local": "2026-01-01", "departure_time_local": "09:30", "timezone": "Asia/Kolkata",
        "stay_minutes": 120, "selected_delay_min": 0, "vehicle_class": "UNSPECIFIED",
    }


def context_id(api):
    return api.get("/v1/context?mode=LIVE").json()["context_id"]


def refusal(response):
    validator("ErrorResponse").validate(response.json())
    return response.status_code, response.json()["code"]


def test_context_then_assess(preview):
    answer = preview.get("/v1/context?mode=LIVE")
    assert answer.status_code == 200 and answer.headers["cache-control"] == "no-store"
    context = answer.json()
    validator("ContextResponse").validate(context)
    assert context["exposure_notice"] is None  # the packaged snowfall rule assesses exposure

    answer = preview.post("/v1/assess", json=trip(context["context_id"]))
    assert answer.status_code == 200
    result = answer.json()
    validator("AssessResponse").validate(result)
    assert result["exposure_notice"] is None
    # The made-up weather has no snowfall; with no official source, access stays unverified.
    assert result["status"] == "MODEL_CHECKS_PASS_ACCESS_UNVERIFIED" and result["model_pass"] is True
    assert {t["exposure_tier"] for t in result["outbound"]["traversals"]} == {"LOW"}
    assert result["home_arrival_utc"] > result["return_departure_utc"] > result["destination_arrival_utc"]


def test_the_rule_free_release_still_says_so(data, not_assessed_release):  # noqa: F811
    api = client(data)
    context = api.get("/v1/context?mode=LIVE").json()
    assert context["exposure_notice"] == EXPOSURE_NOT_ASSESSED_NOTICE
    result = api.post("/v1/assess", json=trip(context["context_id"])).json()
    assert result["exposure_notice"] == EXPOSURE_NOT_ASSESSED_NOTICE
    assert result["status"] == "INSUFFICIENT_DATA" and result["model_pass"] is False
    assert {t["exposure_tier"] for t in result["outbound"]["traversals"]} == {"UNKNOWN"}


def test_an_official_closure_is_served(data):  # noqa: F811
    record = notice(data, provenance="REAL")
    start, end = "2026-01-01T00:00:00Z", "2026-01-02T00:00:00Z"
    record.update(start_utc=start, end_utc=end, published_utc=start, confirmed_utc=start, ingested_utc=start)
    publish(encode(record), data / "evidence", segment_ids(data))
    api = client(data)
    result = api.post("/v1/assess", json=trip(context_id(api))).json()
    validator("AssessResponse").validate(result)
    assert result["status"] == "NOT_ADVISABLE_OFFICIAL"


# --- The gate -------------------------------------------------------------------


def test_the_public_api_is_closed_while_the_gate_is(data, closed_gate, not_assessed_release):  # noqa: F811
    known = context_id(client(data))
    public = client(data, preview=False)
    assert refusal(public.get("/v1/context?mode=LIVE")) == (503, "RULES_NOT_PUBLISHABLE")
    assert refusal(public.post("/v1/assess", json=trip(known))) == (503, "RULES_NOT_PUBLISHABLE")


def test_the_gate_holds_back_only_a_release_that_assesses_nothing(data, closed_gate):  # noqa: F811
    public = client(data, preview=False)
    known = public.get("/v1/context?mode=LIVE")
    assert known.status_code == 200
    answer = public.post("/v1/assess", json=trip(known.json()["context_id"]))
    assert answer.status_code == 200 and answer.json()["exposure_assessment"] == "ASSESSED"


def test_the_app_and_the_handler_are_public_unless_told_otherwise(data, closed_gate, not_assessed_release):  # noqa: F811
    default = TestClient(create_app(data), **LOCAL)
    assert refusal(default.get("/v1/context?mode=LIVE")) == (503, "RULES_NOT_PUBLISHABLE")
    status, body = handler.handle("GET", "/v1/context", {"mode": "LIVE"}, b"", data)
    assert (status, body["code"]) == (503, "RULES_NOT_PUBLISHABLE")


def test_preview_and_open_public_api_answer_the_same(data, preview, monkeypatch):  # noqa: F811
    request = trip(context_id(preview))
    expected = preview.post("/v1/assess", json=request).json()
    monkeypatch.setattr(gates, "load_json", lambda *a: {"exposure_not_assessed_public": {"open": True, "frontend_disclosure_verified": True}})
    public = client(data, preview=False)
    assert public.post("/v1/assess", json=request).json() == expected
    assert public.get("/v1/context?mode=HISTORICAL_REPLAY").json()["mode"] == "HISTORICAL_REPLAY"


@pytest.mark.parametrize("changes", [
    {"client": ("192.168.1.20", 50000)},
    {"base_url": "http://example.ngrok.app"},
    {"base_url": "http://192.168.1.10:8000"},
])
def test_the_preview_answers_only_to_this_computer(data, changes):  # noqa: F811
    answer = client(data, **changes).get("/v1/context?mode=LIVE")
    assert answer.status_code == 403 and set(answer.json()) == {"message"}


def test_only_the_local_frontend_may_read_the_preview(preview):
    allowed = preview.get("/v1/context?mode=LIVE", headers={"Origin": "http://localhost:5173"})
    assert allowed.headers["access-control-allow-origin"] == "http://localhost:5173"
    other = preview.get("/v1/context?mode=LIVE", headers={"Origin": "https://example.com"})
    assert "access-control-allow-origin" not in other.headers


# --- Refusals -------------------------------------------------------------------


@pytest.mark.parametrize("query", ["", "?mode=TEST_FIXTURE", "?mode=live"])
def test_unsupported_modes(preview, query):
    answer = preview.get(f"/v1/context{query}")
    assert refusal(answer) == (400, "VALIDATION_ERROR")
    assert answer.json()["allowed_values"] == ["LIVE", "HISTORICAL_REPLAY"]


def test_the_accepted_replay_is_served_and_presets_are_not(preview):
    assert preview.get("/v1/context?mode=HISTORICAL_REPLAY").json()["mode"] == "HISTORICAL_REPLAY"
    assert refusal(preview.get("/v1/context?mode=LIVE&replay_preset_id=x")) == (400, "SIMULATION_NOT_ALLOWED")


@pytest.mark.parametrize("body", [
    b"", b"{", b"\xff\xfe", b"[]", b"null", b'"text"', b"[" * 10_000, b'{"a":' + b"9" * 5_000 + b"}",
    b'{"a":"' + b"x" * 1_000_000 + b'"}', b'{"mode":["LIVE"]}', b'{"mode":"LIVE"}',
], ids=["empty", "cut-short", "not-utf8", "list", "null", "text", "nested", "huge-number", "too-large", "mode-list", "fields-missing"])
def test_malformed_bodies(preview, body):
    assert refusal(preview.post("/v1/assess", content=body)) == (400, "VALIDATION_ERROR")


@pytest.mark.parametrize("changes,expected", [
    ({"stay_minutes": 241}, (400, "VALIDATION_ERROR")),
    ({"unknown": 1}, (400, "VALIDATION_ERROR")),
    ({"departure_time_local": "07:00"}, (400, "VALIDATION_ERROR")),  # Before the clock, 07:30.
    ({"travel_date_local": "2026-01-09"}, (400, "VALIDATION_ERROR")),  # Beyond the forecast.
    ({"context_id": "ctx_old"}, (409, "CONTEXT_CHANGED")),
])
def test_refused_trips(preview, changes, expected):
    assert refusal(preview.post("/v1/assess", json={**trip(context_id(preview)), **changes})) == expected


def test_missing_weather(data, preview):  # noqa: F811
    (data / "live" / "current.json").unlink()
    assert refusal(preview.get("/v1/context?mode=LIVE")) == (503, "WEATHER_UNAVAILABLE")


# --- Outside the contract ---------------------------------------------------------


def test_unknown_paths_and_methods(preview):
    for answer, status in (
        (preview.get("/v1/outlook"), 404), (preview.get("/"), 404),
        (preview.get("/v1/assess"), 405), (preview.put("/v1/context"), 405), (preview.get("/v1/routes"), 405),
    ):
        assert answer.status_code == status and set(answer.json()) == {"message", "correlation_id"}
    # E6 (AP-12): POST /v1/context takes a route key, so an empty body is a contract error, not a 405.
    empty = preview.post("/v1/context", json={})
    assert empty.status_code == 400 and empty.json()["code"] == "VALIDATION_ERROR"


def test_an_unexpected_error_leaks_nothing_and_can_be_traced(preview, monkeypatch, caplog):
    request = trip(context_id(preview))

    def broken(*_):
        raise RuntimeError("secret detail")

    monkeypatch.setattr("scripts.local_api.assess", broken)
    with caplog.at_level(logging.ERROR, "winterway.api"):
        answer = preview.post("/v1/assess", json=request, headers={"Origin": "http://localhost:5173"})
    assert answer.status_code == 500
    assert set(answer.json()) == {"message", "correlation_id"} and "secret" not in json.dumps(answer.json())
    assert answer.json()["correlation_id"] in caplog.text and "secret detail" in caplog.text
    assert "access-control-allow-origin" in answer.headers  # So the frontend can show the failure.


def test_a_missing_trace_is_logged_and_the_status_still_served(data, caplog):  # noqa: F811
    """PRD 11.3: the explanation is flagged and logged; the answer is not withheld."""
    local = client(data)
    request = trip(context_id(local))
    with caplog.at_level(logging.ERROR, logger="winterway.api"):
        complete = local.post("/v1/assess", json=request).json()
    assert "decision trace unavailable" not in caplog.text

    def without_one_trace(*args):
        reply = PREVIEW.assess(*args)
        return reply | {"traces": reply["traces"][1:]}

    with caplog.at_level(logging.ERROR, logger="winterway.api"):
        status, reply = handler.handle("POST", "/v1/assess", {}, json.dumps(request).encode(), data,
                                       handler.Service(PREVIEW.load, without_one_trace), now=FETCHED)
    assert (status, reply["status"]) == (200, complete["status"])
    assert f"decision trace unavailable for plan {complete['plan_id']}: 1 missing" in caplog.text
