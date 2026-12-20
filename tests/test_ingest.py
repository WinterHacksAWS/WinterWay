"""Forecast ingestion (PRD 6.1, 10.1, 10.2; acceptance T18), against the in-memory store.

The provider is faked. Its forecasts are the stored January reanalysis values with
their hours moved into the live request's shape (tests/test_forecast_freshness.py):
synthetic test data, never live observations. No test needs the network or AWS.
"""

import hashlib
import json
import logging
import socket
import threading
import urllib.request
from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest

from backend.api.boundary import parse_request
from backend.api.context import load_context, packaged_rules
from backend.api.contract import validator
from backend.domain.assess import assess
from backend.domain.timing import IST, iso_utc
from backend.io.open_meteo import CONFIG
from backend.io.snapshot import current_snapshot, write_snapshot
from backend.io.store import AttemptStatus, MemoryStore, ObjectConflict, Pointer, StoreError, is_newer
from backend.jobs import ingest as job
from backend.jobs.ingest import (
    DUPLICATE_SLOT,
    FAILED,
    PUBLISHED,
    SUPERSEDED,
    FetchError,
    encode_manifest,
    ingest,
    live_health,
    object_keys,
    points_from_route,
    slot_id,
)
from scripts.common import ROOT
from tests.test_forecast_freshness import POINTS, payload

LIVE = CONFIG["live"]
HEALTH = validator("LivePipelineHealth")
SLOT_15 = datetime(2026, 1, 1, 15, 0, tzinfo=UTC)  # A scheduled slot.
LAG = timedelta(hours=1, minutes=41, seconds=9)  # How long after its slot each fake run fetches.


def meta(started: datetime, available: datetime) -> bytes:
    return json.dumps({
        "last_run_initialisation_time": int(started.timestamp()),
        "last_run_availability_time": int(available.timestamp()),
        "update_interval_seconds": 21600,
    }).encode()


class Provider:
    """A fake Open-Meteo. `script` maps a URL kind to a list of answers, used in order.

    An answer is bytes, or an exception to raise. The last answer repeats.
    """

    def __init__(self, fetched: datetime, run_started: datetime | None = None, **script):
        run_started = run_started or fetched.replace(hour=6, minute=0, second=0, microsecond=0)
        default_meta = meta(run_started, run_started + timedelta(hours=5, minutes=30))
        self.script = {"forecast": [payload(fetched)], "meta": [default_meta], **script}
        self.calls: list[str] = []
        self._lock = threading.Lock()

    def __call__(self, url: str) -> bytes:
        kind = "meta" if url in LIVE["run_metadata"] else "forecast"
        with self._lock:
            self.calls.append(kind)
            answers = self.script[kind]
            answer = answers.pop(0) if len(answers) > 1 else answers[0]
        if isinstance(answer, BaseException):
            raise answer
        return answer


def run(store, slot=SLOT_15, provider=None, **options):
    fetched = slot + LAG
    provider = provider or Provider(fetched)
    sleeps: list[float] = []
    result = ingest(
        store, POINTS, scheduled=slot, now=lambda: fetched, fetch=provider,
        sleep=sleeps.append, **options,
    )
    return result, provider, sleeps


# --- Identity and the happy path -------------------------------------------------


def test_the_slot_id_is_deterministic_and_floored_to_the_cadence():
    assert slot_id(datetime(2026, 12, 19, 3, 0, tzinfo=UTC)) == "2026-12-19T03:00:00Z"
    assert slot_id(datetime(2026, 12, 19, 5, 59, 59, tzinfo=UTC)) == "2026-12-19T03:00:00Z"
    assert slot_id(datetime(2026, 12, 19, 6, 0, tzinfo=UTC)) == "2026-12-19T06:00:00Z"
    with pytest.raises(ValueError):
        slot_id(datetime(2026, 12, 19, 8, 30, tzinfo=IST))  # Not UTC, even though it is 03:00 UTC.


def test_a_run_publishes_one_snapshot_and_reports_its_ids():
    store = MemoryStore()
    result, provider, _ = run(store, invocation_id="a" * 32)
    assert result.outcome == PUBLISHED and result.error_code is None
    assert result.slot_id == "2026-01-01T15:00:00Z"
    assert result.invocation_id == "a" * 32
    assert result.correlation_id == "ingest-20260101T150000Z-aaaaaaaaaaaa"
    assert provider.calls == ["forecast", "meta", "meta"] and result.provider_calls == 3
    pointer = store.read_pointer()
    assert pointer == result.pointer and pointer.slot_id == result.slot_id
    assert store.keys() == list(sorted(object_keys(pointer.folder)))
    assert store.read_status().status == "SUCCEEDED"


