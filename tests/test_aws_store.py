"""S3DynamoStore against moto (local fakes of S3 and DynamoDB). No real AWS is used.

The same ingestion scenarios as tests/test_ingest.py run here against the AWS
store, so the business logic is proven unchanged on S3 and DynamoDB semantics.
"""

import json
import logging
import subprocess
import sys
from dataclasses import replace
from datetime import timedelta

import pytest

from tests.moto_aws import BUCKET, TABLE, aws, boto3

from botocore.exceptions import EndpointConnectionError, NoCredentialsError  # noqa: E402
from botocore.stub import Stubber  # noqa: E402

from backend.io import aws_store  # noqa: E402
from backend.io.aws_store import ATTEMPT_KEY, POINTER_KEY, S3DynamoStore  # noqa: E402
from backend.io.store import AttemptStatus, ObjectConflict, StoreError  # noqa: E402
from backend.jobs.ingest import DUPLICATE_SLOT, FAILED, PUBLISHED, SUPERSEDED, live_health, object_keys  # noqa: E402
from scripts.common import ROOT  # noqa: E402
from tests.test_ingest import LAG, SLOT_15, Provider, run  # noqa: E402


@pytest.fixture
def clients(monkeypatch):
    with aws(monkeypatch) as pair:
        yield pair


@pytest.fixture
def store(clients):
    s3, dynamodb = clients
    return S3DynamoStore(BUCKET, TABLE, s3=s3, dynamodb=dynamodb)


def item(dynamodb, key):
    return dynamodb.get_item(TableName=TABLE, Key={"pk": {"S": key}}, ConsistentRead=True).get("Item")


# --- The interface, method by method ----------------------------------------------


def test_immutable_writes_identical_duplicates_and_conflicts(store, clients):
    s3, _ = clients
    assert store.put_object_if_absent("live/a/payload.json", b"one") is True
    assert store.put_object_if_absent("live/a/payload.json", b"one") is False  # Same bytes: no-op.
    with pytest.raises(ObjectConflict):
        store.put_object_if_absent("live/a/payload.json", b"two")
    assert store.get_object("live/a/payload.json") == b"one"  # Never overwritten.
    head = s3.head_object(Bucket=BUCKET, Key="live/a/payload.json")
    assert head["ServerSideEncryption"] == "AES256" and head["ContentType"] == "application/json"


def test_a_missing_object_reads_as_none(store):
    assert store.get_object("live/nothing/manifest.json") is None


def test_an_oversized_object_is_refused(store, clients, monkeypatch):
    monkeypatch.setattr(aws_store, "MAX_OBJECT_BYTES", 10)
    clients[0].put_object(Bucket=BUCKET, Key="live/big", Body=b"x" * 11)
    with pytest.raises(StoreError) as refused:
        store.get_object("live/big")
    assert refused.value.code == "OBJECT_TOO_LARGE"


def test_the_pointer_item_matches_the_handoff_shape(store, clients):
    result = run(store)[0]
    stored = item(clients[1], POINTER_KEY)
    assert stored["pk"] == {"S": POINTER_KEY}
    assert {k: v["S"] for k, v in stored.items() if k != "pk"} == {
        k: v for k, v in result.pointer.as_item().items()
    }
    assert store.read_pointer() == result.pointer


def test_conditional_pointer_updates(store):
    base = run(store)[0].pointer
    later = replace(base, slot_id="2026-01-01T18:00:00Z")
    assert store.publish_pointer_if_newer(base) is False  # Same slot is not newer.
    assert store.publish_pointer_if_newer(replace(base, slot_id="2026-01-01T12:00:00Z")) is False  # Older.
    assert store.publish_pointer_if_newer(replace(later, model_run_started_utc="2026-01-01T00:00:00Z")) is False
    assert store.read_pointer() == base
    assert store.publish_pointer_if_newer(later) is True and store.read_pointer() == later
    unknown_run = replace(later, slot_id="2026-01-01T21:00:00Z", model_run_started_utc=None)
    assert store.publish_pointer_if_newer(unknown_run) is True  # Unknown run: the slot decides.
    assert store.read_pointer().model_run_started_utc is None
    known_again = replace(base, slot_id="2026-01-02T00:00:00Z")
    assert store.publish_pointer_if_newer(known_again) is True  # A stored null run never blocks.


def test_status_updates_same_slot_yes_older_slot_no(store, clients):
    first = AttemptStatus("2026-01-01T15:00:00Z", "IN_PROGRESS", "2026-01-01T16:41:09Z", "inv-1", "c-1")
    assert store.record_attempt(first) is True
    done = replace(first, status="FAILED", error_code="PROVIDER_HTTP_ERROR")
    assert store.record_attempt(done) is True and store.read_status() == done
    newer = replace(first, slot_id="2026-01-01T18:00:00Z", status="SUCCEEDED", snapshot_id="s")
    assert store.record_attempt(newer) is True
    assert store.record_attempt(done) is False and store.read_status() == newer
    stored = item(clients[1], ATTEMPT_KEY)
    assert stored["error_code"] == {"NULL": True} and stored["status"] == {"S": "SUCCEEDED"}


