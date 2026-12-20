"""AreaForecastFn core: fetch, check, store and publish one forecast for every point of an area (E6, AP-14).

A separate job: `backend/jobs/ingest.py`, which insists on the five points of the stored road, is not changed.
It reuses that job's slot IDs, retries, results and the `IngestionStore` interface, with the area's own two
items (`AREA#<area>#POINTER`, `AREA#<area>#ATTEMPT`) and its objects under `areas/<area>/`.

One call handles one scheduled slot:

1. Stop early if the area's pointer already holds this slot or a later one.
2. Record the attempt as IN_PROGRESS.
3. Read the model's run times, fetch every batch of at most 50 points with a pause that keeps the job under
   600 points a minute, then read the run times again. If a run changed meanwhile, start again once; if it
   changes again, refuse (MODEL_RUN_CHANGED). Batches of different runs are never joined.
4. Check every batch and join them (`backend/io/area_snapshot.build_manifest`): any failed batch or missing
   point fails the whole slot.
5. Write every batch, then the manifest last, as immutable objects; read them back and check them again.
6. Publish the pointer with one conditional write. Its folder starts with the area version, so the forecast
   always says which area it was made for. An older slot or a model run going backwards cannot replace it.

Everything or nothing: a failure at any step leaves the previous forecast published. Never raises for an
expected failure. Logs carry no forecast values and no request addresses.
"""

import hashlib
import json
import logging
import time as _time
import uuid
from collections.abc import Callable
from datetime import UTC, datetime

from backend.domain.timing import iso_utc
from backend.io import area_snapshot
from backend.io.open_meteo import WeatherError, coverage, request_url
from backend.io.store import AttemptStatus, IngestionStore, Pointer, StoreError

from .ingest import (
    DEFAULT_ATTEMPTS, DUPLICATE_SLOT, FAILED, LIVE, PUBLISHED, SUPERSEDED, Fetch, FetchError, IngestionResult,
    correlation_for, fetch_with_retries, http_fetch, live_health, parse_model_runs, slot_id,
)

AREA_PREFIX = "areas"  # Object keys: areas/<area id>/<area version>/<snapshot id>/<fetched>/<file>
log = logging.getLogger("winterway.area_ingest")


def area_points(area) -> list[dict]:
    """The area's forecast points in request order, as the five-point job's points."""
    return [{"weather_point_id": p["weather_point_id"], "lon": p["lon_e7"] / 1e7, "lat": p["lat_e7"] / 1e7} for p in area.points]


def pause_seconds(settings: dict) -> float:
    """The wait between two batches that keeps the job under the provider's points a minute (config/areas.json)."""
    forecast = settings["forecast"]
    return 60 * forecast["batch_points"] / forecast["max_points_per_minute"]


def folder_of(manifest: dict) -> str:
    return f"{manifest['area_version']}/{manifest['snapshot_id']}/{manifest['fetched_utc'].replace(':', '')}"


def object_key(area_id: str, folder: str, file: str) -> str:
    return f"{AREA_PREFIX}/{area_id}/{folder}/{file}"


def encode_manifest(manifest: dict) -> bytes:
    return (json.dumps(manifest, indent=2, ensure_ascii=False, allow_nan=False) + "\n").encode()


