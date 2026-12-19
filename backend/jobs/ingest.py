"""ForecastIngestionFn core: fetch, validate, store and publish one live forecast (PRD 6.1, 10.1, 10.2).

One call to `ingest` handles one scheduled slot:

1. Work out the deterministic slot ID from the scheduled time, and a separate
   invocation ID and correlation ID for logs.
2. Stop early, without calling the provider, if the active pointer already
   holds this slot or a later one (idempotent retries, late older runs).
3. Record the attempt as IN_PROGRESS.
4. Fetch the five-point batch and the model-run metadata, with bounded retries.
5. Validate with the existing `build_manifest` (which calls `normalise`).
   Nothing new is decided about the weather here.
6. Write the payload, then the manifest, as immutable objects. The manifest is
   written last, so a half-written snapshot has no manifest and is never read.
7. Read both objects back and re-check them before publishing.
8. Publish the pointer with one conditional write. An older slot, or a model
   run going backwards, cannot replace a newer pointer.
9. Record the attempt as SUCCEEDED or FAILED. A failure never moves the pointer.

Storage is the `IngestionStore` interface (backend/io/store.py), so this module
has no AWS dependency. It never raises for an expected failure: it returns an
`IngestionResult` and logs one JSON line per step. The Lambda adapter (Task 3)
decides how to report a FAILED result to the scheduler.

The exposure rules are not touched: ingestion stores weather only. D1 and the
EXPOSURE_NOT_ASSESSED release are unaffected.
"""

import hashlib
import json
import logging
import time as _time
import urllib.error
import urllib.request
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path

from backend.domain.freshness import live_freshness
from backend.domain.models import WeatherFreshness
from backend.domain.timing import iso_utc
from backend.io.open_meteo import CONFIG, WeatherError, coverage, request_url
from backend.io.snapshot import build_manifest
from backend.io.store import AttemptStatus, IngestionStore, Pointer, StoreError

LIVE = CONFIG["live"]
CADENCE = timedelta(hours=3)  # Owner decision, 18 December 2026: fetch every 3 hours.
LIVE_PREFIX = "live"  # Object keys: live/<snapshot_id>/<fetched_utc without colons>/{payload,manifest}.json
DEFAULT_ATTEMPTS = 3  # Per provider call. Bounded; see fetch_with_retries.
BACKOFF_SECONDS = (2, 8)  # Waits between attempts 1-2 and 2-3. Short enough for a Lambda timeout.
FETCH_TIMEOUT_SECONDS = 30
USER_AGENT = "winterway-ingest/0.1"
# A run still IN_PROGRESS this long after it started died without recording a result. Well above the
# function's 360 s timeout (infra/template.yaml).
ATTEMPT_ABANDONED_AFTER = timedelta(minutes=15)

log = logging.getLogger("winterway.ingest")

# Outcomes. Only FAILED means the slot did not produce a usable snapshot.
PUBLISHED = "PUBLISHED"  # New snapshot stored and made active.
DUPLICATE_SLOT = "DUPLICATE_SLOT"  # This slot is already the active one; nothing done.
SUPERSEDED = "SUPERSEDED"  # A later slot is already active; this older run changed nothing.
FAILED = "FAILED"  # Nothing published; the previous pointer is untouched.


class FetchError(Exception):
    """A provider call failed. `transient` says whether trying again can help."""

    def __init__(self, code: str, transient: bool, status: int | None = None):
        super().__init__(code if status is None else f"{code} (HTTP {status})")
        self.code = code
        self.transient = transient
        self.status = status


Fetch = Callable[[str], bytes]


@dataclass(frozen=True)
class IngestionResult:
    outcome: str
    slot_id: str
    invocation_id: str
    correlation_id: str
    snapshot_id: str | None = None
    error_code: str | None = None
    provider_calls: int = 0
    pointer: Pointer | None = None


# --- Identity -------------------------------------------------------------------


def slot_id(scheduled: datetime, cadence: timedelta = CADENCE) -> str:
    """The scheduled slot a run belongs to: its time floored to the cadence, as sortable UTC text.

    The same scheduled time always gives the same ID, so a retried or duplicated
    invocation is recognised. A slightly late start still lands in its own slot.
    """
    if scheduled.utcoffset() != timedelta(0):
        raise ValueError("the scheduled time must be UTC")
    step = int(cadence.total_seconds())
    seconds = int(scheduled.timestamp()) // step * step
    return iso_utc(datetime.fromtimestamp(seconds, UTC))


