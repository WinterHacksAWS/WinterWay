"""CoreApiFn Lambda entry point: `backend.api.lambda_entry.lambda_handler`.

Translates an API Gateway HTTP API (payload format 2.0) event into the existing
`backend.api.handler.handle()` call and its answer back into a Lambda proxy
response. Every request goes through the same public path as the local API,
release gate included. No calculation happens here.

It adds one thing to that answer: in a successful LIVE context, the
`live_pipeline_health` block is replaced by the pipeline's real status
(`backend.jobs.ingest.live_health`, PRD 10.2), read from the same store. No
other field changes, `context_id` included. If the status cannot be read, does
not fit the contract or names another snapshot than the reply, the UNAVAILABLE
block stays and the request still succeeds.
Replays, assessments and error replies are passed through as they are.

A successful reply is gzipped when the request's Accept-Encoding allows it (PRD
10.3: an assessment is about 223 KB). The JSON inside is the same; errors and
preflight answers are never compressed.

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

Trips on other roads (E6). The bundled data/areas is linked into the data folder, not copied, so a
cold start for Shimla–Narkanda does no extra work; the area itself is read only by the first request that
needs it (backend/api/area_context.py). The area forecast is fetched only for a request that needs weather
on an area road (POST /v1/context, or POST /v1/assess with a route key), from the area's own pointer
(AREA#<area>#POINTER), checked the same way, into <WW_CACHE_DIR>/data/area-forecasts/<area>/. An area
context reports the area forecast's update status, not the five-point one.

Environment:

    WW_BUCKET, WW_TABLE   as for ingestion (required for LIVE data)
    WW_STATIC_DATA        bundled data folder (default /var/task/data)
    WW_CACHE_DIR          writable cache (default /tmp/winterway)
    WW_ALLOWED_ORIGINS    comma-separated browser origins allowed by CORS (default: none)
    WW_LOG_LEVEL          default INFO
"""

import base64
import binascii
import gzip
import hashlib
import json
import logging
import os
import re
import shutil
import uuid
from collections.abc import Mapping
from datetime import UTC, datetime
from pathlib import Path

from backend.io import area_snapshot
from backend.io.aws_store import S3DynamoStore
from backend.io.open_meteo import CONFIG, WeatherError
from backend.io.store import IngestionStore, Pointer, StoreError
from backend.jobs.area_ingest import area_health, read_stored_bytes
from backend.jobs.ingest import live_health, object_keys

from . import gates
from .contract import validator
from .handler import MAX_BODY_BYTES, handle

DEFAULT_STATIC_DATA = "/var/task/data"
DEFAULT_CACHE_DIR = "/tmp/winterway"
STATIC_FOLDERS = ("route", "terrain", "evidence", "replay")  # Never "live".
LINKED_FOLDERS = ("areas",)  # Read-only and large: linked, not copied (E6).
_FOLDER = re.compile(r"^[A-Za-z0-9._-]+/[A-Za-z0-9._-]+$")
_AREA_FOLDER = re.compile(r"^[A-Za-z0-9._-]+/[A-Za-z0-9._-]+/[A-Za-z0-9._-]+$")
LOGGED_PATHS = ("/v1/context", "/v1/assess", "/v1/routes", "/v1/matrix", "/v1/alerts")
_HEADERS = {"Content-Type": "application/json", "Cache-Control": "no-store"}
_HEALTH = validator("LivePipelineHealth")
MIN_GZIP_BYTES = 1024  # Smaller replies fit in one packet; compressing them gains nothing.

log = logging.getLogger("winterway.api")


