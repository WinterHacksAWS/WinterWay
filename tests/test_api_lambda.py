"""The CoreApiFn Lambda adapter: HTTP API v2 events through the existing handler, against moto.

Road, terrain and notices are the real pinned assets; the weather is the made-up
snapshot of tests/test_context_build.py, uploaded to a moto bucket with a pointer.
No real AWS, no network, no provider call.
"""

import base64
import json
import logging
import socket
import urllib.request
import uuid

import pytest

from tests.moto_aws import BUCKET, TABLE, aws

from backend.api import gates, lambda_entry  # noqa: E402
from backend.api.contract import validator  # noqa: E402
from backend.api.handler import MAX_BODY_BYTES, handle  # noqa: E402
from backend.io.aws_store import S3DynamoStore  # noqa: E402
from backend.io.store import Pointer, StoreError  # noqa: E402
from backend.jobs import ingest as job  # noqa: E402
from backend.jobs.ingest import object_keys  # noqa: E402
from scripts.common import ROOT  # noqa: E402
from tests.test_context_build import FETCHED, store_weather  # noqa: E402
from tests.test_http_api import trip  # noqa: E402

OPEN_GATE = {"exposure_not_assessed_public": {"open": True, "frontend_disclosure_verified": True}}
ORIGIN = "https://main.example.amplifyapp.com"


@pytest.fixture
def env(monkeypatch, tmp_path):
    with aws(monkeypatch) as clients:
        monkeypatch.setenv("WW_STATIC_DATA", str(ROOT / "data"))
        monkeypatch.setenv("WW_CACHE_DIR", str(tmp_path / "cache"))
        monkeypatch.delenv("WW_ALLOWED_ORIGINS", raising=False)
        lambda_entry.reset_container()
        yield clients
        lambda_entry.reset_container()


@pytest.fixture
def open_gate(monkeypatch):
    monkeypatch.setattr(gates, "load_json", lambda *a: OPEN_GATE)


@pytest.fixture
def store(env):
    return S3DynamoStore(BUCKET, TABLE)


def publish(store, tmp_path, fetched=FETCHED, slot="2026-01-01T00:00:00Z", **changes) -> Pointer:
    """Build a snapshot exactly as the local publisher does, upload it, and point at it."""
    source = tmp_path / f"build-{uuid.uuid4().hex}"
    store_weather(source, fetched, **changes)
    current = json.loads((source / "live" / "current.json").read_text(encoding="utf-8"))
    folder = current["folder"]
    payload_key, manifest_key = object_keys(folder)
    manifest_bytes = (source / "live" / folder / "manifest.json").read_bytes()
    store.put_object_if_absent(payload_key, (source / "live" / folder / "payload.json").read_bytes())
    store.put_object_if_absent(manifest_key, manifest_bytes)
    manifest = json.loads(manifest_bytes)
    pointer = Pointer(folder, current["manifest_sha256"], slot, manifest["snapshot_id"], manifest["model_id"],
                      manifest["fetched_utc"], manifest["model_run_started_utc"], "2026-01-01T00:00:00Z",
                      "2026-01-03T00:00:00Z", "inv", "corr", manifest["fetched_utc"])
    assert store.publish_pointer_if_newer(pointer)
    return pointer


def event(method="GET", path="/v1/context", query=None, body=None, origin=None, b64=False, stage="$default"):
    built = {
        "version": "2.0", "routeKey": "$default", "rawPath": path, "rawQueryString": "",
        "headers": {"content-type": "application/json"} | ({"origin": origin} if origin else {}),
        "requestContext": {"http": {"method": method, "path": path}, "requestId": "Abc123=", "stage": stage},
        "isBase64Encoded": b64,
    }
    if query is not None:
        built["queryStringParameters"] = query
    if body is not None:
        text = json.dumps(body) if isinstance(body, dict) else body
        built["body"] = base64.b64encode(text.encode()).decode() if b64 else text
    return built


LIVE_CONTEXT = event(query={"mode": "LIVE"})


def call(evt, **options):
    response = lambda_entry.respond(evt, None, now=FETCHED, **options)
    assert set(response) == {"statusCode", "headers", "body", "isBase64Encoded"}
    assert response["isBase64Encoded"] is False
    return response


def answer(response):
    return response["statusCode"], (json.loads(response["body"]) if response["body"] else None)


def assess_event(context_id, **changes):
    return event("POST", "/v1/assess", body=trip(context_id) | changes)


# --- Translation and the public path ----------------------------------------------------