def correlation_for(slot: str, invocation_id: str) -> str:
    """Safe to show in the app and match to a log line. Carries no request data."""
    compact = slot.replace("-", "").replace(":", "")
    return f"ingest-{compact}-{invocation_id[:12]}"


def snapshot_folder(manifest: dict) -> str:
    """Same folder naming as backend.io.snapshot.write_snapshot, so the layouts match."""
    return f"{manifest['snapshot_id']}/{manifest['fetched_utc'].replace(':', '')}"


def object_keys(folder: str) -> tuple[str, str]:
    return f"{LIVE_PREFIX}/{folder}/payload.json", f"{LIVE_PREFIX}/{folder}/manifest.json"


def encode_manifest(manifest: dict) -> bytes:
    """Byte-for-byte the encoding write_snapshot uses, so checksums agree across stores."""
    return (json.dumps(manifest, indent=2, ensure_ascii=False, allow_nan=False) + "\n").encode("utf-8")


# --- Provider calls -------------------------------------------------------------


def http_fetch(url: str) -> bytes:
    """GET one URL. Classifies failures so only transient ones are retried."""
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(request, timeout=FETCH_TIMEOUT_SECONDS) as response:
            return response.read()
    except urllib.error.HTTPError as error:
        transient = error.code >= 500 or error.code == 429
        raise FetchError("PROVIDER_HTTP_ERROR", transient, error.code) from None
    except (urllib.error.URLError, TimeoutError, OSError):
        raise FetchError("PROVIDER_UNREACHABLE", True) from None


def fetch_with_retries(
    fetch: Fetch, url: str, attempts: int, sleep: Callable[[float], None], context: dict
) -> tuple[bytes, int]:
    """Call `fetch` at most `attempts` times. Returns the body and the number of calls made.

    Only transient failures are retried. Anything else (including an
    unexpected exception from `fetch`) stops at once.
    """
    if attempts < 1:
        raise ValueError("attempts must be at least 1")
    for attempt in range(1, attempts + 1):
        try:
            return fetch(url), attempt
        except FetchError as error:
            final = attempt == attempts or not error.transient
            _log("fetch_failed", context, attempt=attempt, code=error.code, status=error.status,
                 transient=error.transient, will_retry=not final)
            if final:
                error.calls = attempt
                raise
            sleep(BACKOFF_SECONDS[min(attempt, len(BACKOFF_SECONDS)) - 1])
    raise AssertionError("unreachable")


def parse_model_runs(bodies: dict[str, bytes]) -> list[dict]:
    """The model-run records build_manifest expects, from each metadata file.

    Same fields as scripts.probe_weather.run_times, which cannot be imported
    here because scripts/ is not part of the deployed package.
    """
    rows = []
    for url in LIVE["run_metadata"]:
        meta = json.loads(bodies[url])
        rows.append(
            {
                "source": url,
                "run_started_utc": iso_utc(datetime.fromtimestamp(meta["last_run_initialisation_time"], UTC)),
                "run_available_utc": iso_utc(datetime.fromtimestamp(meta["last_run_availability_time"], UTC)),
                "update_interval_hours": meta["update_interval_seconds"] / 3600,
            }
        )
    return rows


def points_from_route(data: Path) -> list[dict]:
    """The five configured weather points, in order, from the pinned route mapping.

    The same list scripts.live_check.fetch_once uses. Task 3 decides where the
    Lambda reads the mapping from (packaged or S3); the job itself only needs the list.
    """
    from backend.io.route_asset import current_route, load_mapping

    asset = current_route(data / "route")
    return list(load_mapping(data / "route" / asset.version, asset).points)


# --- The job ----------------------------------------------------------------------