def test_the_published_snapshot_loads_through_the_existing_context_code(tmp_path):
    """The object layout and pointer are exactly data/live's, so Task 3 can sync and reuse it."""
    store = MemoryStore()
    pointer = run(store)[0].pointer
    for key in store.keys():
        target = tmp_path / key
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(store.get_object(key))
    (tmp_path / "live" / "current.json").write_text(json.dumps(pointer.as_current_json()))
    manifest, snapshot = current_snapshot(tmp_path / "live")
    assert manifest["snapshot_id"] == pointer.snapshot_id
    assert manifest["fetched_utc"] == pointer.fetched_utc
    assert snapshot["model_id"] == LIVE["model"] == pointer.model_id


def test_the_manifest_bytes_match_what_the_local_writer_stores(tmp_path):
    store = MemoryStore()
    pointer = run(store)[0].pointer
    payload_key, manifest_key = object_keys(pointer.folder)
    manifest = json.loads(store.get_object(manifest_key))
    folder = write_snapshot(tmp_path, store.get_object(payload_key), manifest)
    assert (folder / "manifest.json").read_bytes() == store.get_object(manifest_key)
    assert folder.relative_to(tmp_path).as_posix() == pointer.folder


def test_the_points_come_from_the_pinned_route_in_order():
    points = points_from_route(ROOT / "data")
    assert [p["weather_point_id"] for p in points] == ["SHIMLA", "KUFRI", "THEOG", "MATIANA", "NARKANDA"]
    assert points == POINTS  # The same coordinates the stored snapshots were requested for.


# --- T18: duplicate slots, late older runs, races ---------------------------------


def test_a_duplicate_slot_is_a_no_op_and_calls_no_provider():
    store = MemoryStore()
    first = run(store)[0]
    again, provider, _ = run(store, slot=SLOT_15 + timedelta(minutes=20))  # Same slot, started later.
    assert again.outcome == DUPLICATE_SLOT and again.slot_id == first.slot_id
    assert provider.calls == [] and again.provider_calls == 0
    assert store.pointer_writes == 1 and store.read_pointer() == first.pointer
    assert store.read_status().invocation_id == first.invocation_id  # Status untouched.


def test_an_older_late_run_cannot_replace_a_newer_pointer():
    store = MemoryStore()
    newer = run(store, slot=SLOT_15 + timedelta(hours=3))[0]
    late, provider, _ = run(store, slot=SLOT_15)
    assert late.outcome == SUPERSEDED and provider.calls == []
    assert store.read_pointer() == newer.pointer
    assert store.read_status().slot_id == newer.slot_id  # The older slot left no status behind.


def test_an_older_run_that_loses_the_race_mid_flight_changes_nothing():
    """The early check passed, then a newer slot published while this run was fetching."""
    store = MemoryStore()
    newer_slot = SLOT_15 + timedelta(hours=3)
    fetched = SLOT_15 + LAG
    provider = Provider(fetched)
    real_call = provider.__call__

    def racing_fetch(url):
        if not provider.calls:
            run(store, slot=newer_slot)  # The newer slot completes first.
        return real_call(url)

    result = ingest(store, POINTS, scheduled=SLOT_15, now=lambda: fetched, fetch=racing_fetch, sleep=lambda s: None)
    assert result.outcome == SUPERSEDED
    assert store.read_pointer().slot_id == slot_id(newer_slot) and store.pointer_writes == 1


def test_a_model_run_going_backwards_is_refused_and_the_pointer_kept():
    store = MemoryStore()
    first = run(store)[0]
    later = SLOT_15 + timedelta(hours=3)
    older_run = Provider(later + LAG, run_started=datetime(2026, 1, 1, 0, 0, tzinfo=UTC))
    result = run(store, slot=later, provider=older_run)[0]
    assert result.outcome == FAILED and result.error_code == "MODEL_RUN_REGRESSED"
    assert store.read_pointer() == first.pointer


