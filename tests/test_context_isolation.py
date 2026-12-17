"""Replay and LIVE never mix, and closure expiry never means open (T10, T17)."""

import copy
from datetime import timedelta

import pytest

from backend.api.boundary import ApiError, assess_public
from backend.domain.freshness import live_freshness
from backend.domain.models import Provenance, RecordKind, Tier, WeatherFreshness
from tests.fixtures.two_segment import REQUEST, at, context, record, run

LIVE = {"mode": "LIVE", "provenance": Provenance.REAL, "ruleset_publishable": True}
REPLAY = {
    "mode": "HISTORICAL_REPLAY",
    "provenance": Provenance.HISTORICAL,
    "weather_freshness": WeatherFreshness.HISTORICAL,
    "ruleset_publishable": True,
}
CALM = ("B", "20:00", "20:01", Tier.HIGH)


def ask(ctx, **changes):
    return assess_public({**REQUEST, "mode": ctx.mode, "context_id": ctx.context_id, **changes}, ctx)


# --- What each mode may contain ---------------------------------------------


@pytest.mark.parametrize(
    "change",
    [
        {"provenance": Provenance.REAL},
        {"provenance": Provenance.SIMULATED},
        {"weather_freshness": WeatherFreshness.FRESH},
        {"weather_freshness": WeatherFreshness.STALE},
        {"records": (record(provenance=Provenance.REAL),)},
        {"records": (record(), record(provenance=Provenance.REAL, record_id="current"))},
    ],
)
def test_current_data_cannot_enter_a_replay(change):
    with pytest.raises(ValueError):
        context(**{**REPLAY, **change})


@pytest.mark.parametrize(
    "change",
    [
        {"provenance": Provenance.HISTORICAL},
        {"weather_freshness": WeatherFreshness.HISTORICAL},
        {"replay_preset_id": "demo"},
        {"records": (record(provenance=Provenance.HISTORICAL),)},
    ],
)
def test_past_data_cannot_enter_live(change):
    with pytest.raises(ValueError):
        context(**{**LIVE, **change})


@pytest.mark.parametrize("source", [Provenance.HISTORICAL, Provenance.SIMULATED])
def test_replay_accepts_its_own_kinds_of_record(source):
    result = ask(context(CALM, **REPLAY, records=(record(provenance=source),)))
    assert result["status"] == "NOT_ADVISABLE_OFFICIAL"
    assert result["simulated_evidence"] is (source is Provenance.SIMULATED)


@pytest.mark.parametrize("mode", ["live", "", "REPLAY", "LIVE "])
def test_an_unknown_mode_cannot_be_published(mode):
    with pytest.raises(ValueError):
        context(**{**LIVE, "mode": mode})


def test_coverage_cannot_run_backwards():
    with pytest.raises(ValueError):
        context(**REPLAY, coverage_start=at("12:00"), coverage_end=at("11:00"))


# --- Switching and resetting ------------------------------------------------


def test_switching_to_replay_and_back_leaves_live_unchanged():
    live = context(CALM, **LIVE, context_id="live-1")
    past = context(("B", "09:00", "20:00", Tier.HIGH), **REPLAY, context_id="replay-1",
                   records=(record(),))
    before = ask(live)
    replayed = ask(past)
    after = ask(live)  # Reset.
    assert after == before
    assert (replayed["mode"], after["mode"]) == ("HISTORICAL_REPLAY", "LIVE")
    assert replayed["status"] == "NOT_ADVISABLE_OFFICIAL"
    assert after["model_pass"] and after["official_records"] == []
    assert {t["provenance"] for t in after["outbound"]["traversals"]} == {"REAL"}
    assert ask(past) == replayed


@pytest.mark.parametrize(
    "request_mode, request_id", [("LIVE", "live-1"), ("LIVE", "replay-1"), ("HISTORICAL_REPLAY", "live-1")]
)
def test_a_request_for_one_mode_never_reads_the_other(request_mode, request_id):
    past = context(CALM, **REPLAY, context_id="replay-1")
    with pytest.raises(ApiError) as caught:
        ask(past, mode=request_mode, context_id=request_id)
    assert (caught.value.status, caught.value.body["code"]) == (409, "CONTEXT_CHANGED")


def test_a_pinned_context_cannot_be_edited():
    versions = {"route": "one"}
    ctx = context(**REPLAY, versions=versions)
    versions["route"] = "two"
    assert ctx.versions["route"] == "one"
    with pytest.raises(TypeError):
        ctx.versions["route"] = "three"
    with pytest.raises(AttributeError):
        ctx.mode = "LIVE"


