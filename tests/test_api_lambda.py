"""The CoreApiFn Lambda adapter: HTTP API v2 events through the existing handler, against moto.

Road, terrain and notices are the real pinned assets; the weather is the made-up
snapshot of tests/test_context_build.py, uploaded to a moto bucket with a pointer.
No real AWS, no network, no provider call.
"""

import base64
import gzip
import json
import logging
import socket
import urllib.request
import uuid
from dataclasses import replace
from datetime import timedelta
from types import SimpleNamespace

import pytest

from tests.moto_aws import BUCKET, TABLE, aws

from backend.api import gates, lambda_entry  # noqa: E402
from backend.api.contract import validator  # noqa: E402
from backend.api.handler import MAX_BODY_BYTES, handle  # noqa: E402
from backend.io.aws_store import S3DynamoStore  # noqa: E402
from backend.io.store import AttemptStatus, Pointer, StoreError  # noqa: E402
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


def test_the_closed_gate_still_closes_the_lambda(store, tmp_path, closed_gate, not_assessed_release):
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
    assert {t["exposure_tier"] for t in result["outbound"]["traversals"]} == {"LOW"}  # The snowfall rule; the made-up weather is dry.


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
        if evt is LIVE_CONTEXT:  # The one thing the Lambda adds (T5a).
            assert body.pop("live_pipeline_health")["status"] == "OK"
            assert expected.pop("live_pipeline_health")["status"] == "UNAVAILABLE"
        assert (status, body) == (expected_status, expected)
    context_id = answer(call(LIVE_CONTEXT))[1]["context_id"]
    request = json.dumps(trip(context_id)).encode()
    assert answer(call(assess_event(context_id)))[1] == handle("POST", "/v1/assess", {}, request, local, now=FETCHED)[1]


