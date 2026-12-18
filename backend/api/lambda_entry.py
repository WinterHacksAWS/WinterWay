"""CoreApiFn Lambda entry point: `backend.api.lambda_entry.lambda_handler`.

Translates an API Gateway HTTP API (payload format 2.0) event into the existing
`backend.api.handler.handle()` call and its answer back into a Lambda proxy
response. Every request goes through the same public path as the local API,
release gate included. No calculation happens here.

Data. `handle()` reads one data folder laid out like the repository's `data/`.
This module builds that folder in the Lambda's writable /tmp:

    <WW_CACHE_DIR>/data/route, terrain, evidence, replay   copied once per container
                                                            from the bundled WW_STATIC_DATA
    <WW_CACHE_DIR>/data/live/<folder>/{payload,manifest}.json   the active snapshot, from S3
    <WW_CACHE_DIR>/data/live/current.json                       written from the DynamoDB pointer

The bundled data/live is never used: the live forecast comes only from the
pointer. On each request the pointer is read again (PRD 3.1: recheck on every
request, even when warm). If it names the snapshot already cached, nothing is
downloaded. If it changed, the new objects are downloaded, checked against the
pointer's checksums, and only then is current.json switched. If the pointer
is missing, unreadable or its objects fail the checks, current.json is removed,
so LIVE answers 503 WEATHER_UNAVAILABLE through the existing code instead of
serving a forecast the pipeline no longer stands behind. Replay requests are
unaffected.

Environment:

    WW_BUCKET, WW_TABLE   as for ingestion (required for LIVE data)
    WW_STATIC_DATA        bundled data folder (default /var/task/data)
    WW_CACHE_DIR          writable cache (default /tmp/winterway)
    WW_ALLOWED_ORIGINS    comma-separated browser origins allowed by CORS (default: none)
    WW_LOG_LEVEL          default INFO
"""

import base64
import binascii
import hashlib
import json
import logging
import os
import re
import shutil
import uuid
from collections.abc import Mapping
from datetime import datetime
from pathlib import Path

from backend.io.aws_store import S3DynamoStore
from backend.io.open_meteo import CONFIG
from backend.io.store import IngestionStore, Pointer, StoreError
from backend.jobs.ingest import object_keys

from .handler import MAX_BODY_BYTES, handle

DEFAULT_STATIC_DATA = "/var/task/data"
DEFAULT_CACHE_DIR = "/tmp/winterway"
STATIC_FOLDERS = ("route", "terrain", "evidence", "replay")  # Never "live".
_FOLDER = re.compile(r"^[A-Za-z0-9._-]+/[A-Za-z0-9._-]+$")
_HEADERS = {"Content-Type": "application/json", "Cache-Control": "no-store"}

log = logging.getLogger("winterway.api")


class _Container:
    """What one warm Lambda container keeps between requests."""

    def __init__(self):
        self.root: Path | None = None
        self.active_sha: str | None = None
        self.store: IngestionStore | None = None


_container = _Container()


def reset_container() -> None:
    """Forget the warm state, as a cold start would. For tests."""
    global _container
    _container = _Container()


def lambda_handler(event, context) -> dict:
    return respond(event, context)


