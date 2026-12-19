"""ForecastIngestionFn Lambda entry point: `backend.jobs.handler.lambda_handler`.

A thin adapter. It reads configuration, builds the S3/DynamoDB store, finds the five
weather points, parses the scheduled time and calls `backend.jobs.ingest.ingest`.
All ingestion logic lives in ingest.py.

Event, as the EventBridge Scheduler target input will send it (Task 4):

    {"scheduled_time": "<aws.scheduler.scheduled-time>"}     e.g. "2026-12-19T03:00:00Z"

An EventBridge *rule* event carries the same instant as "time", which is accepted too.
There is no fallback to the clock: the slot must come from the schedule, so a
retried delivery is recognised as the same slot.

Environment:

    WW_BUCKET            S3 bucket for snapshot objects (required)
    WW_TABLE             DynamoDB table for the pointer and status (required)
    WW_STATIC_DATA       folder holding the bundled data/route (default /var/task/data)
    WW_FETCH_ATTEMPTS    calls per provider URL, 1-5 (default 3)
    WW_LOG_LEVEL         level of the "winterway" loggers (default INFO)

Never raises for an expected failure, including bad configuration or a bad
event: it returns a result with outcome FAILED and a safe error_code, and logs
it. The scheduler should therefore not retry (decision in the handoff, §15.3):
the next 3-hourly slot recovers.
"""

import json
import logging
import os
import uuid
from collections.abc import Callable, Mapping
from datetime import UTC, datetime, timedelta
from pathlib import Path

from backend.io.aws_store import S3DynamoStore
from backend.io.store import IngestionStore
from backend.jobs import ingest as job

DEFAULT_STATIC_DATA = "/var/task/data"
MAX_ATTEMPTS = 5

log = logging.getLogger("winterway.ingest")
_points_cache: dict[str, list[dict]] = {}  # Per container: the route never changes within a deployment.


def lambda_handler(event, context) -> dict:
    return run(event, context)


def run(
    event: object,
    context: object = None,
    *,
    environ: Mapping[str, str] = os.environ,
    store: IngestionStore | None = None,
    fetch: job.Fetch | None = None,
    now: Callable[[], datetime] | None = None,
    sleep: Callable[[float], None] | None = None,
) -> dict:
    """The handler with its dependencies injectable, for tests. Returns a JSON-safe dict."""
    logging.getLogger("winterway").setLevel(environ.get("WW_LOG_LEVEL", "INFO").upper())
    invocation_id = str(getattr(context, "aws_request_id", "") or uuid.uuid4().hex)

    def refused(code: str) -> dict:
        log.warning(json.dumps({"event": "invocation_refused", "invocation_id": invocation_id, "error_code": code}))
        return {"outcome": job.FAILED, "slot_id": None, "invocation_id": invocation_id, "correlation_id": None,
                "snapshot_id": None, "error_code": code, "provider_calls": 0}

    scheduled = scheduled_time(event)
    if scheduled is None:
        return refused("INVALID_EVENT")
    try:
        attempts = int(environ.get("WW_FETCH_ATTEMPTS", job.DEFAULT_ATTEMPTS))
        if not 1 <= attempts <= MAX_ATTEMPTS:
            raise ValueError
        store = store or S3DynamoStore.from_environment(environ)
    except ValueError:
        return refused("CONFIG_INVALID")
    try:
        points = weather_points(Path(environ.get("WW_STATIC_DATA", DEFAULT_STATIC_DATA)))
    except Exception:  # A missing or damaged bundled route: nothing can be requested.
        return refused("ROUTE_UNAVAILABLE")

    options = {"fetch": fetch or job.http_fetch, "invocation_id": invocation_id, "attempts": attempts}
    options |= {name: value for name, value in (("now", now), ("sleep", sleep)) if value is not None}
    result = job.ingest(store, points, scheduled=scheduled, **options)
    return {
        "outcome": result.outcome,
        "slot_id": result.slot_id,
        "invocation_id": result.invocation_id,
        "correlation_id": result.correlation_id,
        "snapshot_id": result.snapshot_id,
        "error_code": result.error_code,
        "provider_calls": result.provider_calls,
    }


def scheduled_time(event: object) -> datetime | None:
    """The UTC instant from the event, or None if there is none or it is not UTC."""
    if not isinstance(event, Mapping):
        return None
    text = event.get("scheduled_time", event.get("time"))
    if not isinstance(text, str) or len(text) > 40:
        return None
    try:
        instant = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None
    if instant.utcoffset() != timedelta(0):
        return None  # Naive or offset times would put the run in the wrong slot.
    return instant.astimezone(UTC)


def weather_points(static_data: Path) -> list[dict]:
    """The five points from the bundled, pinned route (handoff §15.1, option a). Cached per container."""
    key = str(static_data)
    if key not in _points_cache:
        points = job.points_from_route(static_data)
        if len(points) != 5:
            raise ValueError("the route must map exactly five weather points")
        _points_cache[key] = points
    return _points_cache[key]
