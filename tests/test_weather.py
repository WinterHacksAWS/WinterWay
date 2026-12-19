"""Weather time rules, provider validation and the stored replay (T03, T04, T17)."""

import json
import shutil
from datetime import UTC, date, datetime, timedelta
from urllib.parse import parse_qs, urlsplit

import pytest

from backend.domain.assess import assess
from backend.domain.models import Exposure, Tier, TripInputs
from backend.domain.timing import IST, local_to_utc
from backend.domain.weather import PointWeather, hours_in_local_day
from backend.io.open_meteo import (
    CONFIG,
    WeatherError,
    coverage,
    normalise,
    request_url,
    series,
    snapshot_id,
    unsupported_optional,
)
from backend.io.replay import load_replay
from backend.io.route_asset import current_route, load_mapping
from scripts.common import ROOT, ROUTES
from tests.fixtures.two_segment import context

HOUR = timedelta(hours=1)
REPLAYS = ROOT / "data" / "replay"
FOLDER = REPLAYS / json.loads((REPLAYS / "current.json").read_text())["replay_id"]
MANIFEST, SNAPSHOT = load_replay(FOLDER)


def utc(hour, minute=0, day=1):
    return datetime(2026, 1, day, hour, minute, tzinfo=UTC)


def point(**columns):
    """Six hours from 02:00 UTC on 1 January."""
    times = [utc(h) for h in range(2, 8)]
    defaults = {"temperature_2m": [4, 3, 2, 1, -3, -4], "dew_point_2m": [0, 0, 0, -1, -5, -6],
                "precipitation": [0, 0, 0.5, 1, 2, 4]}
    return PointWeather("P", times, {**defaults, **columns})


# --- Reading at a passage time (PRD 6.2) ------------------------------------


def test_prd_half_hour_example():
    """10:45 IST is 05:15 UTC, between source hours labelled 10:30 and 11:30 IST."""
    passage = local_to_utc(date(2026, 1, 1), datetime.min.replace(hour=10, minute=45).time())
    assert passage == utc(5, 15)
    air = point().instant("temperature_2m", passage)
    assert air.value == pytest.approx(1 + (-3 - 1) * 0.25)
    assert (air.start, air.end) == (utc(5), utc(6))
    rain = point().hour_total("precipitation", passage)
    assert (rain.value, rain.start, rain.end) == (2, utc(5), utc(6))


def test_passage_exactly_on_the_source_hour():
    """10:30 IST uses the total ending 05:00 UTC, not the next one."""
    assert point().instant("temperature_2m", utc(5)).value == 1
    rain = point().hour_total("precipitation", utc(5))
    assert (rain.value, rain.start, rain.end) == (1, utc(4), utc(5))


def test_totals_are_never_interpolated():
    values = {point().hour_total("precipitation", utc(5, m)).value for m in (1, 20, 59)}
    assert values == {2}


def test_a_missing_hour_is_never_bridged():
    gap = point(temperature_2m=[4, 3, None, 1, -3, -4])
    for moment in (utc(3, 30), utc(4), utc(4, 30)):
        reading = gap.instant("temperature_2m", moment)
        assert (reading.value, reading.absence) == (None, "MISSING_HOUR")
    assert gap.instant("temperature_2m", utc(5, 30)).value == -1


@pytest.mark.parametrize("moment", [utc(1, 59), utc(7, 1), utc(5, day=2)])
def test_instants_outside_the_data_are_missing_not_wrapped(moment):
    assert point().instant("temperature_2m", moment).absence == "OUTSIDE_DATA_COVERAGE"


def test_totals_start_an_hour_before_the_first_label():
    """The total labelled 02:00 covers 01:00 to 02:00."""
    assert point().hour_total("precipitation", utc(1, 1)).value == 0
    for moment in (utc(1), utc(7, 1), utc(5, day=2)):
        assert point().hour_total("precipitation", moment).absence == "OUTSIDE_DATA_COVERAGE"