def test_refetching_identical_content_keeps_its_name_but_records_the_new_fetch():
    store = MemoryStore()
    first = run(store, slot=datetime(2026, 1, 1, 15, 0, tzinfo=UTC))[0]
    fetched = first.pointer.fetched_utc
    # A later slot whose fetch falls in the same hour returns the same hours and values.
    second = ingest(
        store, POINTS, scheduled=SLOT_15 + timedelta(hours=3),
        now=lambda: SLOT_15 + LAG + timedelta(minutes=5),
        fetch=Provider(SLOT_15 + LAG), sleep=lambda s: None,
    )
    assert second.outcome == PUBLISHED
    assert second.snapshot_id == first.snapshot_id  # Same data, same name.
    assert second.pointer.fetched_utc > fetched  # Only the fetch metadata moved.
    assert second.pointer.model_run_started_utc == first.pointer.model_run_started_utc


@pytest.mark.parametrize("workers", [8])
def test_concurrent_invocations_of_one_slot_publish_exactly_once(workers):
    store = MemoryStore()
    gate = threading.Barrier(workers)
    fetched = SLOT_15 + LAG
    provider = Provider(fetched)

    def fetch(url):
        if url not in LIVE["run_metadata"]:
            gate.wait(timeout=10)  # Everyone passes the early check before anyone publishes.
        return provider(url)

    results = []
    threads = [
        threading.Thread(target=lambda: results.append(
            ingest(store, POINTS, scheduled=SLOT_15, now=lambda: fetched, fetch=fetch, sleep=lambda s: None)))
        for _ in range(workers)
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=30)
    outcomes = sorted(r.outcome for r in results)
    assert outcomes == [DUPLICATE_SLOT] * (workers - 1) + [PUBLISHED]
    assert store.pointer_writes == 1
    assert len(store.keys()) == 2  # Same content and fetch time: one immutable pair, written once.


def test_concurrent_invocations_of_different_slots_leave_the_newest():
    store = MemoryStore()
    slots = [SLOT_15 + timedelta(hours=3 * i) for i in range(6)]
    threads = [threading.Thread(target=run, args=(store, s)) for s in reversed(slots)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=30)
    assert store.read_pointer().slot_id == slot_id(slots[-1])


# --- T18: interrupted and corrupted writes ---------------------------------------


@pytest.mark.parametrize("failing_put, kept", [(1, 0), (2, 1)])
def test_an_interrupted_write_never_becomes_active(failing_put, kept):
    store = MemoryStore(fail_on_put={failing_put})
    result = run(store)[0]
    assert result.outcome == FAILED and result.error_code == "OBJECT_WRITE_FAILED"
    assert store.read_pointer() is None
    assert not any(k.endswith("manifest.json") for k in store.keys())  # No commit marker.
    assert len(store.keys()) == kept  # An orphaned payload at most, never referenced.
    assert store.read_status().status == "FAILED"


def test_a_failed_slot_can_be_retried_and_then_succeeds():
    store = MemoryStore(fail_on_put={2})
    assert run(store)[0].outcome == FAILED
    retry = run(store)[0]  # The same slot again: allowed, because it never published.
    assert retry.outcome == PUBLISHED and store.read_pointer().slot_id == retry.slot_id


class CorruptOnRead(MemoryStore):
    """Returns damaged payload bytes on read-back, as a bad disk or upload might."""

    def get_object(self, key):
        data = super().get_object(key)
        return data[:-5] + b"     " if data is not None and key.endswith("payload.json") else data


def test_a_snapshot_that_does_not_read_back_intact_is_not_published():
    store = CorruptOnRead()
    result = run(store)[0]
    assert result.outcome == FAILED and result.error_code == "SNAPSHOT_VERIFY_FAILED"
    assert store.read_pointer() is None


def test_an_existing_key_with_different_bytes_is_never_overwritten():
    store = MemoryStore()
    pointer = run(MemoryStore())[0].pointer  # Learn the keys from an identical run.
    payload_key, _ = object_keys(pointer.folder)
    store.put_object_if_absent(payload_key, b"something else")
    result = run(store)[0]
    assert result.outcome == FAILED and result.error_code == "OBJECT_CONFLICT"
    assert store.get_object(payload_key) == b"something else" and store.read_pointer() is None
    with pytest.raises(ObjectConflict):
        store.put_object_if_absent(payload_key, b"another")