def test_the_closed_gate_still_closes_the_lambda(store, tmp_path):
    publish(store, tmp_path)
    response = call(LIVE_CONTEXT)
    status, body = answer(response)
    assert (status, body["code"]) == (503, "RULES_NOT_PUBLISHABLE")
    validator("ErrorResponse").validate(body)
    assert response["headers"]["Cache-Control"] == "no-store"
    assert response["headers"]["Content-Type"] == "application/json"
    assert response["headers"]["X-Correlation-Id"] == body["correlation_id"]


def test_context_then_assess_through_the_lambda(store, tmp_path, open_gate):
    pointer = publish(store, tmp_path)
    status, context = answer(call(LIVE_CONTEXT))
    assert status == 200
    validator("ContextResponse").validate(context)
    assert context["snapshot_id"] == pointer.snapshot_id
    status, result = answer(call(assess_event(context["context_id"])))
    assert status == 200
    validator("AssessResponse").validate(result)
    assert {t["exposure_tier"] for t in result["outbound"]["traversals"]} == {"UNKNOWN"}  # D1 holds.


def test_the_lambda_answers_exactly_as_handle_on_the_same_data(store, tmp_path, open_gate):
    """No logic of its own: same bytes in, same answer out as the local handler."""
    publish(store, tmp_path)
    local = tmp_path / "local"
    import shutil

    for part in ("route", "terrain", "evidence", "replay"):
        shutil.copytree(ROOT / "data" / part, local / part)
    store_weather(local)
    for evt, args in (
        (LIVE_CONTEXT, ("GET", "/v1/context", {"mode": "LIVE"}, b"")),
        (event(query={"mode": "HISTORICAL_REPLAY"}), ("GET", "/v1/context", {"mode": "HISTORICAL_REPLAY"}, b"")),
        (event(query={"mode": "SIMULATED"}), ("GET", "/v1/context", {"mode": "SIMULATED"}, b"")),
    ):
        status, body = answer(call(evt))
        expected_status, expected = handle(*args, local, now=FETCHED)
        body.pop("correlation_id", None), expected.pop("correlation_id", None)
        assert (status, body) == (expected_status, expected)
    context_id = answer(call(LIVE_CONTEXT))[1]["context_id"]
    request = json.dumps(trip(context_id)).encode()
    assert answer(call(assess_event(context_id)))[1] == handle("POST", "/v1/assess", {}, request, local, now=FETCHED)[1]


@pytest.mark.parametrize("evt, status", [
    (event(path="/v1/health"), 404),
    (event(path="/"), 404),
    (event("POST", "/v1/context", body={}), 405),
    (event("GET", "/v1/assess"), 405),
])
def test_paths_and_methods_outside_the_contract(env, evt, status):
    code, body = answer(call(evt))
    assert code == status and set(body) == {"message", "correlation_id"}


def test_a_named_stage_prefix_is_removed(store, tmp_path, open_gate):
    publish(store, tmp_path)
    evt = event(path="/prod/v1/context", query={"mode": "LIVE"}, stage="prod")
    assert answer(call(evt))[0] == 200


def test_a_missing_query_is_treated_as_empty(env, open_gate):
    status, body = answer(call(event()))
    assert (status, body["code"]) == (400, "VALIDATION_ERROR") and body["field"] == "mode"


def test_a_base64_body_is_decoded(store, tmp_path, open_gate):
    publish(store, tmp_path)
    context_id = answer(call(LIVE_CONTEXT))[1]["context_id"]
    evt = event("POST", "/v1/assess", body=trip(context_id), b64=True)
    assert answer(call(evt))[0] == 200


@pytest.mark.parametrize("evt", [
    event("POST", "/v1/assess", body="%%%not base64%%%", b64=True),
    event("POST", "/v1/assess", body="{not json"),
    event("POST", "/v1/assess", body="x" * (MAX_BODY_BYTES + 1)),
    event("POST", "/v1/assess", body="x" * (MAX_BODY_BYTES * 3), b64=True),
])
def test_bad_bodies_are_validation_errors(env, open_gate, evt):
    status, body = answer(call(evt))
    assert (status, body["code"]) == (400, "VALIDATION_ERROR")
    validator("ErrorResponse").validate(body)


def test_an_unexpected_adapter_error_leaks_nothing(env, monkeypatch, caplog):
    def broken(*args, **kwargs):
        raise RuntimeError("AKIASECRET arn:aws:s3:::bucket RequestId=1")

    monkeypatch.setattr(lambda_entry, "prepare_data", broken)
    with caplog.at_level(logging.DEBUG):
        status, body = answer(call(LIVE_CONTEXT))
    assert status == 500 and set(body) == {"message", "correlation_id"}
    assert "AKIA" not in caplog.text and "arn:aws" not in caplog.text and "RuntimeError" in caplog.text