def test_assessing_never_changes_its_request():
    request = {**REQUEST, "mode": "HISTORICAL_REPLAY"}
    before = copy.deepcopy(request)
    assess_public(request, context(CALM, **REPLAY))
    assert request == before


# --- Closure expiry (owner decision, 18 December 2026) ----------------------


def access(*records, clock="09:30"):
    """Accessibility of outbound A, driven for three minutes from `clock`."""
    result = run(context(CALM, records=records), departure_time_local=clock)
    return result["outbound"]["traversals"][0], result


@pytest.mark.parametrize(
    "ends, accessibility, blocked",
    [
        ("09:30:01", "CLOSED", True),  # still active when the road is entered
        ("09:30", "UNKNOWN", False),  # ends exactly on entry
        ("09:00", "UNKNOWN", False),
    ],
)
def test_expiry_lifts_the_restriction_but_never_opens_the_road(ends, accessibility, blocked):
    traversal, result = access(record(segments="A", end=ends))
    assert traversal["accessibility"] == accessibility
    assert (traversal["restrictions"] != []) is blocked
    assert (result["status"] == "NOT_ADVISABLE_OFFICIAL") is blocked
    assert result["access_summary"] != "OPEN"
    assert [r["record_id"] for r in result["official_records"]] == ["fixture-record"]


def opening(confirmed, **changes):
    return record(RecordKind.OPEN, end="23:00", record_id="opening", confirmed=at(confirmed), **changes)


@pytest.mark.parametrize(
    "confirmed, accessibility",
    [("06:59", "UNKNOWN"), ("07:00", "UNKNOWN"), ("07:01", "OPEN")],
)
def test_only_evidence_newer_than_the_closure_reopens_the_road(confirmed, accessibility):
    """The closure was confirmed at 07:00. An older opening does not come back to life."""
    traversal, _ = access(record(end="09:00"), opening(confirmed))
    assert traversal["accessibility"] == accessibility


@pytest.mark.parametrize("ends, accessibility", [("09:29", "UNKNOWN"), ("09:30", "UNKNOWN"), ("09:31", "CLOSED")])
def test_an_old_opening_stays_dead_at_the_exact_moment_of_expiry(ends, accessibility):
    traversal, _ = access(record(segments="A", end=ends), opening("06:59"))
    assert traversal["accessibility"] == accessibility


def test_an_active_closure_outranks_a_newer_opening():
    traversal, result = access(record(), opening("07:30"))
    assert (traversal["accessibility"], traversal["evidence_quality"]) == ("CLOSED", "CONTESTED")
    assert result["status"] == "NOT_ADVISABLE_OFFICIAL"


def test_an_ended_closure_elsewhere_or_the_other_way_is_not_shown_here():
    _, result = access(record(segments="B", end="09:00"))
    assert result["outbound"]["traversals"][0]["source_basis"] == "MODEL"
    assert result["outbound"]["traversals"][1]["source_basis"] == "MIXED"


# --- Forecast freshness limits (owner decision, 18 December 2026) -----------

NOW = at("12:00")


def freshness(fetch=timedelta(0), model_run=timedelta(0)):
    return live_freshness(NOW, NOW - fetch, NOW - model_run).value


@pytest.mark.parametrize(
    "hours, minutes, seconds, expected",
    [(6, 59, 0, "FRESH"), (7, 0, 0, "FRESH"), (7, 0, 1, "STALE"), (7, 1, 0, "STALE")],
)
def test_fetch_age_limit(hours, minutes, seconds, expected):
    assert freshness(fetch=timedelta(hours=hours, minutes=minutes, seconds=seconds)) == expected


@pytest.mark.parametrize(
    "hours, minutes, seconds, expected",
    [(17, 59, 0, "FRESH"), (18, 0, 0, "FRESH"), (18, 0, 1, "STALE"), (18, 1, 0, "STALE")],
)
def test_model_run_age_limit(hours, minutes, seconds, expected):
    assert freshness(model_run=timedelta(hours=hours, minutes=minutes, seconds=seconds)) == expected


@pytest.mark.parametrize(
    "fetched, run_started",
    [(None, NOW), (NOW, None), (NOW + timedelta(seconds=1), NOW), (NOW, NOW + timedelta(seconds=1))],
)
def test_missing_or_future_times_are_never_fresh(fetched, run_started):
    assert live_freshness(NOW, fetched, run_started) is WeatherFreshness.INSUFFICIENT