@pytest.mark.parametrize("evt, status", [
    (event(path="/v1/health"), 404),
    (event(path="/"), 404),
    (event("PUT", "/v1/context", body={}), 405),
    (event("GET", "/v1/assess"), 405),
    (event("GET", "/v1/routes"), 405),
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


# --- Compression (PRD 10.3) -----------------------------------------------------------------


def accepting(evt, value):
    return evt | {"headers": evt["headers"] | {"accept-encoding": value}}


def respond(evt):
    return lambda_entry.respond(evt, None, now=FETCHED)


def unzipped(response) -> bytes:
    assert response["isBase64Encoded"] is True and response["headers"]["Content-Encoding"] == "gzip"
    return gzip.decompress(base64.b64decode(response["body"], validate=True))


def test_context_and_assessment_survive_a_gzip_round_trip(store, tmp_path, open_gate):
    publish(store, tmp_path)
    context_id = answer(call(LIVE_CONTEXT))[1]["context_id"]
    for evt in (LIVE_CONTEXT, assess_event(context_id)):
        plain, packed = call(evt), respond(accepting(evt, "gzip, deflate, br"))
        assert unzipped(packed) == plain["body"].encode()  # The very same JSON.
        sent = base64.b64decode(packed["body"])  # What goes on the wire.
        assert packed["statusCode"] == 200 and len(sent) < len(plain["body"].encode()) / 3
        added = {"Content-Encoding": "gzip", "Vary": "Accept-Encoding"}
        assert packed["headers"] == plain["headers"] | added
        assert respond(accepting(evt, "gzip"))["body"] == packed["body"]  # Deterministic.
        assert base64.b64decode(packed["body"])[4:8] == bytes(4)  # No time stamp in the gzip header.


def test_compression_keeps_the_cors_headers(store, tmp_path, open_gate, monkeypatch):
    monkeypatch.setenv("WW_ALLOWED_ORIGINS", ORIGIN)
    publish(store, tmp_path)
    headers = respond(accepting(event(query={"mode": "LIVE"}, origin=ORIGIN), "gzip"))["headers"]
    assert headers["Access-Control-Allow-Origin"] == ORIGIN and headers["Vary"] == "Origin, Accept-Encoding"
    assert headers["Content-Type"] == "application/json" and headers["Cache-Control"] == "no-store"


@pytest.mark.parametrize("value", ["gzip", "GZIP", "br, gzip;q=0.5", "*", "deflate, *;q=0.1"])
def test_gzip_is_used_when_the_request_allows_it(store, tmp_path, open_gate, value):
    publish(store, tmp_path)
    assert json.loads(unzipped(respond(accepting(LIVE_CONTEXT, value))))["mode"] == "LIVE"


@pytest.mark.parametrize("value", [
    None, "", "identity", "br", "gzip;q=0", "gzip; q=0.000", "*;q=0", "gzip;q=0, *", "gzip;q=high", "x-gzip-not",
])
def test_no_compression_when_gzip_is_absent_or_refused(store, tmp_path, open_gate, value):
    publish(store, tmp_path)
    response = call(LIVE_CONTEXT if value is None else accepting(LIVE_CONTEXT, value))  # call() wants plain text.
    assert response["statusCode"] == 200
    assert "Content-Encoding" not in response["headers"] and "Vary" not in response["headers"]


def test_errors_preflight_and_small_replies_are_never_compressed(store, tmp_path, monkeypatch, closed_gate, not_assessed_release):
    publish(store, tmp_path)
    for evt in (LIVE_CONTEXT, event(path="/nope"), event("POST", "/v1/assess", body="{"),
                event("OPTIONS", "/v1/assess")):  # 503 while the gate is closed, 404, 400, 204.
        response = call(accepting(evt, "gzip"))
        assert response["statusCode"] != 200 or evt["requestContext"]["http"]["method"] == "OPTIONS"
        assert "Content-Encoding" not in response["headers"]
    monkeypatch.setattr(lambda_entry, "handle", lambda *a, **k: (200, {"small": True}))
    assert answer(call(accepting(LIVE_CONTEXT, "gzip"))) == (200, {"small": True})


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


@pytest.mark.parametrize("folder", [None, {"NULL": True}, {"N": "7"}, {"S": ""}])
def test_a_stored_pointer_with_no_usable_folder_withdraws_live(store, tmp_path, open_gate, env, folder):
    publish(store, tmp_path)
    assert answer(call(LIVE_CONTEXT))[0] == 200  # Warm, with a snapshot cached.
    item = env[1].get_item(TableName=TABLE, Key={"pk": {"S": "LIVE#POINTER"}})["Item"]
    if folder is None:
        del item["folder"]
    else:
        item["folder"] = folder
    env[1].put_item(TableName=TABLE, Item=item)
    status, body = answer(call(LIVE_CONTEXT))
    assert (status, body["code"]) == (503, "WEATHER_UNAVAILABLE")
    assert not (tmp_path / "cache" / "data" / "live" / "current.json").exists()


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
    status_reads = ["read_pointer", "read_status"]  # The live update status (T5a).
    assert counting.calls == ["read_pointer", "get_object", "get_object", *status_reads]
    counting.calls.clear()
    for _ in range(3):
        assert answer(call(LIVE_CONTEXT, store=counting))[0] == 200
    assert counting.calls == ["read_pointer", *status_reads] * 3  # Rechecked every request; downloaded once.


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


# --- Live update status (T5a) -------------------------------------------------------------


UNAVAILABLE = {
    "status": "UNAVAILABLE", "last_attempt_utc": None, "last_attempt_status": None,
    "last_successful_ingestion_utc": None, "source_issue_utc": None, "model_id": None, "coverage_start_utc": None,
    "coverage_end_utc": None, "snapshot_id": None, "updated_at": None, "correlation_id": None,
}


def attempt(store, status="SUCCEEDED", slot="2026-01-01T00:00:00Z", utc="2026-01-01T02:00:00Z"):
    assert store.record_attempt(AttemptStatus(slot, status, utc, "inv-2", "corr-2"))


def live_context(tmp_path, now=FETCHED, **options):
    """The LIVE context through the entry point, checked to differ from handle()'s in the status block only."""
    response = lambda_entry.respond(LIVE_CONTEXT, None, now=now, **options)
    status, body = answer(response)
    assert status == 200
    validator("ContextResponse").validate(body)
    _, plain = handle("GET", "/v1/context", {"mode": "LIVE"}, b"", tmp_path / "cache" / "data", now=now)
    assert plain["live_pipeline_health"] == UNAVAILABLE
    assert body | {"live_pipeline_health": UNAVAILABLE} == plain  # context_id included.
    return body


def test_a_successful_update_is_reported_ok(store, tmp_path, open_gate):
    pointer = publish(store, tmp_path)
    attempt(store)
    health = live_context(tmp_path)["live_pipeline_health"]
    assert health == {
        "status": "OK", "last_attempt_utc": "2026-01-01T02:00:00Z", "last_attempt_status": "SUCCEEDED",
        "last_successful_ingestion_utc": pointer.fetched_utc, "source_issue_utc": pointer.model_run_started_utc,
        "model_id": "gfs_global", "coverage_start_utc": pointer.coverage_start_utc,
        "coverage_end_utc": pointer.coverage_end_utc, "snapshot_id": pointer.snapshot_id,
        "updated_at": "2026-01-01T02:00:00Z", "correlation_id": "corr-2",
    }


def test_a_failed_later_update_is_reported_degraded(store, tmp_path, open_gate):
    pointer = publish(store, tmp_path)
    attempt(store)
    before = live_context(tmp_path)
    attempt(store, "FAILED", slot="2026-01-01T03:00:00Z", utc="2026-01-01T03:00:05Z")
    after = live_context(tmp_path)  # The same warm container: the status is read on every request.
    assert after["live_pipeline_health"]["status"] == "DEGRADED"
    assert after["live_pipeline_health"]["last_attempt_status"] == "FAILED"
    assert after["live_pipeline_health"]["snapshot_id"] == pointer.snapshot_id
    assert (after["context_id"], after["snapshot_id"]) == (before["context_id"], before["snapshot_id"])


def test_an_abandoned_later_update_is_reported_degraded(store, tmp_path, open_gate):
    publish(store, tmp_path)
    attempt(store, "IN_PROGRESS", slot="2026-01-01T03:00:00Z", utc="2026-01-01T03:00:05Z")
    health = live_context(tmp_path, now=FETCHED + timedelta(hours=2))["live_pipeline_health"]
    assert (health["status"], health["last_attempt_status"]) == ("DEGRADED", "IN_PROGRESS")


def test_a_status_naming_another_snapshot_stays_unavailable(store, tmp_path, open_gate, caplog):
    """A publish landing between the snapshot read and the status read."""
    pointer = publish(store, tmp_path)
    raced, reads = Counting(store), iter([pointer, replace(pointer, snapshot_id="gfs_global-newer")])
    raced.read_pointer = lambda: next(reads)
    with caplog.at_level(logging.WARNING, logger="winterway"):
        body = live_context(tmp_path, store=raced)
    assert body["live_pipeline_health"] == UNAVAILABLE and body["snapshot_id"] == pointer.snapshot_id
    assert '"code": "SNAPSHOT_MISMATCH"' in caplog.text


def test_a_forecast_not_updated_in_time_is_reported_stale(store, tmp_path, open_gate):
    publish(store, tmp_path)
    health = live_context(tmp_path, now=FETCHED + timedelta(hours=8))["live_pipeline_health"]
    assert health["status"] == "STALE" and health["last_successful_ingestion_utc"] == "2026-01-01T02:00:00Z"


@pytest.mark.parametrize("failing, after, code", [
    ("read_status", 0, "STATUS_CORRUPT"),
    ("read_status", 0, "DYNAMODB_ERROR"),
    ("read_pointer", 1, "AWS_UNAVAILABLE"),  # The snapshot loads; the second read, for the status, fails.
])
def test_a_status_that_cannot_be_read_stays_unavailable(store, tmp_path, open_gate, caplog, failing, after, code):
    publish(store, tmp_path)
    broken, real, seen = Counting(store), getattr(store, failing), []

    def fail(*args):
        seen.append(None)
        if len(seen) > after:
            raise StoreError(code)
        return real(*args)

    setattr(broken, failing, fail)
    with caplog.at_level(logging.WARNING, logger="winterway"):
        body = live_context(tmp_path, store=broken)
    assert body["live_pipeline_health"] == UNAVAILABLE
    assert f'{{"event": "live_health_unavailable", "code": "{code}"}}' in caplog.text


def test_a_damaged_status_item_in_the_table_stays_unavailable(store, tmp_path, open_gate, env):
    publish(store, tmp_path)
    env[1].put_item(TableName=TABLE, Item={"pk": {"S": "LIVE#ATTEMPT"}, "slot_id": {"N": "1"}})
    assert live_context(tmp_path)["live_pipeline_health"] == UNAVAILABLE


@pytest.mark.parametrize("attempted, pointed", [
    ({"status": "SECRET-VALUE"}, {}),  # Readable, but not a status the contract allows.
    ({"utc": "SECRET-VALUE"}, {}),
    (None, {"fetched_utc": "SECRET-VALUE"}),  # Not a time: live_health itself raises.
    (None, {"fetched_utc": "2026-01-01T02:00:00"}),  # No time zone.
    (None, {"fetched_utc": None}),
    (None, {"published_utc": "SECRET-VALUE"}),
])
def test_an_unexpected_stored_value_never_fails_the_request(
    store, tmp_path, open_gate, caplog, attempted, pointed
):
    pointer = publish(store, tmp_path)
    if pointed:
        assert store.publish_pointer_if_newer(replace(pointer, slot_id="2026-01-01T03:00:00Z", **pointed))
    if attempted:
        attempt(store, **attempted)
    with caplog.at_level(logging.DEBUG, logger="winterway"):
        body = live_context(tmp_path)
    assert body["live_pipeline_health"] == UNAVAILABLE
    assert "live_health_unavailable" in caplog.text and "SECRET-VALUE" not in caplog.text


def test_only_a_successful_live_context_is_given_a_status(store, tmp_path, open_gate, monkeypatch, not_assessed_release):
    publish(store, tmp_path)
    context_id = answer(call(LIVE_CONTEXT))[1]["context_id"]
    asked = []
    monkeypatch.setattr(lambda_entry, "live_health", lambda *args: asked.append(args))
    assert answer(call(assess_event(context_id)))[0] == 200
    assert answer(call(assess_event("not-the-context")))[0] == 409
    assert answer(call(event(query={"mode": "HISTORICAL_REPLAY"})))[1]["code"] == "REPLAY_UNAVAILABLE"
    assert answer(call(event(query={"mode": "SIMULATED"})))[0] == 400
    assert answer(call(event("POST", "/v1/context", body={})))[0] == 400  # E6: a route key is required
    assert answer(call(event("PUT", "/v1/context", body={})))[0] == 405
    closed = {"exposure_not_assessed_public": {"open": False, "frontend_disclosure_verified": False}}
    monkeypatch.setattr(gates, "load_json", lambda *a: closed)  # The release gate closed again.
    assert answer(call(LIVE_CONTEXT))[1]["code"] == "RULES_NOT_PUBLISHABLE"
    assert asked == []


def test_a_replay_context_is_passed_through_as_it_is(store, tmp_path, open_gate, monkeypatch):
    """No replay is accepted yet, so handle() is stood in for to give a successful one."""
    publish(store, tmp_path)
    replay = {"mode": "HISTORICAL_REPLAY", "live_pipeline_health": UNAVAILABLE}
    monkeypatch.setattr(lambda_entry, "handle", lambda *a, **k: (200, dict(replay)))
    assert answer(call(event(query={"mode": "HISTORICAL_REPLAY"}))) == (200, replay)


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


# --- Trips on other roads (E6, AP-15) ------------------------------------------------------------------


class PointerReads:
    """Wraps a store and counts pointer reads, to show which requests touch the area forecast."""

    def __init__(self, inner):
        self.inner, self.reads = inner, 0

    def __getattr__(self, name):
        return getattr(self.inner, name)

    def read_pointer(self):
        self.reads += 1
        return self.inner.read_pointer()


@pytest.fixture
def area_env(env, tmp_path, monkeypatch):
    """The tiny MADE-UP area bundled as data/areas, both gates open for this test only, and the area's
    store in moto with a forecast from the STAND-IN provider of tests/test_area_ingest.py."""
    from backend.io.area_asset import current_area, load_settings
    from backend.jobs.area_ingest import area_ingest
    from tests.area_testing import area_data
    from tests.test_area_ingest import FETCHED as AREA_FETCHED
    from tests.test_area_ingest import SLOT as AREA_SLOT
    from tests.test_area_ingest import Provider as AreaProvider

    static = area_data(tmp_path / "static", forecast=False)
    monkeypatch.setenv("WW_STATIC_DATA", str(static))
    opened = OPEN_GATE | {"any_route_public": {"open": True}}
    monkeypatch.setattr(gates, "load_json", lambda *a: opened)
    from backend.api import area_context
    area_context._contexts.clear()
    area_context._index.cache_clear()
    settings = load_settings()
    area = current_area(static / "areas", tuple(settings["road"]["classes"]))
    area_store = S3DynamoStore.for_area(area.area_id, {"WW_BUCKET": BUCKET, "WW_TABLE": TABLE})

    def publish_area():
        result = area_ingest(area_store, area, settings, scheduled=AREA_SLOT, now=lambda: AREA_FETCHED,
                             fetch=AreaProvider(), sleep=lambda s: None, attempts=1)
        assert result.outcome == job.PUBLISHED

    yield SimpleNamespace(area_store=PointerReads(area_store), now=AREA_FETCHED + timedelta(minutes=10), publish_area=publish_area)
    area_context._contexts.clear()
    area_context._index.cache_clear()


def area_call(evt, area_env, store):
    response = lambda_entry.respond(evt, None, now=area_env.now, store=store, area_store=area_env.area_store)
    return answer(response if not response["isBase64Encoded"] else response | {"body": gzip.decompress(base64.b64decode(response["body"])).decode()})


ROUTES_BODY = {"schema_version": "ww.v1", "mode": "LIVE", "origin": {"lon": 76.5005, "lat": 32.0008},
               "destination": {"lon": 76.7004, "lat": 31.9995}}


def test_an_area_trip_through_the_lambda_reports_the_area_s_own_status(area_env, store, tmp_path):
    publish(store, tmp_path)
    area_env.publish_area()
    status, found = area_call(event("POST", "/v1/routes", body=ROUTES_BODY), area_env, store)
    assert status == 200 and area_env.area_store.reads == 0  # finding a road needs no weather
    key = found["options"][0]["route_key"]
    status, ctx = area_call(event("POST", "/v1/context", body={"schema_version": "ww.v1", "mode": "LIVE", "route_key": key}), area_env, store)
    assert status == 200, ctx
    validator("ContextResponse").validate(ctx)
    health = ctx["live_pipeline_health"]
    assert health["status"] == "OK" and health["snapshot_id"] == ctx["snapshot_id"]
    assert health["snapshot_id"] != store.read_pointer().snapshot_id  # not the five-point forecast's
    ends = sorted(ctx["waypoints"], key=lambda w: w["chainage_m"])
    request = trip(ctx["context_id"]) | {"route_key": key, "origin_waypoint_id": ends[0]["waypoint_id"],
                                         "destination_waypoint_id": ends[-1]["waypoint_id"], "travel_date_local": "2026-12-19"}
    status, reply = area_call(event("POST", "/v1/assess", body=request), area_env, store)
    assert status == 200, reply
    assert area_env.area_store.reads >= 2  # the context and the assessment each check the area's pointer


def test_the_stored_road_never_touches_the_area_forecast(area_env, store, tmp_path):
    publish(store, tmp_path)
    area_env.publish_area()
    def stored(evt):  # at the stored forecast's own time
        return answer(lambda_entry.respond(evt, None, now=FETCHED, store=store, area_store=area_env.area_store))

    status, ctx = stored(LIVE_CONTEXT)
    assert status == 200 and ctx["capabilities"]["any_route"]["area_id"] == "tiny"
    status, _ = stored(assess_event(ctx["context_id"]))
    assert status == 200 and area_env.area_store.reads == 0


def test_without_an_area_forecast_an_area_context_is_weather_unavailable(area_env, store, tmp_path):
    publish(store, tmp_path)
    status, found = area_call(event("POST", "/v1/routes", body=ROUTES_BODY), area_env, store)
    assert status == 200
    key = found["options"][0]["route_key"]
    status, reply = area_call(event("POST", "/v1/context", body={"schema_version": "ww.v1", "mode": "LIVE", "route_key": key}), area_env, store)
    assert (status, reply["code"]) == (503, "WEATHER_UNAVAILABLE")


def test_the_new_routes_have_their_preflight_and_are_logged_by_name(area_env, store, tmp_path, caplog):
    caplog.set_level(logging.INFO, logger="winterway.api")
    for path in ("/v1/routes", "/v1/context"):
        response = lambda_entry.respond(event("OPTIONS", path, origin=ORIGIN), None, now=area_env.now)
        assert response["statusCode"] == 204
    publish(store, tmp_path)
    area_call(event("POST", "/v1/routes", body=ROUTES_BODY), area_env, store)
    lines = [json.loads(r.getMessage()) for r in caplog.records if r.getMessage().startswith("{")]
    assert any(line.get("path") == "/v1/routes" for line in lines)
    assert "76.5005" not in caplog.text and "32.0008" not in caplog.text


def test_with_the_any_route_gate_closed_the_area_forecast_is_never_read(area_env, store, tmp_path, monkeypatch):
    """Review AP-21: a closed gate refuses area requests before any S3 or DynamoDB read of the area."""
    publish(store, tmp_path)
    area_env.publish_area()
    monkeypatch.setattr(gates, "load_json", lambda *a: OPEN_GATE)  # the any-route gate missing, so closed
    for body in ({"schema_version": "ww.v1", "mode": "LIVE", "route_key": "x"}, b"not json"):
        status, reply = area_call(event("POST", "/v1/context", body=body), area_env, store)
        assert status in (400, 503) and area_env.area_store.reads == 0
    status, reply = area_call(event("POST", "/v1/context", body={"schema_version": "ww.v1", "mode": "LIVE", "route_key": "x"}), area_env, store)
    assert (status, reply["code"]) == (503, "AREA_UNAVAILABLE")
