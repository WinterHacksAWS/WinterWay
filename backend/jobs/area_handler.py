"""AreaForecastFn Lambda entry point: `backend.jobs.area_handler.lambda_handler` (E6, AP-14).

A thin adapter, like `backend/jobs/handler.py` (which is not changed): it reads configuration, loads the
bundled area, builds the store with the area's own items and calls `backend.jobs.area_ingest.area_ingest`.

Event, from its own EventBridge schedule (off until the owner switches it on, `AreaScheduleState`):

    {"scheduled_time": "<aws.scheduler.scheduled-time>"}

Environment:

    WW_BUCKET            S3 bucket (required); the area's objects go under areas/
    WW_TABLE             DynamoDB table (required); items AREA#<area>#POINTER and AREA#<area>#ATTEMPT
    WW_STATIC_DATA       folder holding the bundled data/areas (default /var/task/data)
    WW_FETCH_ATTEMPTS    calls per provider address, 1-5 (default 3)
    WW_LOG_LEVEL         level of the "winterway" loggers (default INFO)

Never raises for an expected failure: it returns outcome FAILED with a safe code. The scheduler does not
retry; the next slot recovers.
"""

import json
import logging
import os
import uuid
from collections.abc import Callable, Mapping
from datetime import datetime
from pathlib import Path

from backend.io.area_asset import current_area, load_settings
from backend.io.aws_store import S3DynamoStore
from backend.io.store import IngestionStore
from backend.jobs import area_ingest as job
from backend.jobs.handler import DEFAULT_STATIC_DATA, MAX_ATTEMPTS, scheduled_time
from backend.jobs.ingest import DEFAULT_ATTEMPTS, FAILED, Fetch

log = logging.getLogger("winterway.area_ingest")
_areas: dict[str, object] = {}  # Per container: the bundled area never changes within a deployment.


def lambda_handler(event, context) -> dict:
    return run(event, context)


def run(
    event: object,
    context: object = None,
    *,
    environ: Mapping[str, str] = os.environ,
    store: IngestionStore | None = None,
    fetch: Fetch | None = None,
    now: Callable[[], datetime] | None = None,
    sleep: Callable[[float], None] | None = None,
) -> dict:
    """The handler with its dependencies injectable, for tests. Returns a JSON-safe dict."""
    logging.getLogger("winterway").setLevel(environ.get("WW_LOG_LEVEL", "INFO").upper())
    invocation_id = str(getattr(context, "aws_request_id", "") or uuid.uuid4().hex)

    def refused(code: str) -> dict:
        log.warning(json.dumps({"event": "invocation_refused", "invocation_id": invocation_id, "error_code": code}))
        return {"outcome": FAILED, "slot_id": None, "invocation_id": invocation_id, "correlation_id": None,
                "snapshot_id": None, "error_code": code, "provider_calls": 0}

    scheduled = scheduled_time(event)
    if scheduled is None:
        return refused("INVALID_EVENT")
    try:
        settings = load_settings()
        area = bundled_area(Path(environ.get("WW_STATIC_DATA", DEFAULT_STATIC_DATA)), tuple(settings["road"]["classes"]))
    except Exception:  # A missing or damaged bundled area: nothing can be requested.
        return refused("AREA_UNAVAILABLE")
    try:
        attempts = int(environ.get("WW_FETCH_ATTEMPTS", DEFAULT_ATTEMPTS))
        if not 1 <= attempts <= MAX_ATTEMPTS:
            raise ValueError
        store = store or S3DynamoStore.for_area(area.area_id, environ)
    except ValueError:
        return refused("CONFIG_INVALID")
    options = {"fetch": fetch or job.http_fetch, "invocation_id": invocation_id, "attempts": attempts}
    options |= {name: value for name, value in (("now", now), ("sleep", sleep)) if value is not None}
    result = job.area_ingest(store, area, settings, scheduled=scheduled, **options)
    return {
        "outcome": result.outcome,
        "slot_id": result.slot_id,
        "invocation_id": result.invocation_id,
        "correlation_id": result.correlation_id,
        "snapshot_id": result.snapshot_id,
        "error_code": result.error_code,
        "provider_calls": result.provider_calls,
    }


def bundled_area(static_data: Path, classes: tuple[str, ...]):
    key = str(static_data)
    if key not in _areas:
        _areas[key] = current_area(static_data / "areas", classes)
    return _areas[key]