def test_depression_and_trend():
    assert point().dew_point_depression(utc(5, 30)).value == pytest.approx(-1 - -3)
    trend = point().temperature_trend(utc(6))
    assert (trend.value, trend.start, trend.end) == (-3 - 3, utc(3), utc(6))
    assert point().temperature_trend(utc(4)).absence == "OUTSIDE_DATA_COVERAGE"


def test_a_variable_the_model_lacks_is_named_as_such():
    assert point().hour_total("snowfall", utc(5)).absence == "NOT_PROVIDED_BY_MODEL"


@pytest.mark.parametrize("moment", [utc(5).astimezone(IST), utc(5).replace(tzinfo=None)])
def test_only_utc_instants_can_be_looked_up(moment):
    with pytest.raises(ValueError):
        point().instant("temperature_2m", moment)


def test_ist_day_holds_the_right_source_hours():
    hours = hours_in_local_day([utc(0) + i * HOUR for i in range(72)], date(2026, 1, 2))
    assert (hours[0], hours[-1], len(hours)) == (utc(19, day=1), utc(18, day=2), 24)
    partial = hours_in_local_day([utc(0) + i * HOUR for i in range(72)], date(2026, 1, 1))
    assert len(partial) == 19  # Data starts at 05:30 IST.


# --- Validating the provider's answer (PRD 6.1) -----------------------------

PAYLOAD = json.loads((FOLDER / "payload.json").read_bytes())
POINTS, SOURCE = MANIFEST["points"], CONFIG["replay"]


def edited(edit):
    copy = json.loads(json.dumps(PAYLOAD))
    result = edit(copy)
    return copy if result is None else result


def fill(variable, value, locations=range(5)):
    def edit(payload):
        for i in locations:
            column = payload[i]["hourly"][variable]
            payload[i]["hourly"][variable] = [value] * len(column)

    return edit


@pytest.mark.parametrize(
    "edit, code",
    [
        (lambda p: {"error": True, "reason": "bad model"}, "PROVIDER_ERROR"),
        (lambda p: p[:4], "WRONG_LOCATION_COUNT"),
        (lambda p: p[0], "WRONG_LOCATION_COUNT"),
        (lambda p: [p[1], p[0], *p[2:]], "WRONG_ORDER"),
        (lambda p: p[2].update(utc_offset_seconds=19800), "WRONG_TIMEZONE"),
        (lambda p: p[1]["hourly_units"].update(temperature_2m="°F"), "WRONG_UNITS"),
        (lambda p: p[1]["hourly_units"].update(precipitation="inch"), "WRONG_UNITS"),
        (lambda p: [q["hourly"]["time"].__setitem__(5, q["hourly"]["time"][4]) for q in p] and None, "BAD_TIMES"),
        (lambda p: [q["hourly"].update(time=[t + 1800 for t in q["hourly"]["time"]]) for q in p] and None, "BAD_TIMES"),
        (lambda p: p[3]["hourly"]["time"].pop(), "BAD_TIMES"),
        (lambda p: p[3]["hourly"]["precipitation"].append(0.0), "LENGTH_MISMATCH"),
        (lambda p: p[3]["hourly"]["precipitation"].__setitem__(0, -1), "BAD_VALUE"),
        (lambda p: p[3]["hourly"]["temperature_2m"].__setitem__(0, "cold"), "BAD_VALUE"),
        (lambda p: p[4].update(latitude=28.6, longitude=77.2), "GRID_TOO_FAR"),
        # What ERA5-Land really returned for this corridor: no precipitation at all.
        (fill("precipitation", None), "MISSING_REQUIRED"),
        (fill("dew_point_2m", None, [2]), "MISSING_REQUIRED"),
    ],
)
def test_bad_batches_are_rejected(edit, code):
    payload = edited(lambda p: r if isinstance(r := edit(p), (list, dict)) else None)
    with pytest.raises(WeatherError) as caught:
        normalise(payload, POINTS, SOURCE)
    assert caught.value.code == code


