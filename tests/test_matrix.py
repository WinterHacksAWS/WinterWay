"""A01, T14 (PRD 8.7): every cell of the grid is the trip that POST /v1/assess gives, on the stored road and on others.

The weather is the stored January 2026 reanalysis through the private path, the stored live forecast, and the tiny
MADE-UP area's invented forecast.
"""

from dataclasses import replace
from datetime import date, datetime, timedelta

import pytest

from backend.api.boundary import matrix
from backend.api.context import load_context, packaged_rules
from backend.api.contract import validator
from backend.domain.assess import assess
from backend.domain.matrix import DEPARTURES, STAYS_MIN, day_matrix
from backend.domain.models import TripInputs
from backend.domain.timing import local_to_utc
from backend.domain.trip import Evaluator
from tests.pilot_cases import ROOT
from tests.test_area_api import AVALON, CEDAR, call, data, gate, planned  # noqa: F401 - fixtures

DATA = ROOT / "data"


@pytest.fixture(scope="module")
def storm():
    return load_context(DATA, "HISTORICAL_REPLAY", packaged_rules()).context


def ask(context, day, origin="SHIMLA", destination="NARKANDA", **extra):
    return {"schema_version": "ww.v1", "context_id": context.context_id, "mode": context.mode, "date_local": day,
            "origin_waypoint_id": origin, "destination_waypoint_id": destination, "vehicle_class": "UNSPECIFIED", **extra}


@pytest.mark.parametrize("day", ["2026-01-22", "2026-01-23", "2026-01-24"])
def test_every_cell_is_the_trip_itself(storm, day):
    answer = matrix(ask(storm, day), storm)
    validator("MatrixResponse").validate(answer)
    for cell in answer["cells"]:
        departure = local_to_utc(date.fromisoformat(day), datetime.strptime(cell["departure_time_local"], "%H:%M").time())
        trip = assess(storm, TripInputs("SHIMLA", "NARKANDA", departure, cell["stay_minutes"], None, "UNSPECIFIED"))
        for field in ("status", "complete", "home_arrival_utc", "distance_by_tier_m"):
            assert cell[field] == trip[field], field
        for field, leg in (("outbound_level", "outbound"), ("return_level", "return")):
            tiers = {t["exposure_tier"] for t in trip[leg]["traversals"]}
            assert cell[field] == next(t for t in ("HIGH", "UNKNOWN", "ELEVATED", "MODERATE", "LOW") if t in tiers)
        assert cell["main_range"] is None if cell["level"] == "LOW" else cell["main_range"] in trip["contiguous_ranges"]


def test_the_january_storm_is_high_and_the_days_around_it_are_not(storm):
    levels = {day: {c["level"] for c in matrix(ask(storm, f"2026-01-{day}"), storm)["cells"]} for day in (22, 23, 24)}
    assert levels == {22: {"MODERATE", "LOW"}, 23: {"HIGH"}, 24: {"MODERATE", "LOW"}}


def test_at_most_15_legs_are_worked_out_for_24_trips(storm):
    evaluator = Evaluator(storm, "SHIMLA", "NARKANDA", "UNSPECIFIED")
    assert len(day_matrix(storm, evaluator, date(2026, 1, 23))) == len(DEPARTURES) * len(STAYS_MIN) == 24
    assert evaluator.legs_computed <= 15


def test_past_and_uncovered_departures_have_no_level(storm):
    live = load_context(DATA, "LIVE", packaged_rules()).context
    live = replace(live, evaluated_at=live.forecast_fetched + timedelta(minutes=30))
    today = matrix(ask(live, "2026-12-20"), live)["cells"]
    assert {c["unavailable"] for c in today} == {"PAST"} and {c["level"] for c in today} == {None}
    later = matrix(ask(live, "2026-12-30"), live)["cells"]
    assert {c["unavailable"] for c in later} == {"OUTSIDE_FORECAST"} and {c["status"] for c in later} == {None}
    # A trip that starts inside the forecast and ends after it has no data, and is never called low.
    end = (live.coverage_end + timedelta(hours=5, minutes=30)).date().isoformat()
    last = [c for c in matrix(ask(live, end), live)["cells"] if c["level"] is not None]
    assert any(c["level"] == "UNKNOWN" for c in last)


def test_the_grid_works_on_a_road_found_between_two_places(data, gate):  # noqa: F811
    _, option, ctx, _ = planned(data, AVALON, CEDAR)
    ends = sorted(ctx["waypoints"], key=lambda w: w["chainage_m"])
    body = {"schema_version": "ww.v1", "context_id": ctx["context_id"], "mode": "LIVE", "date_local": "2026-12-19",
            "origin_waypoint_id": ends[0]["waypoint_id"], "destination_waypoint_id": ends[-1]["waypoint_id"],
            "vehicle_class": "UNSPECIFIED", "route_key": option["route_key"]}
    status, answer = call(data, "POST", "/v1/matrix", body)
    assert status == 200, answer
    validator("MatrixResponse").validate(answer)
    assert ctx["capabilities"]["matrix"] is True and any(c["level"] for c in answer["cells"])
    status, refused = call(data, "POST", "/v1/matrix", body | {"context_id": "ctx_old"})
    assert (status, refused["code"]) == (409, "CONTEXT_CHANGED")
    status, refused = call(data, "POST", "/v1/matrix", body | {"date_local": "tomorrow"})
    assert (status, refused["code"]) == (400, "VALIDATION_ERROR")
