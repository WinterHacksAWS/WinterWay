"""The ForecastIngestionFn Lambda handler, against moto. No real AWS, no network."""

import json
import logging
from datetime import timedelta
from types import SimpleNamespace

import pytest

from tests.moto_aws import BUCKET, TABLE, aws

from backend.io.aws_store import S3DynamoStore  # noqa: E402
from backend.jobs import handler  # noqa: E402
from backend.jobs.ingest import DUPLICATE_SLOT, FAILED, PUBLISHED  # noqa: E402
from scripts.common import ROOT  # noqa: E402
from tests.test_ingest import LAG, SLOT_15, Provider  # noqa: E402

CONTEXT = SimpleNamespace(aws_request_id="0f9c1d2e-aaaa-bbbb-cccc-1234567890ab")
EVENT = {"scheduled_time": "2026-01-01T15:00:00Z"}
FETCHED = SLOT_15 + LAG


@pytest.fixture
def env(monkeypatch):
    with aws(monkeypatch):
        monkeypatch.setenv("WW_STATIC_DATA", str(ROOT / "data"))
        handler._points_cache.clear()
        yield


def invoke(event=EVENT, provider=None, **options):
    return handler.run(event, CONTEXT, fetch=provider or Provider(FETCHED), now=lambda: FETCHED,
                       sleep=lambda s: None, **options)


def test_a_scheduled_event_publishes_through_s3_and_dynamodb(env):
    result = invoke()
    assert result["outcome"] == PUBLISHED and result["error_code"] is None
    assert result["slot_id"] == "2026-01-01T15:00:00Z"
    assert result["invocation_id"] == CONTEXT.aws_request_id
    assert result["correlation_id"] == "ingest-20260101T150000Z-0f9c1d2e-aaa"
    assert result["provider_calls"] == 3
    json.dumps(result)  # Returned to Lambda: must be JSON-safe.
    pointer = S3DynamoStore(BUCKET, TABLE).read_pointer()
    assert pointer.snapshot_id == result["snapshot_id"] and pointer.invocation_id == CONTEXT.aws_request_id


def test_a_redelivered_event_is_the_same_slot_and_a_no_op(env):
    invoke()
    provider = Provider(FETCHED)
    again = invoke({"scheduled_time": "2026-01-01T15:00:00Z"}, provider)
    assert again["outcome"] == DUPLICATE_SLOT and provider.calls == []


def test_the_lambda_entry_point_is_run_with_real_dependencies(monkeypatch):
    seen = []
    monkeypatch.setattr(handler, "run", lambda event, context, **options: seen.append((event, context, options)) or "r")
    assert handler.lambda_handler(EVENT, CONTEXT) == "r"
    assert seen == [(EVENT, CONTEXT, {})]  # No test hooks: the real provider, clock and store.


def test_the_default_fetch_is_the_real_http_client(env, monkeypatch):
    used = []
    monkeypatch.setattr(handler.job, "ingest", lambda store, points, **options: used.append(options["fetch"])
                        or handler.job.IngestionResult(FAILED, "s", "i", "c"))
    handler.run(EVENT, CONTEXT)
    assert used == [handler.job.http_fetch]


@pytest.mark.parametrize("event", [
    {"time": "2026-01-01T15:00:00Z"},  # An EventBridge rule event.
    {"scheduled_time": "2026-01-01T16:59:59Z"},  # Late start, same slot.
])
def test_accepted_event_shapes(env, event):
    assert invoke(event)["slot_id"] == "2026-01-01T15:00:00Z"


@pytest.mark.parametrize("event", [
    None, [], "2026-01-01T15:00:00Z", {}, {"scheduled_time": None}, {"scheduled_time": "yesterday"},
    {"scheduled_time": "2026-01-01T15:00:00"},  # No offset: refused rather than guessed.
    {"scheduled_time": "2026-01-01T20:30:00+05:30"},  # Not UTC.
    {"scheduled_time": "2" * 100},
])
def test_bad_events_fail_safely_without_calling_the_provider(env, event):
    provider = Provider(FETCHED)
    result = invoke(event, provider)
    assert result == {
        "outcome": FAILED, "slot_id": None, "invocation_id": CONTEXT.aws_request_id, "correlation_id": None,
        "snapshot_id": None, "error_code": "INVALID_EVENT", "provider_calls": 0,
    }
    assert provider.calls == []


@pytest.mark.parametrize("missing", ["WW_BUCKET", "WW_TABLE"])
def test_missing_configuration_is_reported_not_raised(env, monkeypatch, missing):
    monkeypatch.delenv(missing)
    assert invoke()["error_code"] == "CONFIG_INVALID"


@pytest.mark.parametrize("attempts", ["0", "6", "many"])
def test_the_retry_setting_is_bounded(env, monkeypatch, attempts):
    monkeypatch.setenv("WW_FETCH_ATTEMPTS", attempts)
    assert invoke()["error_code"] == "CONFIG_INVALID"


def test_the_retry_setting_is_passed_to_ingestion(env, monkeypatch):
    from backend.jobs.ingest import FetchError

    monkeypatch.setenv("WW_FETCH_ATTEMPTS", "2")
    down = Provider(FETCHED, forecast=[FetchError("PROVIDER_HTTP_ERROR", True, 503)])
    result = invoke(provider=down)
    assert result["outcome"] == FAILED and result["provider_calls"] == 2


def test_a_missing_bundled_route_fails_safely(env, monkeypatch, tmp_path):
    monkeypatch.setenv("WW_STATIC_DATA", str(tmp_path))
    provider = Provider(FETCHED)
    assert invoke(provider=provider)["error_code"] == "ROUTE_UNAVAILABLE" and provider.calls == []


def test_points_are_read_once_per_container(env, monkeypatch):
    calls = []
    real = handler.job.points_from_route
    monkeypatch.setattr(handler.job, "points_from_route", lambda data: calls.append(data) or real(data))
    invoke()
    invoke({"scheduled_time": "2026-01-01T18:00:00Z"},
           Provider(SLOT_15 + timedelta(hours=3) + LAG), )
    assert len(calls) == 1


def test_handler_logs_are_json_and_carry_the_request_id(env, caplog):
    with caplog.at_level(logging.INFO, logger="winterway"):
        invoke()
    lines = [json.loads(r.getMessage()) for r in caplog.records if r.name == "winterway.ingest"]
    assert lines and {line["invocation_id"] for line in lines} == {CONTEXT.aws_request_id}


def test_without_a_context_an_invocation_id_is_generated(env):
    result = handler.run(EVENT, None, fetch=Provider(FETCHED), now=lambda: FETCHED, sleep=lambda s: None)
    assert result["outcome"] == PUBLISHED and len(result["invocation_id"]) == 32