def test_nothing_read_before_any_write(store):
    assert store.read_pointer() is None and store.read_status() is None


def test_a_damaged_pointer_or_status_gives_a_safe_code(store, clients):
    clients[1].put_item(TableName=TABLE, Item={"pk": {"S": POINTER_KEY}, "slot_id": {"N": "5"}})
    clients[1].put_item(TableName=TABLE, Item={"pk": {"S": ATTEMPT_KEY}, "status": {"S": "FAILED"}})
    for read, code in ((store.read_pointer, "POINTER_CORRUPT"), (store.read_status, "STATUS_CORRUPT")):
        with pytest.raises(StoreError) as refused:
            read()
        assert refused.value.code == code


# --- The ingestion scenarios, on AWS semantics ------------------------------------


def test_ingestion_publishes_to_s3_and_dynamodb(store, clients):
    result = run(store)[0]
    assert result.outcome == PUBLISHED
    listed = clients[0].list_objects_v2(Bucket=BUCKET)["Contents"]
    assert sorted(o["Key"] for o in listed) == sorted(object_keys(result.pointer.folder))
    assert store.read_status().status == "SUCCEEDED"


def test_duplicate_slot_and_late_older_slot_on_aws(store):
    first = run(store)[0]
    again, provider, _ = run(store)
    assert again.outcome == DUPLICATE_SLOT and provider.calls == []
    newer = run(store, slot=SLOT_15 + timedelta(hours=3))[0]
    late, provider, _ = run(store, slot=SLOT_15)
    assert late.outcome == SUPERSEDED and provider.calls == []
    assert store.read_pointer() == newer.pointer != first.pointer


def test_a_failed_newer_slot_is_degraded_on_aws(store):
    good = run(store)[0]
    later = SLOT_15 + timedelta(hours=3)
    from backend.jobs.ingest import FetchError

    bad = run(store, slot=later, provider=Provider(later + LAG, forecast=[FetchError("PROVIDER_HTTP_ERROR", True, 503)]))[0]
    assert bad.outcome == FAILED and store.read_pointer() == good.pointer
    health = live_health(store, later + LAG)
    assert health["status"] == "DEGRADED" and health["snapshot_id"] == good.snapshot_id


def test_a_model_run_regression_is_refused_on_aws(store):
    from datetime import UTC, datetime

    first = run(store)[0]
    later = SLOT_15 + timedelta(hours=3)
    result = run(store, slot=later, provider=Provider(later + LAG, run_started=datetime(2026, 1, 1, tzinfo=UTC)))[0]
    assert result.error_code == "MODEL_RUN_REGRESSED" and store.read_pointer() == first.pointer


# --- AWS errors become safe codes ---------------------------------------------------


SECRET_TEXT = "AKIAEXAMPLESECRET arn:aws:iam::123456789012:role/x RequestId=abc"


def stubbed(store_clients, service):
    s3, dynamodb = store_clients
    client = s3 if service == "s3" else dynamodb
    return client, Stubber(client)


@pytest.mark.parametrize("method, args, service, operation, aws_code, expected", [
    ("put_object_if_absent", ("live/k", b"x"), "s3", "put_object", "AccessDenied", "S3_ERROR"),
    ("get_object", ("live/k",), "s3", "get_object", "InternalError", "S3_ERROR"),
    ("read_pointer", (), "dynamodb", "get_item", "ProvisionedThroughputExceededException", "DYNAMODB_ERROR"),
    ("read_status", (), "dynamodb", "get_item", "AccessDeniedException", "DYNAMODB_ERROR"),
    ("record_attempt", (AttemptStatus("s", "FAILED", "t", "i", "c"),), "dynamodb", "put_item",
     "ResourceNotFoundException", "DYNAMODB_ERROR"),
])
def test_aws_errors_become_safe_codes(clients, method, args, service, operation, aws_code, expected):
    client, stubber = stubbed(clients, service)
    stubber.add_client_error(operation, service_error_code=aws_code, service_message=SECRET_TEXT, http_status_code=403)
    store = S3DynamoStore(BUCKET, TABLE, s3=clients[0], dynamodb=clients[1])
    with stubber, pytest.raises(StoreError) as refused:
        getattr(store, method)(*args)
    assert refused.value.code == expected
    assert SECRET_TEXT.split()[0] not in str(refused.value) and refused.value.__cause__ is None
    assert refused.value.__suppress_context__ is True  # The AWS exception cannot reach a traceback.


class Unreachable:
    """A client whose every call fails before AWS answers (network or credentials)."""

    def __init__(self, error):
        self.error = error

    def __getattr__(self, name):
        def call(**kwargs):
            raise self.error
        return call