class _Container:
    """What one warm Lambda container keeps between requests."""

    def __init__(self):
        self.root: Path | None = None
        self.active_sha: str | None = None
        self.store: IngestionStore | None = None
        self.area_store: IngestionStore | None = None
        self.area_sha: str | None = None
        self.area: tuple[str, str] | None = None  # (area id, area version), from the pinned manifest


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
    area_store: IngestionStore | None = None,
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
            area_weather = _needs_area_weather(method, path, body)
            if area_weather:
                prepare_area_forecast(environ, area_store)
            query = event.get("queryStringParameters") or {}
            status, reply = handle(method, path, query if isinstance(query, Mapping) else {}, body, root, now=now)
            if path == "/v1/context" and status == 200 and reply.get("mode") == "LIVE":
                if area_weather:
                    reply = _with_area_health(reply, now or datetime.now(UTC))
                else:
                    reply = _with_live_health(reply, _container.store, now or datetime.now(UTC))
    except Exception as error:  # Anything unexpected in the adapter itself: same safe shape as handle()'s 500.
        # The type only: an exception's text could carry AWS or request details.
        log.error(json.dumps({"event": "adapter_error", "request_id": request_id, "error": type(error).__name__}))
        status, reply = 500, {"message": "Something went wrong. Try again later.",
                              "correlation_id": f"err-{uuid.uuid4().hex}"}
    correlation = reply.get("correlation_id") or request_id
    log.info(json.dumps({"event": "request", "request_id": request_id, "correlation_id": correlation,
                         "status": status, "path": _safe_path(event)}, sort_keys=True))
    response = _proxy(status, headers | {"X-Correlation-Id": correlation}, reply)
    return _gzipped(response) if status == 200 and _accepts_gzip(event) else response


def _with_live_health(reply: dict, store: IngestionStore, now: datetime) -> dict:
    """The LIVE context with the pipeline's real status, or exactly as it was.

    The status is extra information about a context that is already good, so no
    failure here may fail the request.
    """
    try:
        health = live_health(store, now)
        _HEALTH.validate(health)  # A bad stored value must not reach the client either.
    except Exception as error:  # A code or type only: the text could carry stored values or AWS details.
        code = error.code if isinstance(error, StoreError) else type(error).__name__
        log.warning(json.dumps({"event": "live_health_unavailable", "code": code}))
        return reply
    # The status is a second read. A publish can land between the two (PRD 3.1: one context per view).
    if health["snapshot_id"] != reply.get("snapshot_id"):
        log.warning(json.dumps({"event": "live_health_unavailable", "code": "SNAPSHOT_MISMATCH"}))
        return reply
    return reply | {"live_pipeline_health": health}


def _with_area_health(reply: dict, now: datetime) -> dict:
    """An area context with the area forecast's own update status, or exactly as it was."""
    state = _container
    try:
        health = area_health(state.area_store, now, state.area[1])
        _HEALTH.validate(health)
    except Exception as error:
        code = error.code if isinstance(error, StoreError) else type(error).__name__
        log.warning(json.dumps({"event": "area_health_unavailable", "code": code}))
        return reply
    if health["snapshot_id"] != reply.get("snapshot_id"):
        log.warning(json.dumps({"event": "area_health_unavailable", "code": "SNAPSHOT_MISMATCH"}))
        return reply
    return reply | {"live_pipeline_health": health}


def _needs_area_weather(method: str, path: str, body: bytes) -> bool:
    """Whether this request will build an area context. Only those fetch the area forecast, and only with
    the any-route gate open: with it closed the request is refused anyway, so nothing is read (AP-21)."""
    if method != "POST" or path not in ("/v1/context", "/v1/assess", "/v1/matrix", "/v1/alerts"):
        return False
    if not gates.any_route_allowed():
        return False
    if path == "/v1/context":
        return True
    try:
        request = json.loads(body)
    except ValueError:
        return False
    return isinstance(request, dict) and isinstance(request.get("route_key"), str)


def prepare_area_forecast(environ: Mapping[str, str], area_store: IngestionStore | None = None) -> None:
    """The area's published forecast in place, or none. Checked like the five-point one; never raises."""
    state = _container
    try:
        area_id, version = state.area or _pinned_area(state.root)
        state.area = (area_id, version)
    except (OSError, ValueError, KeyError, TypeError):
        log.warning(json.dumps({"event": "area_forecast_unavailable", "code": "AREA_UNAVAILABLE"}))
        return
    root = state.root / area_snapshot.FOLDER / area_id
    root.mkdir(parents=True, exist_ok=True)
    try:
        store = area_store or state.area_store or S3DynamoStore.for_area(area_id, environ)
        state.area_store = store
        pointer = store.read_pointer()
        if pointer is None:
            return _withdraw_area(root, "NO_ACTIVE_SNAPSHOT")
        if (pointer.model_id != CONFIG["live"]["model"] or not isinstance(pointer.folder, str)
                or not _AREA_FOLDER.match(pointer.folder) or not pointer.folder.startswith(f"{version}/")):
            return _withdraw_area(root, "POINTER_NOT_FOR_THIS_AREA")
        if pointer.manifest_sha256 == state.area_sha and (root / "current.json").is_file():
            return None
        raw, manifest, payloads = read_stored_bytes(store, area_id, pointer.folder, pointer.manifest_sha256)
        local = pointer.folder.split("/", 1)[1]  # Without the area version, already checked: keeps paths short
        folder = root / local
        folder.mkdir(parents=True, exist_ok=True)
        for entry, payload in zip(manifest["batches"], payloads):
            _write_atomically(folder / entry["file"], payload)
        _write_atomically(folder / "manifest.json", raw)  # Last, and exactly as stored
    except StoreError as error:
        return _withdraw_area(root, error.code)
    except (WeatherError, ValueError, KeyError, TypeError):
        return _withdraw_area(root, "SNAPSHOT_CORRUPT")
    _write_atomically(root / "current.json", json.dumps(
        {"folder": local, "manifest_sha256": pointer.manifest_sha256}, indent=2).encode() + b"\n")
    state.area_sha = pointer.manifest_sha256
    _prune(root, keep=local)  # Keep /tmp small: only the active area forecast stays.
    log.info(json.dumps({"event": "area_snapshot_activated", "snapshot_id": pointer.snapshot_id, "slot_id": pointer.slot_id}))
    return None