def test_payload_and_manifest_integrity():
    store = MemoryStore()
    pointer = run(store)[0].pointer
    payload_key, manifest_key = object_keys(pointer.folder)
    stored_payload, stored_manifest = store.get_object(payload_key), store.get_object(manifest_key)
    manifest = json.loads(stored_manifest)
    assert hashlib.sha256(stored_payload).hexdigest() == manifest["payload_sha256"]
    assert hashlib.sha256(stored_manifest).hexdigest() == pointer.manifest_sha256
    assert encode_manifest(manifest) == stored_manifest
    assert manifest["mode"] == "LIVE" and manifest["model_id"] == LIVE["model"]
    assert [p["weather_point_id"] for p in manifest["points"]] == [p["weather_point_id"] for p in POINTS]
    assert pointer.coverage_start_utc <= pointer.coverage_end_utc


# --- T18: failures, retries and status -------------------------------------------


def test_a_failed_newer_run_reports_degraded_and_keeps_the_earlier_forecast():
    store = MemoryStore()
    good = run(store)[0]
    later = SLOT_15 + timedelta(hours=3)
    down = Provider(later + LAG, forecast=[FetchError("PROVIDER_HTTP_ERROR", True, 503)])
    failed = run(store, slot=later, provider=down)[0]
    assert failed.outcome == FAILED and failed.error_code == "PROVIDER_HTTP_ERROR"
    assert store.read_pointer() == good.pointer

    health = live_health(store, later + LAG)
    HEALTH.validate(health)
    assert health["status"] == "DEGRADED"
    assert health["last_attempt_status"] == "FAILED" and health["last_attempt_utc"] == "2026-01-01T19:41:09Z"
    assert health["last_successful_ingestion_utc"] == good.pointer.fetched_utc
    assert health["snapshot_id"] == good.snapshot_id
    assert health["correlation_id"] == failed.correlation_id


@pytest.mark.parametrize("running_for, expected", [
    (timedelta(seconds=360), "OK"),  # Still within the function's timeout.
    (job.ATTEMPT_ABANDONED_AFTER, "OK"),
    (job.ATTEMPT_ABANDONED_AFTER + timedelta(seconds=1), "DEGRADED"),
])
def test_a_newer_run_left_in_progress_reports_degraded_once_abandoned(running_for, expected):
    store = MemoryStore()
    good = run(store)[0]
    now = SLOT_15 + timedelta(hours=3) + LAG
    assert store.record_attempt(AttemptStatus(
        "2026-01-01T18:00:00Z", "IN_PROGRESS", iso_utc(now - running_for), "inv-2", "corr-2"))
    health = live_health(store, now)
    HEALTH.validate(health)
    assert (health["status"], health["last_attempt_status"]) == (expected, "IN_PROGRESS")
    assert health["snapshot_id"] == good.snapshot_id
    assert live_health(store, SLOT_15 + LAG + timedelta(hours=8))["status"] == "STALE"  # STALE still wins.


def test_an_old_in_progress_record_of_the_published_slot_is_not_a_failure():
    store = MemoryStore()
    good = run(store)[0]
    assert store.record_attempt(AttemptStatus(
        good.slot_id, "IN_PROGRESS", "2026-01-01T15:00:00Z", "inv-2", "corr-2"))
    assert live_health(store, SLOT_15 + LAG)["status"] == "OK"


def test_health_is_ok_after_success_and_stale_once_too_old():
    store = MemoryStore()
    good = run(store)[0]
    fetched = SLOT_15 + LAG
    ok = live_health(store, fetched + timedelta(hours=1))
    HEALTH.validate(ok)
    assert ok["status"] == "OK" and ok["last_attempt_status"] == "SUCCEEDED"
    assert ok["source_issue_utc"] == good.pointer.model_run_started_utc
    assert (ok["coverage_start_utc"], ok["coverage_end_utc"]) == (
        good.pointer.coverage_start_utc, good.pointer.coverage_end_utc)
    stale = live_health(store, fetched + timedelta(hours=7, seconds=1))  # The 7-hour limit.
    HEALTH.validate(stale)
    assert stale["status"] == "STALE"


def test_health_with_no_ingestion_is_unavailable_and_says_nothing_else():
    health = live_health(MemoryStore(), SLOT_15)
    HEALTH.validate(health)
    assert health["status"] == "UNAVAILABLE"
    assert {v for k, v in health.items() if k != "status"} == {None}


