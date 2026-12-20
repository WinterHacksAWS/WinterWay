"""The public edge: validate, check the context, then call the shared engine.

This is plain Python so the local API and the Lambda handler can both use it.
"""

import uuid
from dataclasses import replace
from datetime import UTC, date, datetime, time, timedelta

from jsonschema import Draft202012Validator
from jsonschema.exceptions import best_match

from backend.domain.assess import assess
from backend.domain.matrix import day_matrix
from backend.domain.models import ENGINE_VERSION, SCHEMA_VERSION, Context, TripInputs
from backend.domain.timing import local_to_utc
from backend.domain.trip import Evaluator

from .contract import SCHEMA, validator
from .gates import public_not_assessed_allowed

PUBLIC_MODES = tuple(SCHEMA["$defs"]["PublicMode"]["enum"])
_REQUEST = validator("AssessRequest")
_MATRIX = validator("MatrixRequest")
_MAX_MESSAGE = 200


class ApiError(Exception):
    """A refusal with an HTTP status and a contract ErrorResponse body."""

    def __init__(self, status: int, code: str, message: str, field=None, allowed=None):
        super().__init__(message)
        self.status = status
        self.body = {
            "code": code,
            "message": message,
            "field": field,
            "allowed_values": list(allowed) if allowed is not None else None,
            # Lets a logged failure be matched to what the client saw. Carries no request data.
            "correlation_id": f"err-{uuid.uuid4().hex}",
        }


def assess_public(request: object, context: Context, now: datetime | None = None) -> dict:
    """Serve POST /v1/assess for a context the server resolved itself.

    `now` is the server clock, read here on every LIVE request so that a context
    kept between requests cannot keep old notices fresh. Tests may supply it.
    """
    if context.mode == "LIVE":
        context = replace(context, evaluated_at=now or datetime.now(UTC))
    inputs = parse_request(request, context, _REQUEST)
    _check_release(context)
    return assess(context, inputs)


def matrix(request: object, context: Context) -> dict:
    """Serve POST /v1/matrix (A01): one day's grid for a context the server resolved itself."""
    parse_errors(request, _MATRIX)
    origin, destination = _check_choice(request, context)
    if context.exposure_assessment != "ASSESSED":
        raise ApiError(503, "RULES_NOT_PUBLISHABLE", "The grid needs approved exposure rules.")
    evaluator = Evaluator(context, origin, destination, request["vehicle_class"])
    try:
        cells = day_matrix(context, evaluator, date.fromisoformat(request["date_local"]))
    except OverflowError:  # The first or last days of the calendar.
        raise ApiError(400, "VALIDATION_ERROR", "There is no weather data for this day.", "date_local") from None
    return {
        "schema_version": SCHEMA_VERSION, "engine_version": ENGINE_VERSION, "context_id": context.context_id,
        "mode": context.mode, "date_local": request["date_local"], "origin_waypoint_id": origin,
        "destination_waypoint_id": destination, "cells": cells,
    }


def matrix_public(request: object, context: Context, now: datetime | None = None) -> dict:
    if context.mode == "LIVE":
        context = replace(context, evaluated_at=now or datetime.now(UTC))
    _check_release(context)
    return matrix(request, context)


def _check_release(context: Context) -> None:
    """Guards the server's own wiring: a private or draft context stops here even if its mode is mislabelled."""
    if context.mode not in PUBLIC_MODES or not context.ruleset_publishable:
        raise ApiError(503, "RULES_NOT_PUBLISHABLE", "No approved exposure rules are available.")
    if context.exposure_assessment == "EXPOSURE_NOT_ASSESSED" and not public_not_assessed_allowed():
        raise ApiError(503, "RULES_NOT_PUBLISHABLE", "The exposure-not-assessed release is not open to the public yet.")


def parse_errors(request: object, schema: Draft202012Validator) -> None:
    """Refuse a request that does not fit its contract shape, with a short message (AT-20)."""
    try:
        error = best_match(schema.iter_errors(request))
    except ValueError:  # Python refuses to print integers of thousands of digits.
        raise ApiError(400, "VALIDATION_ERROR", "A number in the request is too large.") from None
    if error is not None:
        field = ".".join(str(p) for p in error.absolute_path) or None
        allowed = error.validator_value if error.validator == "enum" else None
        message = error.message
        if len(message) > _MAX_MESSAGE:  # It quotes the input, which may be huge.
            message = message[:_MAX_MESSAGE] + "..."
        raise ApiError(400, "VALIDATION_ERROR", message, field, allowed)


def parse_request(
    request: object, context: Context, schema: Draft202012Validator
) -> TripInputs:
    """Turn a wire request into domain inputs, or raise ApiError."""
    parse_errors(request, schema)
    origin, destination = _check_choice(request, context)

    stay, minimum = request["stay_minutes"], request.get("minimum_stay_minutes")
    if minimum is not None and minimum > stay:
        raise ApiError(
            400, "VALIDATION_ERROR", "Minimum stay cannot exceed the planned stay.",
            "minimum_stay_minutes",
        )

    delay = int(request["selected_delay_min"])
    try:
        departure = local_to_utc(
            date.fromisoformat(request["travel_date_local"]),
            time.fromisoformat(request["departure_time_local"]),
        )
        supported = (
            context.coverage_start
            <= departure + timedelta(minutes=delay)
            <= context.coverage_end
        )
    except OverflowError:  # The first or last days of the calendar.
        supported = False
    if not supported:
        # A later return outside the data is different: it gives a partial result.
        raise ApiError(
            400, "VALIDATION_ERROR", "There is no weather data for this departure.",
            "travel_date_local",
        )
    if context.mode == "LIVE" and context.evaluated_at and departure < context.evaluated_at:
        raise ApiError(  # D10: no allowance, for the planned departure and so for every delay.
            400, "VALIDATION_ERROR", "This departure is already in the past.", "departure_time_local",
        )

    return TripInputs(
        origin=origin,
        destination=destination,
        departure=departure,
        # JSON Schema counts 90.0 as an integer, so normalise it.
        stay_min=int(stay),
        minimum_stay_min=None if minimum is None else int(minimum),
        vehicle_class=request["vehicle_class"],
        selected_delay_min=delay,
    )


def _check_choice(request: dict, context: Context) -> tuple[str, str]:
    """The request is for this context, and between two of its places."""
    preset = request.get("replay_preset_id")
    if request["mode"] == "LIVE" and preset is not None:
        raise ApiError(
            400, "SIMULATION_NOT_ALLOWED", "Replay presets cannot be used in LIVE.",
            "replay_preset_id",
        )
    if (request["context_id"], request["mode"], preset) != (
        context.context_id, context.mode, context.replay_preset_id,
    ):
        raise ApiError(409, "CONTEXT_CHANGED", "Reload the context and assess again.", "context_id")

    origin, destination = request["origin_waypoint_id"], request["destination_waypoint_id"]
    for field, value in (
        ("origin_waypoint_id", origin),
        ("destination_waypoint_id", destination),
    ):
        if value not in context.route.waypoints:
            raise ApiError(
                400, "VALIDATION_ERROR", "Unsupported waypoint.", field, context.route.waypoints
            )
    if origin == destination:
        raise ApiError(
            400, "VALIDATION_ERROR", "Origin and destination must differ.",
            "destination_waypoint_id",
        )

    return origin, destination