def _pinned_area(root: Path) -> tuple[str, str]:
    pointer = json.loads((root / "areas" / "current.json").read_text(encoding="utf-8"))
    raw = (root / "areas" / pointer["area_version"] / "manifest.json").read_bytes()
    if hashlib.sha256(raw).hexdigest() != pointer["manifest_sha256"]:
        raise ValueError("the bundled area's manifest is not the pinned one")
    manifest = json.loads(raw)
    return manifest["area_id"], manifest["area_version"]


def _withdraw_area(root: Path, code: str) -> None:
    (root / "current.json").unlink(missing_ok=True)
    _container.area_sha = None
    log.warning(json.dumps({"event": "area_forecast_unavailable", "code": code}))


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
        # A stored NULL reads back as None, so check the type before matching it.
        if (pointer.model_id != CONFIG["live"]["model"] or not isinstance(pointer.folder, str)
                or not _FOLDER.match(pointer.folder)):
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
    for name in LINKED_FOLDERS:
        if (source / name).is_dir() and not (target / name).exists():
            try:
                os.symlink(source / name, target / name, target_is_directory=True)
            except OSError:  # Where links are not allowed (some Windows set-ups): a copy, made once.
                shutil.copytree(source / name, target / name)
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
    temporary = path.with_name(f".{path.name}.{uuid.uuid4().hex[:12]}.tmp")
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


def _accepts_gzip(event: object) -> bool:
    """Whether Accept-Encoding allows gzip: named, or covered by `*`, with a weight above zero."""
    weights = {}
    for entry in (_header(event, "accept-encoding") or "").split(","):
        coding, *parameters = (piece.strip().lower() for piece in entry.split(";"))
        weights[coding] = 1.0
        for parameter in parameters:
            name, _, value = parameter.partition("=")
            if name.strip() == "q":
                try:
                    weights[coding] = float(value)
                except ValueError:
                    weights[coding] = 0.0  # Unreadable: send it plain, which every client can read.
    return weights.get("gzip", weights.get("*", 0.0)) > 0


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
    """Only the known routes are logged by name; anything else is not echoed into logs."""
    try:
        path = _method_and_path(event)[1]
    except (KeyError, TypeError, AttributeError):
        return None
    return path if path in LOGGED_PATHS else "other"


def _proxy(status: int, headers: dict, reply: dict | None) -> dict:
    return {
        "statusCode": status,
        "headers": headers,
        "body": "" if reply is None else json.dumps(reply, ensure_ascii=False, allow_nan=False),
        "isBase64Encoded": False,
    }


def _gzipped(response: dict) -> dict:
    """The same reply compressed, if it is big enough to gain. HTTP API sends the decoded bytes."""
    data = response["body"].encode("utf-8")
    if len(data) < MIN_GZIP_BYTES:
        return response
    vary = ", ".join(filter(None, (response["headers"].get("Vary"), "Accept-Encoding")))
    return response | {
        "headers": response["headers"] | {"Content-Encoding": "gzip", "Vary": vary},
        "body": base64.b64encode(gzip.compress(data, compresslevel=6, mtime=0)).decode("ascii"),
        "isBase64Encoded": True,
    }