def test_replay_data_never_appears_in_live_health():
    store = MemoryStore()
    replay = ROOT / "data" / "replay"
    folder = json.loads((replay / "current.json").read_text())["replay_id"]
    for name in ("payload.json", "manifest.json"):
        store.put_object_if_absent(f"replay/{folder}/{name}", (replay / folder / name).read_bytes())
    assert live_health(store, SLOT_15)["status"] == "UNAVAILABLE"

    good = run(store)[0]
    health = live_health(store, SLOT_15 + LAG)
    assert health["model_id"] == LIVE["model"] and health["snapshot_id"] == good.snapshot_id
    assert "era5" not in json.dumps(health)

    # Even a pointer that somehow names a replay model is not reported as live health.
    forged = MemoryStore()
    forged.publish_pointer_if_newer(replace(good.pointer, model_id=CONFIG["replay"]["model"]))
    assert live_health(forged, SLOT_15 + LAG)["status"] == "UNAVAILABLE"

    with pytest.raises(ValueError):
        ingest(MemoryStore(), POINTS, scheduled=SLOT_15, source=CONFIG["replay"], fetch=Provider(SLOT_15))


def test_transient_failures_are_retried_within_the_limit():
    flaky = Provider(SLOT_15 + LAG, forecast=[
        FetchError("PROVIDER_UNREACHABLE", True), FetchError("PROVIDER_HTTP_ERROR", True, 429),
        payload(SLOT_15 + LAG),
    ])
    result, provider, sleeps = run(MemoryStore(), provider=flaky)
    assert result.outcome == PUBLISHED
    assert provider.calls == ["forecast"] * 3 + ["meta", "meta"] and result.provider_calls == 5
    assert sleeps == list(job.BACKOFF_SECONDS)


def test_retries_stop_at_the_limit():
    down = Provider(SLOT_15 + LAG, forecast=[FetchError("PROVIDER_HTTP_ERROR", True, 503)])
    result, provider, sleeps = run(MemoryStore(), provider=down, attempts=3)
    assert result.outcome == FAILED and result.error_code == "PROVIDER_HTTP_ERROR"
    assert provider.calls == ["forecast"] * 3 and result.provider_calls == 3 and len(sleeps) == 2


def test_a_permanent_failure_is_not_retried():
    refused = Provider(SLOT_15 + LAG, forecast=[FetchError("PROVIDER_HTTP_ERROR", False, 400)])
    result, provider, sleeps = run(MemoryStore(), provider=refused)
    assert result.outcome == FAILED and provider.calls == ["forecast"] and sleeps == []


def test_a_failure_of_the_run_metadata_fails_the_slot():
    no_meta = Provider(SLOT_15 + LAG, meta=[FetchError("PROVIDER_UNREACHABLE", True)])
    store = MemoryStore()
    result, provider, _ = run(store, provider=no_meta, attempts=2)
    assert result.outcome == FAILED and result.error_code == "PROVIDER_UNREACHABLE"
    assert provider.calls == ["forecast", "meta", "meta"] and store.read_pointer() is None


def test_attempts_must_be_bounded_and_positive():
    with pytest.raises(ValueError):
        run(MemoryStore(), attempts=0)


BAD_ANSWERS = {
    "not JSON": (b"<html>busy</html>", "MALFORMED"),
    "provider error": (json.dumps({"error": True, "reason": "bad model"}).encode(), "PROVIDER_ERROR"),
    "one location missing": (json.dumps(json.loads(payload(SLOT_15 + LAG))[:4]).encode(), "WRONG_LOCATION_COUNT"),
    "hours for another fetch": (payload(SLOT_15 + LAG - timedelta(hours=6)), "WRONG_PERIOD"),
    "empty body": (b"", "MALFORMED"),
}


@pytest.mark.parametrize("name", BAD_ANSWERS)
def test_invalid_upstream_answers_fail_safely(name, caplog):
    body, code = BAD_ANSWERS[name]
    store = MemoryStore()
    with caplog.at_level(logging.INFO, logger="winterway.ingest"):
        result = run(store, provider=Provider(SLOT_15 + LAG, forecast=[body]))[0]
    assert result.outcome == FAILED and result.error_code == code
    assert store.read_pointer() is None and store.keys() == []  # Nothing written for a bad answer.
    assert store.read_status().error_code == code
    assert "bad model" not in caplog.text and "busy" not in caplog.text  # Provider text is not logged.


