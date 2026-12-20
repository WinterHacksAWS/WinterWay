"""The HTTP operations, without a web framework (PRD 11.1).

The local FastAPI app and the future Lambda handler both call `handle`, so both
give the same answers. Served with PUBLIC, the release gate always applies.
"""

import json
import logging
import traceback
import uuid
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from .alerts import alerts_public
from .area_context import light_capability, load_area_public, routes_public
from .boundary import ApiError, assess_public, matrix_public, parse_errors
from .context import Loaded, load_public
from .contract import validator

MAX_BODY_BYTES = 16 * 1024  # A real request is under 1 KB.
# E6 adds POST /v1/context (a route key in) and POST /v1/routes (two positions in). POST, so that chosen
# places never appear in a web address or an access log.
ROUTES = {"/v1/context": ("GET", "POST"), "/v1/assess": ("POST",), "/v1/routes": ("POST",),
          "/v1/matrix": ("POST",), "/v1/alerts": ("POST",)}
log = logging.getLogger("winterway.api")


@dataclass(frozen=True)
class Service:
    """How a context is loaded and a trip assessed."""

    load: Callable[..., Loaded]  # (data, mode, preset)
    assess: Callable[..., dict]  # (request, context, now)
    load_area: Callable[..., Loaded] | None = None  # (data, mode, route_key); None: no other roads
    routes: Callable[..., dict] | None = None  # (data, request)
    capability: Callable[..., dict | None] | None = None  # (data): capabilities.any_route, or None
    matrix: Callable[..., dict] = matrix_public  # (request, context, now)
    alerts: Callable[..., dict] = alerts_public  # (request, load, now)


PUBLIC = Service(load_public, assess_public, load_area_public, routes_public, light_capability)


def _no_area() -> ApiError:
    return ApiError(503, "AREA_UNAVAILABLE", "Other roads aren't available right now. Shimla–Narkanda still works.")


def handle(
    method: str, path: str, query: Mapping[str, str], body: bytes, data: Path,
    service: Service = PUBLIC, now: datetime | None = None,
) -> tuple[int, dict]:
    """Answer one request with a status and a JSON body. Never raises."""
    if path not in ROUTES:
        return _outside_contract(404, "Not found.")
    if method not in ROUTES[path]:
        return _outside_contract(405, f"Use {' or '.join(ROUTES[path])}.")
    try:
        if path == "/v1/context" and method == "GET":
            reply = service.load(data, query.get("mode"), query.get("replay_preset_id")).response
            area = service.capability(data) if service.capability else None
            if area is not None:
                reply = {**reply, "capabilities": {**reply["capabilities"], "any_route": area}}
            return 200, reply
        request = _parse(body)
        if path == "/v1/routes":
            if service.routes is None:
                raise _no_area()
            return 200, service.routes(data, request)
        if path == "/v1/context":
            parse_errors(request, validator("AreaContextRequest"))
            if service.load_area is None:
                raise _no_area()
            return 200, service.load_area(data, request["mode"], request["route_key"]).response
        if path == "/v1/alerts":
            def load(r: dict) -> Loaded:
                if r.get("route_key") is None:
                    return service.load(data, "LIVE", None)
                if service.load_area is None:
                    raise _no_area()
                return service.load_area(data, "LIVE", r["route_key"])

            return 200, service.alerts(request, load, now)
        if request.get("route_key") is not None:
            parse_errors(request, validator("MatrixRequest" if path == "/v1/matrix" else "AssessRequest"))
            if service.load_area is None:
                raise _no_area()
            loaded = service.load_area(data, request["mode"], request["route_key"])
        else:
            loaded = service.load(data, request.get("mode"), request.get("replay_preset_id"))
        if path == "/v1/matrix":
            return 200, service.matrix(request, loaded.context, now)
        reply = service.assess(request, loaded.context, now)
        _log_missing_traces(reply)
        return 200, reply
    except ApiError as error:
        # No request data in the log, only what matches it to the client's copy.
        log.warning("%s %s %s", error.status, error.body["code"], error.body["correlation_id"])
        return error.status, error.body
    except Exception as error:
        status, reply = _outside_contract(500, "Something went wrong. Try again later.")
        # The type and where it happened, never the error's own text: it could hold a chosen position (AT-19).
        where = "".join(traceback.format_tb(error.__traceback__))
        log.error("unexpected error %s %s\n%s", reply["correlation_id"], type(error).__name__, where)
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
