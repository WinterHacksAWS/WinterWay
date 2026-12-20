"""The API on this computer only: python -m scripts.local_api [--public] [--port 8000]

By default this is a preview for building the frontend. It serves the stored
LIVE data without the public release gate, and only to this computer: it
listens on 127.0.0.1 and refuses any other client or host name. It is not in the
shipped package, and it opens no gate. With --public it answers exactly as the
public API would, gate included.

Needs the `dev` extra. Makes no network calls.
"""

import argparse
from dataclasses import replace
from datetime import UTC, datetime
from functools import partial
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from backend.api.area_context import light_capability, load_area_public, routes_public
from backend.api.boundary import PUBLIC_MODES, ApiError, parse_request
from backend.api.context import Loaded, load_context, load_public, packaged_rules
from backend.api.contract import validator
from backend.api.handler import MAX_BODY_BYTES, PUBLIC, Service, handle
from backend.domain.assess import assess
from backend.domain.models import Context
from scripts.common import ROOT

LOCAL = {"127.0.0.1", "::1", "localhost"}
DEV_ORIGINS = ["http://localhost:5173", "http://127.0.0.1:5173"]  # Vite's default port.


def _preview_load(data: Path, mode: str, preset: str | None = None) -> Loaded:
    if mode not in PUBLIC_MODES:
        raise ApiError(400, "VALIDATION_ERROR", "Unsupported mode.", "mode", PUBLIC_MODES)
    if mode != "LIVE":  # An unaccepted replay is never served, not even here (E2).
        return load_public(data, mode, preset)
    rules = packaged_rules()
    if not rules.publishable:
        raise ApiError(503, "RULES_NOT_PUBLISHABLE", "No approved exposure rules are available.")
    return load_context(data, mode, rules, preset)


def _preview_assess(request: object, context: Context, now: datetime | None = None) -> dict:
    if context.mode == "LIVE":
        context = replace(context, evaluated_at=now or datetime.now(UTC))
    return assess(context, parse_request(request, context, validator("AssessRequest")))


# Trips on other roads (E6) are previewed without the any-route gate, as the stored road is without the
# exposure gate. The gate in config/release_gates.json stays closed; the public service still checks it.
PREVIEW = Service(
    _preview_load, _preview_assess, partial(load_area_public, gated=False), partial(routes_public, gated=False),
    partial(light_capability, gated=False),
)


def create_app(data: Path = ROOT / "data", preview: bool = False, clock=lambda: datetime.now(UTC)) -> FastAPI:
    app = FastAPI(title="WinterWay local API", openapi_url=None)  # The contract is contracts/ww.v1.schema.json.
    service = PREVIEW if preview else PUBLIC

    @app.api_route("/{path:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE", "HEAD"])
    async def serve(request: Request) -> JSONResponse:
        # The host name is checked too, so a tunnel or a rebound domain is refused.
        if preview and not (request.client and request.client.host in LOCAL and request.url.hostname in LOCAL):
            return JSONResponse({"message": "This preview answers only to this computer."}, 403)
        body = b""
        async for chunk in request.stream():
            body += chunk
            if len(body) > MAX_BODY_BYTES:
                break  # Enough for the handler to refuse it.
        status, reply = await run_in_threadpool(
            handle, request.method, request.url.path, request.query_params, body, data, service, clock(),
        )
        return JSONResponse(reply, status, {"Cache-Control": "no-store"})

    if preview:
        app.add_middleware(
            CORSMiddleware, allow_origins=DEV_ORIGINS, allow_methods=["GET", "POST"], allow_headers=["Content-Type"],
        )
    return app


def main() -> None:
    import uvicorn

    parser = argparse.ArgumentParser(description="Serve the WinterWay API on this computer.")
    parser.add_argument("--public", action="store_true", help="answer exactly as the public API would, gate included")
    parser.add_argument("--port", type=int, default=8000)
    options = parser.parse_args()
    # Proxy headers are ignored, so a client cannot claim to be this computer.
    uvicorn.run(create_app(preview=not options.public), host="127.0.0.1", port=options.port, proxy_headers=False)


if __name__ == "__main__":
    main()