def respond(
    event: object,
    context: object = None,
    *,
    environ: Mapping[str, str] = os.environ,
    store: IngestionStore | None = None,
    now: datetime | None = None,
) -> dict:
    """The handler with injectable dependencies, for tests. Never raises."""
    logging.getLogger("winterway").setLevel(environ.get("WW_LOG_LEVEL", "INFO").upper())
    request_id = _request_id(event, context)
    headers = dict(_HEADERS) | cors_headers(event, environ)
    try:
        method, path = _method_and_path(event)
        if method == "OPTIONS":  # CORS preflight. Answered here; HTTP API CORS should stay off (Task 4).
            return _proxy(204, headers | {"X-Correlation-Id": request_id}, None)
        body = _body(event)
        if body is None:
            status, reply = 400, {"code": "VALIDATION_ERROR", "message": "The request body is not valid.",
                                  "field": None, "allowed_values": None, "correlation_id": f"err-{uuid.uuid4().hex}"}
        else:
            root = prepare_data(environ, store)
            query = event.get("queryStringParameters") or {}
            status, reply = handle(method, path, query if isinstance(query, Mapping) else {}, body, root, now=now)
    except Exception as error:  # Anything unexpected in the adapter itself: same safe shape as handle()'s 500.
        # The type only: an exception's text could carry AWS or request details.
        log.error(json.dumps({"event": "adapter_error", "request_id": request_id, "error": type(error).__name__}))
        status, reply = 500, {"message": "Something went wrong. Try again later.",
                              "correlation_id": f"err-{uuid.uuid4().hex}"}
    correlation = reply.get("correlation_id") or request_id
    log.info(json.dumps({"event": "request", "request_id": request_id, "correlation_id": correlation,
                         "status": status, "path": _safe_path(event)}, sort_keys=True))
    return _proxy(status, headers | {"X-Correlation-Id": correlation}, reply)


# --- Data bundle ------------------------------------------------------------------


def prepare_data(environ: Mapping[str, str], store: IngestionStore | None = None) -> Path:
    """The data folder for handle(), with the active live snapshot in place (or absent)."""
    state = _container
    if state.root is None:
        state.root = _copy_static(Path(environ.get("WW_STATIC_DATA", DEFAULT_STATIC_DATA)),
                                  Path(environ.get("WW_CACHE_DIR", DEFAULT_CACHE_DIR)) / "data")
    live = state.root / "live"
    live.mkdir(parents=True, exist_ok=True)

    try:
        store = store or state.store or S3DynamoStore.from_environment(environ)
        state.store = store
        pointer = store.read_pointer()
        if pointer is None:
            return _withdraw(state, "NO_ACTIVE_SNAPSHOT")
        if pointer.model_id != CONFIG["live"]["model"] or not _FOLDER.match(pointer.folder):
            return _withdraw(state, "POINTER_NOT_LIVE")
        if pointer.manifest_sha256 == state.active_sha and (live / "current.json").is_file():
            return state.root  # Warm and unchanged: no S3 call.
        _install(store, pointer, live)
    except StoreError as error:
        return _withdraw(state, error.code)
    except ValueError:  # WW_BUCKET or WW_TABLE missing.
        return _withdraw(state, "CONFIG_INVALID")

    _write_atomically(live / "current.json", json.dumps(pointer.as_current_json(), indent=2).encode() + b"\n")
    state.active_sha = pointer.manifest_sha256
    _prune(live, keep=pointer.folder)
    log.info(json.dumps({"event": "snapshot_activated", "snapshot_id": pointer.snapshot_id,
                         "slot_id": pointer.slot_id, "correlation_id": pointer.correlation_id}))
    return state.root


def _copy_static(source: Path, target: Path) -> Path:
    target.mkdir(parents=True, exist_ok=True)
    for name in STATIC_FOLDERS:
        if (source / name).is_dir():  # Missing ones give the existing 503 codes on use.
            shutil.copytree(source / name, target / name, dirs_exist_ok=True)
    return target


def _install(store: IngestionStore, pointer: Pointer, live: Path) -> None:
    """Download the pointer's objects and check them before anything points at them."""
    folder = live / pointer.folder
    payload_key, manifest_key = object_keys(pointer.folder)
    manifest = store.get_object(manifest_key)
    payload = store.get_object(payload_key)
    if manifest is None or payload is None:
        raise StoreError("SNAPSHOT_MISSING")
    if hashlib.sha256(manifest).hexdigest() != pointer.manifest_sha256:
        raise StoreError("SNAPSHOT_CORRUPT")
    try:
        if hashlib.sha256(payload).hexdigest() != json.loads(manifest)["payload_sha256"]:
            raise StoreError("SNAPSHOT_CORRUPT")
    except (ValueError, KeyError, TypeError):
        raise StoreError("SNAPSHOT_CORRUPT") from None
    folder.mkdir(parents=True, exist_ok=True)
    _write_atomically(folder / "payload.json", payload)
    _write_atomically(folder / "manifest.json", manifest)


