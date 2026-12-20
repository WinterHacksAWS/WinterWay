"""M3 stage 3: forecast times are recorded, and freshness is worked out from them (F8, L10).

The forecasts here are synthetic: the stored January reanalysis values with their
hours moved, in the live request's shape. They are not live observations.
"""

import copy
import json
from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest

from backend.domain.assess import assess
from backend.domain.freshness import effective_freshness
from backend.domain.models import Provenance, Tier, TripInputs, WeatherFreshness
from backend.io.open_meteo import CONFIG, WeatherError
from backend.io.replay import current_replay
from backend.io.snapshot import (
    build_manifest,
    current_snapshot,
    forecast_times,
    load_snapshot,
    oldest_run_start,
    publish_snapshot,
    write_snapshot,
)
from scripts.common import ROOT
from tests.fixtures.two_segment import at, context

LIVE = CONFIG["live"]
REPLAYS = ROOT / "data" / "replay"
MANIFEST, _ = current_replay(REPLAYS)
STORED = json.loads((REPLAYS / MANIFEST["replay_id"] / "payload.json").read_bytes())
POINTS = MANIFEST["points"]
FETCHED = datetime(2026, 1, 1, 16, 41, 9, tzinfo=UTC)


def payload(fetched=FETCHED, hours=102, shift=0) -> bytes:
    """A synthetic answer whose hours are the ones a fetch at `fetched` asks for."""
    first = fetched.replace(minute=0, second=0) - timedelta(hours=LIVE["past_hours"] - shift)
    body = copy.deepcopy(STORED)
    for location in body:
        location["hourly"] = {name: column[:hours] for name, column in location["hourly"].items()}
        location["hourly"]["time"] = [int(first.timestamp()) + 3600 * i for i in range(hours)]
    return json.dumps(body).encode()


def runs(started="2026-01-01T06:00:00Z", available="2026-01-01T12:00:00Z"):
    return [
        {"source": url, "run_started_utc": started, "run_available_utc": available}
        for url in LIVE["run_metadata"]
    ]


# --- What a snapshot records --------------------------------------------------


def test_a_snapshot_records_when_it_was_fetched_and_which_run_it_holds():
    manifest, snapshot = build_manifest(payload(), POINTS, FETCHED, runs())
    assert manifest["fetched_utc"] == "2026-01-01T16:41:09Z"
    assert manifest["model_run_started_utc"] == "2026-01-01T06:00:00Z"
    assert manifest["snapshot_id"].startswith("gfs_global-20260101T12Z-")
    assert forecast_times(manifest) == (FETCHED, datetime(2026, 1, 1, 6, tzinfo=UTC))


def test_fetching_the_same_data_again_keeps_its_name():
    first, _ = build_manifest(payload(), POINTS, FETCHED, runs())
    again, _ = build_manifest(payload(), POINTS, FETCHED + timedelta(minutes=5), runs())
    assert first["snapshot_id"] == again["snapshot_id"]
    assert first["fetched_utc"] != again["fetched_utc"]


def test_the_oldest_of_the_runs_counts():
    listed = runs()
    listed[1]["run_started_utc"] = "2026-01-01T00:00:00Z"
    assert oldest_run_start(listed, FETCHED) == datetime(2026, 1, 1, tzinfo=UTC)


@pytest.mark.parametrize(
    "model_runs",
    [
        [],
        runs()[:1],
        runs(available="2026-01-01T17:00:00Z"),  # Became available after the fetch.
        runs(started="2026-01-01T13:00:00Z"),  # Available before it started.
        runs(started="not a time"),
        [{"source": url} for url in LIVE["run_metadata"]],
        None,
    ],
    ids=["none", "one-missing", "newer-than-forecast", "backwards", "unreadable", "no-times", "null"],
)
def test_run_times_that_cannot_describe_the_forecast_are_not_used(model_runs):
    assert oldest_run_start(model_runs, FETCHED) is None