def test_unsupported_snowfall_is_recorded_not_replaced():
    snapshot = normalise(edited(fill("snowfall", None)), POINTS, SOURCE)
    assert snapshot["absent_optional"] == ["snowfall"]
    reading = series(snapshot)["KUFRI"].hour_total("snowfall", utc(5, day=23))
    assert reading.absence == "NOT_PROVIDED_BY_MODEL"


NO_SNOWFALL = SOURCE | {"unsupported_optional": ["snowfall"]}


def hourly_asked(url: str) -> list[str]:
    return parse_qs(urlsplit(url).query)["hourly"][0].split(",")


@pytest.mark.parametrize("folder", [FOLDER, *(ROOT / "data" / "live").glob("*/*")])
def test_the_configured_sources_still_make_the_recorded_requests(folder):
    """E11 changes nothing for the current models: the stored manifests say what was asked."""
    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    source = CONFIG["replay" if folder == FOLDER else "live"]
    names = ("start_date", "end_date") if folder == FOLDER else ("past_hours", "forecast_hours")
    asked = parse_qs(urlsplit(manifest["request"]).query)
    assert unsupported_optional(source) == ()
    assert request_url(source, manifest["points"], **{n: asked[n][0] for n in names}) == manifest["request"]


def test_an_unsupported_variable_is_left_out_of_the_request():
    assert hourly_asked(request_url(SOURCE, POINTS)) == ["temperature_2m", "dew_point_2m", "precipitation", "snowfall"]
    assert hourly_asked(request_url(NO_SNOWFALL, POINTS)) == ["temperature_2m", "dew_point_2m", "precipitation"]


def test_an_answer_without_the_unsupported_variable_is_accepted_and_says_so():
    def drop(payload):
        for location in payload:
            del location["hourly"]["snowfall"], location["hourly_units"]["snowfall"]

    snapshot = normalise(edited(drop), POINTS, NO_SNOWFALL)
    assert snapshot["absent_optional"] == ["snowfall"] and "snowfall" not in snapshot["units"]
    assert series(snapshot)["KUFRI"].hour_total("snowfall", utc(5, day=23)).absence == "NOT_PROVIDED_BY_MODEL"


def test_values_sent_for_an_unsupported_variable_are_not_used():
    snapshot = normalise(PAYLOAD, POINTS, NO_SNOWFALL)
    assert snapshot["absent_optional"] == ["snowfall"]
    assert all("snowfall" not in point["values"] for point in snapshot["points"])


def test_a_required_variable_cannot_be_declared_away():
    source = SOURCE | {"unsupported_optional": ["precipitation"]}
    assert unsupported_optional(source) == () and "precipitation" in hourly_asked(request_url(source, POINTS))
    with pytest.raises(WeatherError) as caught:
        normalise(edited(fill("precipitation", None)), POINTS, source)
    assert caught.value.code == "MISSING_REQUIRED"


def test_one_missing_value_stays_a_gap():
    def edit(payload):
        payload[2]["hourly"]["temperature_2m"][30] = None

    snapshot = normalise(edited(edit), POINTS, SOURCE)
    hole = datetime.fromtimestamp(snapshot["times_unix"][30], UTC)
    assert coverage(snapshot)["holes"] == [hole]
    assert series(snapshot)["THEOG"].instant("temperature_2m", hole).absence == "MISSING_HOUR"
    assert series(snapshot)["KUFRI"].instant("temperature_2m", hole).value is not None


def test_no_hour_usable_everywhere_is_rejected():
    def edit(payload):
        half = len(payload[0]["hourly"]["time"]) // 2
        for i, rows in ((0, range(half)), (1, range(half, 2 * half))):
            for row in rows:
                payload[i]["hourly"]["temperature_2m"][row] = None

    with pytest.raises(WeatherError, match="NO_COMMON_COVERAGE"):
        normalise(edited(edit), POINTS, SOURCE)


def test_snapshot_identity_follows_the_data_only():
    def timing(payload):
        payload[0]["generationtime_ms"] = 99

    def one_value(payload):
        payload[0]["hourly"]["temperature_2m"][0] += 0.1

    original = snapshot_id(SNAPSHOT)
    assert snapshot_id(normalise(edited(timing), POINTS, SOURCE)) == original
    assert snapshot_id(normalise(edited(one_value), POINTS, SOURCE)) != original