def _withdraw(state: _Container, code: str) -> Path:
    """No usable live snapshot: remove the pointer file so LIVE answers 503, replay still works."""
    (state.root / "live" / "current.json").unlink(missing_ok=True)
    state.active_sha = None
    log.warning(json.dumps({"event": "live_snapshot_unavailable", "code": code}))
    return state.root


def _prune(live: Path, keep: str) -> None:
    """Keep /tmp small: only the active snapshot stays cached."""
    for snapshot in live.iterdir():
        if not snapshot.is_dir():
            continue
        for fetched in snapshot.iterdir():
            if f"{snapshot.name}/{fetched.name}" != keep:
                shutil.rmtree(fetched, ignore_errors=True)
        if not any(snapshot.iterdir()):
            snapshot.rmdir()


def _write_atomically(path: Path, data: bytes) -> None:
    temporary = path.with_name(f".{path.name}.{uuid.uuid4().hex}.tmp")
    temporary.write_bytes(data)
    os.replace(temporary, path)


# --- HTTP API v2 event ----------------------------------------------------------------


def cors_headers(event: object, environ: Mapping[str, str]) -> dict:
    """Allow only listed origins, echoed exactly. CORS is a browser control, not security (PRD 10.3)."""
    allowed = {o.strip() for o in environ.get("WW_ALLOWED_ORIGINS", "").split(",") if o.strip()}
    origin = _header(event, "origin")
    if not origin or origin not in allowed:
        return {}
    return {
        "Access-Control-Allow-Origin": origin,
        "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
        "Access-Control-Allow-Headers": "Content-Type",
        "Access-Control-Expose-Headers": "X-Correlation-Id",
        "Access-Control-Max-Age": "600",
        "Vary": "Origin",
    }


def _method_and_path(event: object) -> tuple[str, str]:
    http = event["requestContext"]["http"]
    path = event.get("rawPath") or http["path"]
    stage = event["requestContext"].get("stage")
    if stage and stage != "$default" and path.startswith(f"/{stage}/"):
        path = path[len(stage) + 1:]  # A named stage prefixes the path; the routes do not include it.
    return str(http["method"]).upper(), path


def _body(event: Mapping) -> bytes | None:
    """The raw request body as bytes, or None if it cannot be decoded."""
    body = event.get("body")
    if body is None:
        return b""
    if not isinstance(body, str):
        return None
    if event.get("isBase64Encoded"):
        if len(body) > 2 * MAX_BODY_BYTES:
            return b"x" * (MAX_BODY_BYTES + 1)  # Let handle() refuse it as too large.
        try:
            return base64.b64decode(body, validate=True)
        except (binascii.Error, ValueError):
            return None
    return body.encode("utf-8", errors="surrogatepass")


def _header(event: object, name: str) -> str | None:
    headers = event.get("headers") if isinstance(event, Mapping) else None
    if not isinstance(headers, Mapping):
        return None
    for key, value in headers.items():  # HTTP API lower-cases names; be tolerant anyway.
        if isinstance(key, str) and key.lower() == name:
            return value if isinstance(value, str) else None
    return None


def _request_id(event: object, context: object) -> str:
    found = getattr(context, "aws_request_id", None)
    if not found and isinstance(event, Mapping):
        found = (event.get("requestContext") or {}).get("requestId")
    return f"req-{found}" if found else f"req-{uuid.uuid4().hex}"


def _safe_path(event: object) -> str | None:
    """Only the two known routes are logged by name; anything else is not echoed into logs."""
    try:
        path = _method_and_path(event)[1]
    except (KeyError, TypeError, AttributeError):
        return None
    return path if path in ("/v1/context", "/v1/assess") else "other"


def _proxy(status: int, headers: dict, reply: dict | None) -> dict:
    return {
        "statusCode": status,
        "headers": headers,
        "body": "" if reply is None else json.dumps(reply, ensure_ascii=False, allow_nan=False),
        "isBase64Encoded": False,
    }