def test_unreadable_run_metadata_fails_safely():
    result = run(MemoryStore(), provider=Provider(SLOT_15 + LAG, meta=[b"{}"]))[0]
    assert result.outcome == FAILED and result.error_code == "RUN_METADATA_UNREADABLE"


def test_an_unexpected_error_is_reported_with_a_safe_code(caplog):
    broken = Provider(SLOT_15 + LAG, forecast=[RuntimeError("secret-looking detail")])
    with caplog.at_level(logging.INFO, logger="winterway.ingest"):
        result = run(MemoryStore(), provider=broken)[0]
    assert result.outcome == FAILED and result.error_code == "INTERNAL_ERROR"


class StatusDown(MemoryStore):
    def record_attempt(self, status):
        raise StoreError("STATUS_WRITE_FAILED")


def test_a_status_write_failure_does_not_stop_publication():
    store = StatusDown()
    assert run(store)[0].outcome == PUBLISHED and store.read_pointer() is not None


def test_the_publication_condition():
    base = run(MemoryStore())[0].pointer
    later = replace(base, slot_id="2026-01-01T18:00:00Z")
    assert is_newer(base, None)
    assert not is_newer(base, base)  # The same slot is not newer.
    assert is_newer(later, base) and not is_newer(base, later)
    assert not is_newer(replace(later, model_run_started_utc="2026-01-01T00:00:00Z"), base)
    assert is_newer(replace(later, model_run_started_utc=None), base)  # Unknown run: slot decides.


# --- Logging ---------------------------------------------------------------------


def test_every_log_line_is_json_with_the_correlation_id(caplog):
    with caplog.at_level(logging.INFO, logger="winterway.ingest"):
        result = run(MemoryStore(), provider=Provider(
            SLOT_15 + LAG, forecast=[FetchError("PROVIDER_UNREACHABLE", True), payload(SLOT_15 + LAG)]))[0]
    lines = [json.loads(r.getMessage()) for r in caplog.records if r.name == "winterway.ingest"]
    assert [line["event"] for line in lines] == ["started", "fetch_failed", "published", "finished"]
    assert {line["correlation_id"] for line in lines} == {result.correlation_id}
    assert {line["slot_id"] for line in lines} == {result.slot_id}
    assert "latitude" not in caplog.text  # No request URLs or coordinates in the log.


# --- Assessment stays offline (PRD 15.1) ------------------------------------------


def test_assessment_never_calls_the_weather_provider(monkeypatch):
    def refuse(*args, **kwargs):
        raise AssertionError("the assessment tried to use the network")

    monkeypatch.setattr(socket.socket, "connect", refuse)
    monkeypatch.setattr(urllib.request, "urlopen", refuse)
    monkeypatch.setattr(job, "http_fetch", refuse)

    loaded = load_context(ROOT / "data", "LIVE", packaged_rules())
    now = loaded.context.forecast_fetched + timedelta(hours=1)
    departure = (now + timedelta(hours=2)).astimezone(IST)
    request = {
        "schema_version": "ww.v1", "context_id": loaded.context.context_id, "mode": "LIVE",
        "origin_waypoint_id": "SHIMLA", "destination_waypoint_id": "NARKANDA",
        "travel_date_local": departure.date().isoformat(), "departure_time_local": departure.strftime("%H:%M"),
        "timezone": "Asia/Kolkata", "stay_minutes": 120, "selected_delay_min": 0, "vehicle_class": "UNSPECIFIED",
    }
    context = replace(loaded.context, evaluated_at=now)
    result = assess(context, parse_request(request, context, validator("AssessRequest")))
    validator("AssessResponse").validate(result)
    # The packaged rules graded every stretch from the stored forecast alone.
    assert result["exposure_assessment"] == "ASSESSED"
    assert {t["exposure_tier"] for t in result["outbound"]["traversals"]} <= {"LOW", "MODERATE", "UNKNOWN"}


def test_a_pointer_is_compatible_with_current_json():
    pointer = run(MemoryStore())[0].pointer
    assert set(pointer.as_current_json()) == {"folder", "manifest_sha256"}
    assert isinstance(pointer, Pointer) and set(pointer.as_item()) >= {"slot_id", "snapshot_id", "fetched_utc"}