@pytest.mark.parametrize(
    "body",
    [
        payload(hours=30),
        payload(shift=3),
        payload(shift=-3),
        payload(fetched=FETCHED - timedelta(days=1)),
        b"not json",
    ],
    ids=["short", "late", "early", "yesterday", "junk"],
)
def test_hours_that_were_not_asked_for_are_refused(body):
    with pytest.raises(WeatherError):
        build_manifest(body, POINTS, FETCHED, runs())


@pytest.mark.parametrize("shift", [-1, 0, 1])
def test_one_hour_of_slack_at_the_turn_of_an_hour(shift):
    build_manifest(payload(shift=shift), POINTS, FETCHED, runs())


def test_the_fetch_time_must_be_utc():
    with pytest.raises(WeatherError):
        build_manifest(payload(), POINTS, FETCHED.replace(tzinfo=None), runs())


# --- Storing and loading ------------------------------------------------------


def stored(tmp_path):
    body = payload()
    manifest, snapshot = build_manifest(body, POINTS, FETCHED, runs())
    return write_snapshot(tmp_path, body, manifest), manifest, snapshot


def test_the_raw_answer_is_kept_and_loads_back(tmp_path):
    folder, manifest, snapshot = stored(tmp_path)
    assert (folder / "payload.json").read_bytes() == payload()
    assert load_snapshot(folder) == (manifest, snapshot)
    assert write_snapshot(tmp_path, payload(), manifest) == folder  # Not overwritten.


EDITS = {
    "fetch time": lambda m: m.update(fetched_utc="2026-01-01T17:41:09Z"),
    "run time": lambda m: m.update(model_run_started_utc="2026-01-01T12:00:00Z"),
    "name": lambda m: m.update(snapshot_id="other"),
    "no runs": lambda m: m.pop("model_runs"),
    "mode": lambda m: m.update(mode="HISTORICAL_REPLAY"),
}


def edit_manifest(folder, manifest, edit):
    edited = copy.deepcopy(manifest)
    edit(edited)
    (folder / "manifest.json").write_text(json.dumps(edited), encoding="utf-8")


@pytest.mark.parametrize("name", EDITS)
def test_any_edit_of_the_published_snapshot_is_refused(tmp_path, name):
    body = payload()
    manifest, _ = build_manifest(body, POINTS, FETCHED, runs())
    folder = publish_snapshot(tmp_path, body, manifest)
    assert current_snapshot(tmp_path)[0] == manifest
    edit_manifest(folder, manifest, EDITS[name])
    with pytest.raises(WeatherError, match="published"):
        current_snapshot(tmp_path)


@pytest.mark.parametrize("name", [n for n in EDITS if n != "fetch time"])
def test_edits_that_contradict_the_data_are_refused_even_unpinned(tmp_path, name):
    folder, manifest, _ = stored(tmp_path)
    edit_manifest(folder, manifest, EDITS[name])
    with pytest.raises(WeatherError):
        load_snapshot(folder)


def test_a_stored_snapshot_is_never_overwritten(tmp_path):
    folder, manifest, _ = stored(tmp_path)
    (folder / "payload.json").write_bytes(b"tampered")
    with pytest.raises(WeatherError):  # It is checked, not silently replaced.
        write_snapshot(tmp_path, payload(), manifest)
    assert (folder / "payload.json").read_bytes() == b"tampered"


def test_an_older_fetch_never_replaces_the_published_one(tmp_path):
    body = payload()
    newer, _ = build_manifest(body, POINTS, FETCHED + timedelta(minutes=30), runs())
    older, _ = build_manifest(body, POINTS, FETCHED, runs())
    publish_snapshot(tmp_path, body, newer)
    publish_snapshot(tmp_path, body, older)
    assert current_snapshot(tmp_path)[0] == newer