def test_request_logs_are_json_and_never_echo_unknown_paths(env, caplog):
    with caplog.at_level(logging.INFO, logger="winterway"):
        call(event(path="/v1/<script>secret"))
        call(LIVE_CONTEXT)
    lines = [json.loads(r.getMessage()) for r in caplog.records if r.name == "winterway.api"
             and r.getMessage().startswith("{")]
    requests = [line for line in lines if line["event"] == "request"]
    assert [line["path"] for line in requests] == ["other", "/v1/context"]
    assert "secret" not in caplog.text


def test_the_real_entry_point_uses_the_environment(store, tmp_path, open_gate):
    publish(store, tmp_path)
    response = lambda_entry.lambda_handler(LIVE_CONTEXT, type("Context", (), {"aws_request_id": "r-1"})())
    assert response["statusCode"] == 200


# --- CORS and caching ------------------------------------------------------------------------


def test_cors_allows_only_listed_origins(env, monkeypatch):
    monkeypatch.setenv("WW_ALLOWED_ORIGINS", f"{ORIGIN}, http://localhost:5173")
    allowed = call(event(origin=ORIGIN))["headers"]
    assert allowed["Access-Control-Allow-Origin"] == ORIGIN and allowed["Vary"] == "Origin"
    assert "X-Correlation-Id" in allowed["Access-Control-Expose-Headers"]
    other = call(event(origin="https://evil.example"))["headers"]
    assert "Access-Control-Allow-Origin" not in other and other["Cache-Control"] == "no-store"


def test_no_origins_configured_means_no_cors(env):
    assert "Access-Control-Allow-Origin" not in call(event(origin=ORIGIN))["headers"]


def test_a_preflight_is_answered_without_loading_data(env, monkeypatch):
    monkeypatch.setenv("WW_ALLOWED_ORIGINS", ORIGIN)
    monkeypatch.setattr(lambda_entry, "prepare_data", lambda *a: pytest.fail("data loaded for a preflight"))
    response = call(event("OPTIONS", "/v1/assess", origin=ORIGIN))
    assert response["statusCode"] == 204 and response["body"] == ""
    assert response["headers"]["Access-Control-Allow-Methods"] == "GET, POST, OPTIONS"


def test_every_answer_is_no_store(store, tmp_path, open_gate):
    publish(store, tmp_path)
    for evt in (LIVE_CONTEXT, event(path="/nope"), event("POST", "/v1/assess", body="{")):
        assert call(evt)["headers"]["Cache-Control"] == "no-store"


# --- The active snapshot ------------------------------------------------------------------


class Counting:
    """Wraps a store and counts its calls."""

    def __init__(self, inner):
        self.inner, self.calls = inner, []

    def __getattr__(self, name):
        method = getattr(self.inner, name)

        def counted(*args):
            self.calls.append(name)
            return method(*args)
        return counted


def test_no_pointer_means_live_is_unavailable(env, open_gate):
    status, body = answer(call(LIVE_CONTEXT))
    assert (status, body["code"]) == (503, "WEATHER_UNAVAILABLE")


def test_the_bundled_live_folder_is_never_used(env, open_gate, tmp_path):
    assert (ROOT / "data" / "live" / "current.json").is_file()  # A real snapshot is in the repository...
    call(LIVE_CONTEXT)
    assert list((tmp_path / "cache" / "data" / "live").iterdir()) == []  # ...but nothing of it is copied.


@pytest.mark.parametrize("damage", ["manifest", "payload", "missing"])
def test_a_missing_or_corrupt_snapshot_is_refused(store, tmp_path, open_gate, env, damage):
    pointer = publish(store, tmp_path)
    payload_key, manifest_key = object_keys(pointer.folder)
    s3 = env[0]
    if damage == "missing":
        s3.delete_object(Bucket=BUCKET, Key=payload_key)
    else:
        key = manifest_key if damage == "manifest" else payload_key
        original = s3.get_object(Bucket=BUCKET, Key=key)["Body"].read()
        s3.put_object(Bucket=BUCKET, Key=key, Body=original.replace(b"1", b"2", 1))
    status, body = answer(call(LIVE_CONTEXT))
    assert (status, body["code"]) == (503, "WEATHER_UNAVAILABLE")
    assert not (tmp_path / "cache" / "data" / "live" / "current.json").exists()