def ingest(
    store: IngestionStore,
    points: list[dict],
    *,
    scheduled: datetime,
    now: Callable[[], datetime] = lambda: datetime.now(UTC),
    fetch: Fetch = http_fetch,
    invocation_id: str | None = None,
    attempts: int = DEFAULT_ATTEMPTS,
    sleep: Callable[[float], None] = _time.sleep,
    source: dict = LIVE,
) -> IngestionResult:
    """Run one scheduled slot. Never raises for an expected failure. See the module docstring."""
    if source != LIVE:
        raise ValueError("ingestion is for the live forecast only; replay data is imported separately")
    if attempts < 1:
        raise ValueError("attempts must be at least 1")
    slot = slot_id(scheduled)
    invocation_id = invocation_id or uuid.uuid4().hex
    correlation = correlation_for(slot, invocation_id)
    ctx = {"slot_id": slot, "invocation_id": invocation_id, "correlation_id": correlation, "model_id": source["model"]}
    started = now()
    calls = 0

    def result(outcome, **extra) -> IngestionResult:
        _log("finished", ctx, outcome=outcome, provider_calls=calls,
             **{k: v for k, v in extra.items() if k in ("snapshot_id", "error_code")})
        return IngestionResult(outcome, slot, invocation_id, correlation, provider_calls=calls, **extra)

    def status(state: str, error_code: str | None = None, snapshot: str | None = None) -> None:
        record = AttemptStatus(slot, state, iso_utc(started), invocation_id, correlation, error_code, snapshot)
        try:
            written = store.record_attempt(record)
        except StoreError as error:  # The pointer is still right; only the status is behind.
            _log("status_write_failed", ctx, code=error.code, state=state)
            return
        if not written:
            _log("status_not_recorded_newer_slot_exists", ctx, state=state)

    def fail(code: str) -> IngestionResult:
        status("FAILED", code)
        return result(FAILED, error_code=code)

    _log("started", ctx, scheduled_utc=iso_utc(scheduled), started_utc=iso_utc(started))
    try:
        active = store.read_pointer()
        if active is not None and active.slot_id >= slot:
            outcome = DUPLICATE_SLOT if active.slot_id == slot else SUPERSEDED
            return result(outcome, snapshot_id=active.snapshot_id, pointer=active)

        status("IN_PROGRESS")

        url = request_url(source, points, past_hours=source["past_hours"], forecast_hours=source["forecast_hours"])
        try:
            body, n = fetch_with_retries(fetch, url, attempts, sleep, ctx)
            calls += n
            fetched = now().replace(microsecond=0)
            metadata = {}
            for meta_url in source["run_metadata"]:
                metadata[meta_url], n = fetch_with_retries(fetch, meta_url, attempts, sleep, ctx)
                calls += n
        except FetchError as error:
            calls += getattr(error, "calls", 0)
            return fail(error.code)

        try:
            runs = parse_model_runs(metadata)
        except (KeyError, TypeError, ValueError, OverflowError):
            return fail("RUN_METADATA_UNREADABLE")
        try:
            manifest, snapshot = build_manifest(body, points, fetched, runs, source)
        except WeatherError as error:
            return fail(error.code)

        folder = snapshot_folder(manifest)
        payload_key, manifest_key = object_keys(folder)
        manifest_bytes = encode_manifest(manifest)
        try:
            store.put_object_if_absent(payload_key, body)
            store.put_object_if_absent(manifest_key, manifest_bytes)  # Last: the commit marker.
        except StoreError as error:
            return fail(error.code)

        try:
            verify_stored(store, payload_key, manifest_key, manifest_bytes, points, source)
        except (StoreError, WeatherError):
            return fail("SNAPSHOT_VERIFY_FAILED")

        bounds = coverage(snapshot)
        pointer = Pointer(
            folder=folder,
            manifest_sha256=hashlib.sha256(manifest_bytes).hexdigest(),
            slot_id=slot,
            snapshot_id=manifest["snapshot_id"],
            model_id=manifest["model_id"],
            fetched_utc=manifest["fetched_utc"],
            model_run_started_utc=manifest["model_run_started_utc"],
            coverage_start_utc=iso_utc(bounds["start"]),
            coverage_end_utc=iso_utc(bounds["end"]),
            invocation_id=invocation_id,
            correlation_id=correlation,
            published_utc=iso_utc(now().replace(microsecond=0)),
        )
        try:
            published = store.publish_pointer_if_newer(pointer)
        except StoreError as error:
            return fail(error.code)

        if not published:
            # Another invocation published this slot or a later one meanwhile. Our
            # objects are valid but stay unreferenced; the newer pointer is left alone.
            winner = store.read_pointer()
            if winner is not None and winner.slot_id < slot:
                # Refused only because the model run would go backwards (PRD 10.1).
                return fail("MODEL_RUN_REGRESSED")
            status("SUCCEEDED", snapshot=manifest["snapshot_id"])
            outcome = DUPLICATE_SLOT if winner is not None and winner.slot_id == slot else SUPERSEDED
            return result(outcome, snapshot_id=manifest["snapshot_id"], pointer=winner)

        status("SUCCEEDED", snapshot=manifest["snapshot_id"])
        _log("published", ctx, snapshot_id=pointer.snapshot_id, folder=folder,
             coverage_start_utc=pointer.coverage_start_utc, coverage_end_utc=pointer.coverage_end_utc,
             model_run_started_utc=pointer.model_run_started_utc,
             absent_optional=snapshot["absent_optional"])
        return result(PUBLISHED, snapshot_id=pointer.snapshot_id, pointer=pointer)
    except Exception:  # Unexpected: log the stack (it holds no secrets), report a safe code.
        log.exception(json.dumps({"event": "unexpected_error", **ctx}))
        return fail("INTERNAL_ERROR")