# --- The January 2026 replay (PRD 6.4) --------------------------------------


def test_replay_is_complete_and_only_a_candidate():
    assert MANIFEST["replay_id"] == FOLDER.name == snapshot_id(SNAPSHOT)
    assert MANIFEST["status"] == "CANDIDATE" and MANIFEST["model_id"] == "era5"
    assert coverage(SNAPSHOT)["holes"] == [] and SNAPSHOT["absent_optional"] == []
    times = series(SNAPSHOT)["SHIMLA"].times
    assert [len(hours_in_local_day(times, date.fromisoformat(d))) for d in MANIFEST["local_dates"]] == [24] * 3


def test_corrupt_or_missing_replay_is_an_error(tmp_path):
    with pytest.raises(WeatherError, match="REPLAY_UNAVAILABLE"):
        load_replay(tmp_path / "nowhere")
    copy = tmp_path / FOLDER.name
    shutil.copytree(FOLDER, copy)
    payload = (copy / "payload.json").read_bytes()
    (copy / "payload.json").write_bytes(payload.replace(b"0.0", b"0.1", 1))
    with pytest.raises(WeatherError, match="REPLAY_CORRUPT"):
        load_replay(copy)
    # Even a change outside the weather values means it is not the stored file.
    (copy / "payload.json").write_bytes(payload + b" ")
    with pytest.raises(WeatherError, match="checksum"):
        load_replay(copy)


@pytest.mark.parametrize(
    "edit",
    [
        lambda m: m.update(mode="LIVE"),
        lambda m: m.update(format="other"),
        lambda m: m.update(model_id="gfs_global"),
        lambda m: m["points"][0].update(lon=77.5),
        lambda m: m.pop("payload_sha256"),
        lambda m: m.pop("points"),
        lambda m: m.clear(),
    ],
)
def test_a_relabelled_or_incomplete_replay_is_refused(tmp_path, edit):
    copy = tmp_path / FOLDER.name
    shutil.copytree(FOLDER, copy)
    manifest = json.loads((copy / "manifest.json").read_text(encoding="utf-8"))
    edit(manifest)
    (copy / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(WeatherError, match="REPLAY_CORRUPT"):
        load_replay(copy)


def test_coverage_names_the_first_and_last_usable_hours():
    assert coverage(SNAPSHOT) == {"start": utc(0, day=21), "end": utc(23, day=25), "holes": []}


@pytest.mark.parametrize("day", MANIFEST["local_dates"])
@pytest.mark.parametrize("clock, stay", [(8, 0), (13, 240)])
def test_replay_covers_every_supported_trip_on_the_real_route(day, clock, stay):
    """The full engine on real geometry and weather times. No exposure rule is applied."""
    asset = current_route(ROUTES)
    point_of = load_mapping(ROUTES / asset.version, asset).point_of
    weather = series(SNAPSHOT)

    def all_readings_present(segment, passage):
        w = weather[point_of[segment.segment_id]]
        readings = (w.dew_point_depression(passage), w.temperature_trend(passage),
                    w.hour_total("precipitation", passage), w.hour_total("snowfall", passage))
        missing = tuple(r.absence for r in readings if r.value is None)
        return Exposure(Tier.UNKNOWN, missing=missing) if missing else Exposure(Tier.LOW)

    bounds = coverage(SNAPSHOT)
    trip = assess(
        context(route=asset.route, exposure=all_readings_present,
                coverage_start=bounds["start"], coverage_end=bounds["end"]),
        TripInputs("SHIMLA", "NARKANDA",
                   local_to_utc(date.fromisoformat(day), datetime.min.replace(hour=clock).time()),
                   stay, None, "UNSPECIFIED"),
    )
    assert trip["complete"] and trip["overrun_result"]["complete"]
    assert [c["jrm"]["state"] for c in trip["delay_cases"]] == ["CAPPED"] * 3