@pytest.mark.parametrize("change", [{"model_id": "era5"}, {"folder": "../../etc/passwd"}, {"folder": "a/b/c"}])
def test_a_pointer_that_is_not_a_live_snapshot_is_refused(store, tmp_path, open_gate, change):
    from dataclasses import replace

    pointer = publish(store, tmp_path)
    bad = Counting(store)
    bad.read_pointer = lambda: replace(pointer, **change)
    status, body = answer(call(LIVE_CONTEXT, store=bad))
    assert (status, body["code"]) == (503, "WEATHER_UNAVAILABLE") and "get_object" not in bad.calls


def test_a_store_failure_is_unavailable_and_says_nothing_of_aws(env, open_gate, caplog):
    class Down:
        def read_pointer(self):
            raise StoreError("DYNAMODB_ERROR")

    with caplog.at_level(logging.INFO):
        status, body = answer(call(LIVE_CONTEXT, store=Down()))
    assert (status, body["code"]) == (503, "WEATHER_UNAVAILABLE")
    assert '"code": "DYNAMODB_ERROR"' in caplog.text


def test_missing_configuration_is_unavailable(env, open_gate, monkeypatch):
    monkeypatch.delenv("WW_TABLE")
    assert answer(call(LIVE_CONTEXT))[1]["code"] == "WEATHER_UNAVAILABLE"


def test_the_warm_cache_reads_the_pointer_but_not_the_objects_again(store, tmp_path, open_gate):
    publish(store, tmp_path)
    counting = Counting(store)
    call(LIVE_CONTEXT, store=counting)
    assert counting.calls == ["read_pointer", "get_object", "get_object"]
    counting.calls.clear()
    for _ in range(3):
        assert answer(call(LIVE_CONTEXT, store=counting))[0] == 200
    assert counting.calls == ["read_pointer"] * 3  # Rechecked every request; downloaded once.


def test_the_newest_pointer_wins_on_a_warm_container(store, tmp_path, open_gate):
    first = publish(store, tmp_path)
    assert answer(call(LIVE_CONTEXT))[1]["snapshot_id"] == first.snapshot_id
    from datetime import timedelta

    second = publish(store, tmp_path, FETCHED + timedelta(hours=3), slot="2026-01-01T03:00:00Z", run_age_hours=5)
    assert second.snapshot_id != first.snapshot_id
    assert answer(call(LIVE_CONTEXT))[1]["snapshot_id"] == second.snapshot_id
    cached = tmp_path / "cache" / "data" / "live"
    folders = sorted(str(p.relative_to(cached)).replace("\\", "/") for p in cached.glob("*/*") if p.is_dir())
    assert folders == [second.folder]  # The old snapshot was removed from /tmp.
    assert json.loads((cached / "current.json").read_text()) == second.as_current_json()


def test_a_withdrawn_pointer_is_noticed_on_a_warm_container(store, tmp_path, open_gate, env):
    publish(store, tmp_path)
    assert answer(call(LIVE_CONTEXT))[0] == 200
    env[1].delete_item(TableName=TABLE, Key={"pk": {"S": "LIVE#POINTER"}})
    assert answer(call(LIVE_CONTEXT))[1]["code"] == "WEATHER_UNAVAILABLE"


def test_a_cold_start_rebuilds_from_the_pointer(store, tmp_path, open_gate):
    pointer = publish(store, tmp_path)
    call(LIVE_CONTEXT)
    lambda_entry.reset_container()
    assert answer(call(LIVE_CONTEXT))[1]["snapshot_id"] == pointer.snapshot_id


def test_the_cache_matches_the_local_snapshot_layout(store, tmp_path, open_gate):
    from backend.io.snapshot import current_snapshot

    pointer = publish(store, tmp_path)
    call(LIVE_CONTEXT)
    manifest, _ = current_snapshot(tmp_path / "cache" / "data" / "live")
    assert manifest["snapshot_id"] == pointer.snapshot_id


# --- Assessment never calls the weather provider -----------------------------------------


def test_assessment_makes_no_provider_or_network_call(store, tmp_path, open_gate, monkeypatch):
    publish(store, tmp_path)

    def refuse(*args, **kwargs):
        raise AssertionError("a network or provider call was made during assessment")

    monkeypatch.setattr(socket.socket, "connect", refuse)
    monkeypatch.setattr(urllib.request, "urlopen", refuse)
    monkeypatch.setattr(job, "http_fetch", refuse)
    status, context = answer(call(LIVE_CONTEXT))
    assert status == 200
    assert answer(call(assess_event(context["context_id"])))[0] == 200