@pytest.mark.parametrize("pointer", ["{}", "[]", "not json", '{"folder": "x"}'])
def test_a_missing_pin_is_refused(tmp_path, pointer):
    (tmp_path / "current.json").write_text(pointer, encoding="utf-8")
    with pytest.raises(WeatherError, match="SNAPSHOT_UNAVAILABLE"):
        current_snapshot(tmp_path)


def test_a_changed_answer_or_a_wrong_pin_is_refused(tmp_path):
    folder, _, _ = stored(tmp_path)
    with pytest.raises(WeatherError, match="published"):
        load_snapshot(folder, "0" * 64)
    (folder / "payload.json").write_bytes(payload() + b" ")
    with pytest.raises(WeatherError, match="checksum"):
        load_snapshot(folder)
    with pytest.raises(WeatherError, match="SNAPSHOT_UNAVAILABLE"):
        load_snapshot(tmp_path / "nowhere")


# --- Freshness is never declared ----------------------------------------------

NOW = at("12:00")
TRIP = TripInputs("START", "END", at("12:30"), 60, None, "UNSPECIFIED")


def live(now=NOW, fetched=timedelta(0), run=timedelta(0), **overrides):
    return context(
        ("B", "20:00", "20:01", Tier.HIGH),
        mode="LIVE", provenance=Provenance.REAL, ruleset_publishable=True, evaluated_at=now,
        forecast_fetched=None if fetched is None else now - fetched,
        model_run_started=None if run is None else now - run,
        **overrides,
    )


@pytest.mark.parametrize(
    "fetched, run, expected",
    [
        (timedelta(hours=7), timedelta(0), "FRESH"),
        (timedelta(hours=7, seconds=1), timedelta(0), "STALE"),
        (timedelta(0), timedelta(hours=18), "FRESH"),
        (timedelta(0), timedelta(hours=18, seconds=1), "STALE"),
        (None, timedelta(0), "INSUFFICIENT"),
        (timedelta(0), None, "INSUFFICIENT"),
        (timedelta(seconds=-1), timedelta(0), "INSUFFICIENT"),
        (timedelta(0), timedelta(seconds=-1), "INSUFFICIENT"),
    ],
)
def test_live_freshness_at_the_request(fetched, run, expected):
    ctx = live(fetched=fetched, run=run)
    result = assess(ctx, TRIP)
    assert effective_freshness(ctx).value == expected
    first = result["outbound"]["traversals"][0]
    assert first["freshness"] == expected
    assert first["exposure_tier"] == ("LOW" if expected == "FRESH" else "UNKNOWN")
    assert result["status"].startswith("MODEL_CHECKS_PASS") is (expected == "FRESH")


def test_declaring_a_live_forecast_fresh_does_nothing():
    ctx = live(fetched=None, run=None, weather_freshness=WeatherFreshness.FRESH)
    assert effective_freshness(ctx) is WeatherFreshness.INSUFFICIENT


@pytest.mark.parametrize("declared", [WeatherFreshness.STALE, WeatherFreshness.INSUFFICIENT])
def test_a_caller_may_still_downgrade(declared):
    assert effective_freshness(live(weather_freshness=declared)) is declared


def test_a_context_kept_between_requests_grows_stale():
    kept = replace(live(), forecast_fetched=NOW, model_run_started=NOW)
    later = replace(kept, evaluated_at=NOW + timedelta(hours=8))
    assert [effective_freshness(c).value for c in (kept, later)] == ["FRESH", "STALE"]
    before, after = assess(kept, TRIP), assess(later, TRIP)
    assert {t["trace_id"] for t in before["traces"]}.isdisjoint(t["trace_id"] for t in after["traces"])


def test_a_replay_takes_no_live_times():
    with pytest.raises(ValueError, match="replay"):
        context(
            mode="HISTORICAL_REPLAY", provenance=Provenance.HISTORICAL,
            weather_freshness=WeatherFreshness.HISTORICAL, forecast_fetched=NOW,
        )
