"""The HTTP operations, without a web framework (PRD 11.1).

The local FastAPI app and the future Lambda handler both call `handle`, so both
give the same answers. Served with PUBLIC, the release gate always applies.
"""

import json
import logging
import uuid
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from .boundary import ApiError, assess_public
from .context import Loaded, load_public

MAX_BODY_BYTES = 16 * 1024  # A real request is under 1 KB.
ROUTES = {"/v1/context": "GET", "/v1/assess": "POST"}
log = logging.getLogger("winterway.api")


@dataclass(frozen=True)
class Service:
    """How a context is loaded and a trip assessed."""

    load: Callable[..., Loaded]  # (data, mode, preset)
    assess: Callable[..., dict]  # (request, context, now)


PUBLIC = Service(load_public, assess_public)


def handle(
    method: str, path: str, query: Mapping[str, str], body: bytes, data: Path,
    service: Service = PUBLIC, now: datetime | None = None,
) -> tuple[int, dict]:
    """Answer one request with a status and a JSON body. Never raises."""
    if path not in ROUTES:
        return _outside_contract(404, "Not found.")
    if method != ROUTES[path]:
        return _outside_contract(405, f"Use {ROUTES[path]}.")
    try:
        if path == "/v1/context":
            return 200, service.load(data, query.get("mode"), query.get("replay_preset_id")).response
        request = _parse(body)
        loaded = service.load(data, request.get("mode"), request.get("replay_preset_id"))
        reply = service.assess(request, loaded.context, now)
        _log_missing_traces(reply)
        return 200, reply
    except ApiError as error:
        # No request data in the log, only what matches it to the client's copy.
        log.warning("%s %s %s", error.status, error.body["code"], error.body["correlation_id"])
        return error.status, error.body
    except Exception:
        status, reply = _outside_contract(500, "Something went wrong. Try again later.")
        log.exception("unexpected error %s", reply["correlation_id"])
        return status, reply


def _log_missing_traces(reply: dict) -> None:
    """PRD 11.3: a traversal without its trace is logged. The supported status is still served."""
    known = {trace["trace_id"] for trace in reply["traces"]}
    legs = (reply["outbound"], reply["return"])
    missing = sorted({t["trace_id"] for leg in legs for t in leg["traversals"]} - known)
    if missing:
        log.error("decision trace unavailable for plan %s: %d missing, first %s", reply["plan_id"], len(missing), missing[0])


def _parse(body: bytes) -> dict:
    if len(body) > MAX_BODY_BYTES:
        raise ApiError(400, "VALIDATION_ERROR", "The request is too large.")
    try:
        request = json.loads(body)
    except (ValueError, RecursionError):  # ValueError covers bad JSON, bad UTF-8 and huge integers.
        raise ApiError(400, "VALIDATION_ERROR", "The request is not valid JSON.") from None
    if not isinstance(request, dict):
        raise ApiError(400, "VALIDATION_ERROR", "The request must be a JSON object.")
    return request


def _outside_contract(status: int, message: str) -> tuple[int, dict]:
    """ww.v1 has no error code for these, so none is claimed."""
    return status, {"message": message, "correlation_id": f"err-{uuid.uuid4().hex}"}