def area_ingest(
    store: IngestionStore,
    area,
    settings: dict,
    *,
    scheduled: datetime,
    now: Callable[[], datetime] = lambda: datetime.now(UTC),
    fetch: Fetch = http_fetch,
    invocation_id: str | None = None,
    attempts: int = DEFAULT_ATTEMPTS,
    sleep: Callable[[float], None] = _time.sleep,
) -> IngestionResult:
    """Run one scheduled slot for one area. See the module docstring."""
    if attempts < 1:
        raise ValueError("attempts must be at least 1")
    source = LIVE
    slot = slot_id(scheduled)
    invocation_id = invocation_id or uuid.uuid4().hex
    correlation = correlation_for(slot, invocation_id)
    ctx = {"slot_id": slot, "invocation_id": invocation_id, "correlation_id": correlation, "model_id": source["model"],
           "area_id": area.area_id, "area_version": area.version}
    started = now()
    calls = 0
    points = area_points(area)

    def result(outcome, **extra) -> IngestionResult:
        _log("finished", ctx, outcome=outcome, provider_calls=calls,
             **{k: v for k, v in extra.items() if k in ("snapshot_id", "error_code")})
        return IngestionResult(outcome, slot, invocation_id, correlation, provider_calls=calls, **extra)

    def status(state: str, error_code: str | None = None, snapshot: str | None = None) -> None:
        record = AttemptStatus(slot, state, iso_utc(started), invocation_id, correlation, error_code, snapshot)
        try:
            if not store.record_attempt(record):
                _log("status_not_recorded_newer_slot_exists", ctx, state=state)
        except StoreError as error:
            _log("status_write_failed", ctx, code=error.code, state=state)

    def fail(code: str) -> IngestionResult:
        status("FAILED", code)
        return result(FAILED, error_code=code)

    def fetched_once(url: str) -> bytes:
        nonlocal calls
        try:
            body, n = fetch_with_retries(fetch, url, attempts, sleep, ctx)
        except FetchError as error:
            calls += getattr(error, "calls", 0)
            raise
        calls += n
        return body

    def run_times() -> list[dict]:
        return parse_model_runs({url: fetched_once(url) for url in source["run_metadata"]})

    _log("started", ctx, scheduled_utc=iso_utc(scheduled), started_utc=iso_utc(started), points=len(points))
    try:
        active = store.read_pointer()
        if active is not None and active.slot_id >= slot:
            outcome = DUPLICATE_SLOT if active.slot_id == slot else SUPERSEDED
            return result(outcome, snapshot_id=active.snapshot_id, pointer=active)
        status("IN_PROGRESS")
        try:
            groups = area_snapshot.batches(points)
        except WeatherError as error:
            return fail(error.code)
        wait = pause_seconds(settings)
        for round_ in (1, 2):
            try:
                before = run_times()
                payloads = []
                for i, group in enumerate(groups):
                    if i:
                        sleep(wait)
                    url = request_url(source, group, past_hours=source["past_hours"], forecast_hours=source["forecast_hours"])
                    payloads.append(fetched_once(url))
                fetched = now().replace(microsecond=0)
                after = run_times()
            except FetchError as error:
                return fail(error.code)
            except (KeyError, TypeError, ValueError, OverflowError):
                return fail("RUN_METADATA_UNREADABLE")
            if [r["run_started_utc"] for r in before] == [r["run_started_utc"] for r in after]:
                break
            if round_ == 2:
                return fail("MODEL_RUN_CHANGED")
            _log("model_run_changed_starting_again", ctx)

        try:
            manifest, snapshot = area_snapshot.build_manifest(area.area_id, area.version, points, payloads, fetched, after, source)
        except WeatherError as error:
            return fail(error.code)

        folder = folder_of(manifest)
        manifest_bytes = encode_manifest(manifest)
        try:
            for entry, payload in zip(manifest["batches"], payloads):
                store.put_object_if_absent(object_key(area.area_id, folder, entry["file"]), payload)
            store.put_object_if_absent(object_key(area.area_id, folder, "manifest.json"), manifest_bytes)  # Last.
        except StoreError as error:
            return fail(error.code)
        try:
            verify_stored(store, area.area_id, folder, manifest_bytes)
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
            winner = store.read_pointer()
            if winner is not None and winner.slot_id < slot:
                return fail("MODEL_RUN_REGRESSED")
            status("SUCCEEDED", snapshot=manifest["snapshot_id"])
            outcome = DUPLICATE_SLOT if winner is not None and winner.slot_id == slot else SUPERSEDED
            return result(outcome, snapshot_id=manifest["snapshot_id"], pointer=winner)
        status("SUCCEEDED", snapshot=manifest["snapshot_id"])
        _log("published", ctx, snapshot_id=pointer.snapshot_id, folder=folder, batches=len(payloads),
             coverage_start_utc=pointer.coverage_start_utc, coverage_end_utc=pointer.coverage_end_utc,
             model_run_started_utc=pointer.model_run_started_utc)
        return result(PUBLISHED, snapshot_id=pointer.snapshot_id, pointer=pointer)
    except Exception:  # Unexpected: log the stack (it holds no secrets), report a safe code.
        log.exception(json.dumps({"event": "unexpected_error", **ctx}))
        return fail("INTERNAL_ERROR")


def read_stored(store: IngestionStore, area_id: str, folder: str, manifest_sha256: str | None = None) -> tuple[dict, list[bytes]]:
    """A stored area forecast's manifest and batches, checked against their checksums."""
    _, manifest, payloads = read_stored_bytes(store, area_id, folder, manifest_sha256)
    return manifest, payloads


def read_stored_bytes(store: IngestionStore, area_id: str, folder: str, manifest_sha256: str | None = None) -> tuple[bytes, dict, list[bytes]]:
    """As read_stored, with the manifest's exact stored bytes first."""
    raw = store.get_object(object_key(area_id, folder, "manifest.json"))
    if raw is None:
        raise WeatherError("SNAPSHOT_UNAVAILABLE", "the area forecast's manifest is missing")
    if manifest_sha256 is not None and hashlib.sha256(raw).hexdigest() != manifest_sha256:
        raise WeatherError("SNAPSHOT_CORRUPT", "the manifest is not the published one")
    manifest = json.loads(raw)
    payloads = []
    for entry in manifest["batches"]:
        body = store.get_object(object_key(area_id, folder, entry["file"]))
        if body is None or hashlib.sha256(body).hexdigest() != entry["payload_sha256"]:
            raise WeatherError("SNAPSHOT_CORRUPT", "a batch is missing or changed")
        payloads.append(body)
    return raw, manifest, payloads


def verify_stored(store: IngestionStore, area_id: str, folder: str, manifest_bytes: bytes) -> None:
    """Read everything back and check it as a reader would, before the pointer moves."""
    manifest, payloads = read_stored(store, area_id, folder, hashlib.sha256(manifest_bytes).hexdigest())
    fetched = datetime.fromisoformat(manifest["fetched_utc"].replace("Z", "+00:00"))
    again, _ = area_snapshot.build_manifest(
        manifest["area_id"], manifest["area_version"], manifest["points"], payloads, fetched, manifest["model_runs"],
    )
    if again != manifest:
        raise WeatherError("SNAPSHOT_CORRUPT", "the stored forecast does not describe its data")


def area_health(store: IngestionStore, now: datetime, area_version: str) -> dict:
    """The area's own update status, shaped as LivePipelineHealth (plan AP-15). A forecast made for another
    area version counts as none."""
    health = live_health(store, now)
    pointer = store.read_pointer()
    if pointer is not None and not pointer.folder.startswith(f"{area_version}/"):
        health = {**health, "status": "UNAVAILABLE"}
    return health


def _log(event: str, context: dict, **fields) -> None:
    log.info(json.dumps({"event": event, **context, **fields}, sort_keys=True, default=str))