def verify_stored(
    store: IngestionStore, payload_key: str, manifest_key: str, manifest_bytes: bytes,
    points: list[dict], source: dict = LIVE,
) -> dict:
    """Read the stored objects back and re-check them as backend.io.snapshot.load_snapshot does."""
    payload, stored_manifest = store.get_object(payload_key), store.get_object(manifest_key)
    if payload is None or stored_manifest is None:
        raise StoreError("OBJECT_MISSING_AFTER_WRITE")
    if stored_manifest != manifest_bytes:
        raise StoreError("MANIFEST_MISMATCH")
    manifest = json.loads(stored_manifest)
    if hashlib.sha256(payload).hexdigest() != manifest["payload_sha256"]:
        raise StoreError("PAYLOAD_CHECKSUM_MISMATCH")
    fetched = datetime.fromisoformat(manifest["fetched_utc"].replace("Z", "+00:00"))
    rebuilt, _ = build_manifest(payload, points, fetched, manifest["model_runs"], source)
    if rebuilt != manifest:
        raise StoreError("MANIFEST_DOES_NOT_DESCRIBE_PAYLOAD")
    return manifest


# --- Health (PRD 10.2), served in the LIVE context by backend/api/lambda_entry.py --


def live_health(store: IngestionStore, now: datetime) -> dict:
    """The contract's LivePipelineHealth, from the live pointer and attempt status only.

    Reads nothing under any other prefix, so replay data can never appear here.
    Only the Lambda API serves it. backend/api/context.py still says UNAVAILABLE.
    """
    pointer, attempt = store.read_pointer(), store.read_status()
    if pointer is not None and pointer.model_id != LIVE["model"]:
        pointer = None  # Not a live snapshot: report nothing rather than something wrong.

    if pointer is None:
        state = "UNAVAILABLE"
    else:
        fetched = _instant(pointer.fetched_utc)
        run = _instant(pointer.model_run_started_utc) if pointer.model_run_started_utc else None
        if live_freshness(now, fetched, run) is not WeatherFreshness.FRESH:
            state = "STALE"
        elif attempt is not None and attempt.slot_id > pointer.slot_id and _did_not_publish(attempt, now):
            state = "DEGRADED"  # "Last refresh failed · showing the earlier forecast"
        else:
            state = "OK"

    stamps = [s for s in (attempt and attempt.attempt_utc, pointer and pointer.published_utc) if s]
    return {
        "status": state,
        "last_attempt_utc": attempt.attempt_utc if attempt else None,
        "last_attempt_status": attempt.status if attempt else None,
        "last_successful_ingestion_utc": pointer.fetched_utc if pointer else None,
        "source_issue_utc": pointer.model_run_started_utc if pointer else None,
        "model_id": pointer.model_id if pointer else None,
        "coverage_start_utc": pointer.coverage_start_utc if pointer else None,
        "coverage_end_utc": pointer.coverage_end_utc if pointer else None,
        "snapshot_id": pointer.snapshot_id if pointer else None,
        "updated_at": max(stamps) if stamps else None,
        "correlation_id": (attempt or pointer).correlation_id if (attempt or pointer) else None,
    }


# --- Helpers --------------------------------------------------------------------


def _did_not_publish(attempt: AttemptStatus, now: datetime) -> bool:
    """Failed, or abandoned: still IN_PROGRESS long after the function must have stopped."""
    if attempt.status == "IN_PROGRESS":
        return now - _instant(attempt.attempt_utc) > ATTEMPT_ABANDONED_AFTER
    return attempt.status == "FAILED"


def _log(event: str, context: dict, **fields) -> None:
    """One JSON object per line, for CloudWatch Logs Insights. Never logs payloads or URLs with data."""
    log.info(json.dumps({"event": event, **context, **fields}, sort_keys=True, default=str))


def _instant(text: str) -> datetime:
    return datetime.fromisoformat(text.replace("Z", "+00:00"))