@pytest.mark.parametrize("error", [
    EndpointConnectionError(endpoint_url="https://s3.ap-southeast-2.amazonaws.com"),
    NoCredentialsError(),
])
def test_no_answer_from_aws_is_aws_unavailable(error):
    store = S3DynamoStore(BUCKET, TABLE, s3=Unreachable(error), dynamodb=Unreachable(error))
    attempt = AttemptStatus("s", "FAILED", "t", "i", "c")
    for call in (lambda: store.get_object("k"), lambda: store.put_object_if_absent("k", b"1"),
                 store.read_pointer, store.read_status, lambda: store.record_attempt(attempt)):
        with pytest.raises(StoreError) as refused:
            call()
        assert refused.value.code == "AWS_UNAVAILABLE"


def test_an_s3_failure_during_ingestion_fails_the_slot_without_aws_text_in_logs(clients, caplog):
    s3, dynamodb = clients
    stubber = Stubber(s3)
    stubber.add_client_error("put_object", service_error_code="AccessDenied", service_message=SECRET_TEXT,
                             http_status_code=403)
    store = S3DynamoStore(BUCKET, TABLE, s3=s3, dynamodb=dynamodb)
    with stubber, caplog.at_level(logging.DEBUG):
        result = run(store)[0]
    assert result.outcome == FAILED and result.error_code == "S3_ERROR"
    assert store.read_pointer() is None
    assert "AKIA" not in caplog.text and "RequestId" not in caplog.text and "arn:aws" not in caplog.text
    events = [json.loads(r.getMessage())["event"] for r in caplog.records if r.name == "winterway.ingest"]
    assert events[-1] == "finished"


# --- Configuration and imports ------------------------------------------------------


def test_the_store_is_configured_from_the_environment(monkeypatch):
    monkeypatch.setenv("WW_BUCKET", "b")
    monkeypatch.setenv("WW_TABLE", "t")
    store = S3DynamoStore.from_environment()
    assert (store.bucket, store.table) == ("b", "t")
    with pytest.raises(ValueError, match="WW_TABLE"):
        S3DynamoStore.from_environment({"WW_BUCKET": "b"})


def test_importing_the_store_does_not_import_boto3():
    code = "import sys, backend.io.aws_store, backend.jobs.ingest; print('boto3' in sys.modules)"
    done = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True, check=True)
    assert done.stdout.strip() == "False"


def test_clients_are_created_lazily_in_the_configured_region(monkeypatch, clients):
    store = S3DynamoStore(BUCKET, TABLE, region="ap-southeast-2")
    assert store._s3 is None and store._dynamodb is None
    store.put_object_if_absent("live/lazy", b"1")  # Builds a moto-intercepted client.
    assert store.s3.meta.region_name == "ap-southeast-2"
    assert store.s3.meta.config.retries == {"total_max_attempts": 3, "mode": "standard"}  # Bounded SDK retries.
    assert store.s3.meta.config.read_timeout == 10 and store.dynamodb.meta.config.connect_timeout == 5
    assert boto3 is not None


def test_an_area_forecast_uses_its_own_items_and_never_moves_the_five_point_pointer(clients, monkeypatch):
    """E6 (AP-14): the area job, run against moto, writes AREA#tiny#... and objects under areas/tiny/ only."""
    from backend.io.area_asset import current_area, load_settings
    from tests.make_tiny_area import FIXTURE
    from tests.test_area_ingest import FETCHED as AREA_FETCHED
    from tests.test_area_ingest import SLOT as AREA_SLOT
    from tests.test_area_ingest import Provider as AreaProvider
    from backend.jobs.area_ingest import area_ingest

    s3, dynamodb = clients
    settings = load_settings()
    area = current_area(FIXTURE, tuple(settings["road"]["classes"]))
    environ = {"WW_BUCKET": BUCKET, "WW_TABLE": TABLE}
    store = S3DynamoStore.for_area(area.area_id, environ)
    store._s3, store._dynamodb = s3, dynamodb
    result = area_ingest(store, area, settings, scheduled=AREA_SLOT, now=lambda: AREA_FETCHED, fetch=AreaProvider(),
                         sleep=lambda s: None, attempts=1)
    assert result.outcome == PUBLISHED
    assert item(dynamodb, "AREA#tiny#POINTER")["folder"]["S"].startswith(f"{area.version}/")
    assert item(dynamodb, "AREA#tiny#ATTEMPT")["status"]["S"] == "SUCCEEDED"
    assert item(dynamodb, POINTER_KEY) is None and item(dynamodb, ATTEMPT_KEY) is None
    keys = [o["Key"] for o in s3.list_objects_v2(Bucket=BUCKET).get("Contents", [])]
    assert keys and all(k.startswith("areas/tiny/") for k in keys)
    with pytest.raises(ValueError):
        S3DynamoStore.for_area("../live", environ)
