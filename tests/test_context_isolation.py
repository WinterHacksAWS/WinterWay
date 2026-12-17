"""Replay and LIVE never mix, and closure expiry never means open (T10, T17)."""

import copy
from dataclasses import replace
from datetime import timedelta

import pytest

from backend.api.boundary import ApiError, assess_public
from backend.domain.assess import assess
from backend.domain.freshness import live_freshness
from backend.domain.models import (
    Provenance,
    RecordKind,
    Tier,
    TripInputs,
    VehicleEffect,
    WeatherFreshness,
)
from tests.fixtures.two_segment import REQUEST, at, context, record, run

LIVE = {"mode": "LIVE", "provenance": Provenance.REAL, "ruleset_publishable": True}
REPLAY = {
    "mode": "HISTORICAL_REPLAY",
    "provenance": Provenance.HISTORICAL,
    "weather_freshness": WeatherFreshness.HISTORICAL,
    "ruleset_publishable": True,
}
CALM = ("B", "20:00", "20:01", Tier.HIGH)


def ask(ctx, now=None, **changes):
    if ctx.mode == "LIVE":
        # A forecast fetched just before the question, so these tests see notice
        # rules rather than the weather's age. Freshness has its own tests.
        now = now or at("09:00")
        ctx = replace(ctx, forecast_fetched=now, model_run_started=now)
    return assess_public({**REQUEST, "mode": ctx.mode, "context_id": ctx.context_id, **changes}, ctx, now)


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


# --- The same caution for vehicle restrictions (owner decision, choice 3) ----


def limit(effect=VehicleEffect.BLOCKS, **changes):
    effects = {} if effect is None else {"UNSPECIFIED": effect}
    return record(RecordKind.RESTRICTED, record_id="limit", vehicle_effects=effects, **changes)


@pytest.mark.parametrize("effect", [VehicleEffect.BLOCKS, VehicleEffect.PERMITS, None])
@pytest.mark.parametrize(
    "ends, accessibility",
    [("09:29", "UNKNOWN"), ("09:30", "UNKNOWN"), ("09:30:01", "RESTRICTED")],
)
def test_an_older_opening_does_not_return_when_a_restriction_ends(effect, ends, accessibility):
    traversal, result = access(limit(effect, segments="A", end=ends), opening("06:59"))
    assert traversal["accessibility"] == accessibility
    assert result["status"] != "MODEL_CHECKS_PASS_ACCESS_VERIFIED"
    assert "limit" in {r["record_id"] for r in result["official_records"]}


@pytest.mark.parametrize("confirmed, accessibility", [("07:00", "UNKNOWN"), ("07:00:01", "OPEN")])
def test_only_evidence_newer_than_the_restriction_reopens_the_road(confirmed, accessibility):
    traversal, _ = access(limit(end="09:00"), opening(confirmed))
    assert traversal["accessibility"] == accessibility


def test_an_opening_must_be_newer_than_every_ended_notice():
    closure = record(end="08:30", confirmed=at("07:10"))
    assert access(limit(end="09:00"), closure, opening("07:05"))[0]["accessibility"] == "UNKNOWN"
    assert access(limit(end="09:00"), closure, opening("07:11"))[0]["accessibility"] == "OPEN"


def test_an_ended_restriction_no_longer_blocks():
    traversal, result = access(limit(end="09:00"))
    assert (traversal["accessibility"], traversal["restrictions"]) == ("UNKNOWN", [])
    assert result["status"] == "MODEL_CHECKS_PASS_ACCESS_UNVERIFIED"


# --- Notice age is judged when the question is asked (audit finding F2) ------

VERIFIED, UNVERIFIED = "MODEL_CHECKS_PASS_ACCESS_VERIFIED", "MODEL_CHECKS_PASS_ACCESS_UNVERIFIED"


def live_opening(**changes):
    """A LIVE context whose snapshot is from 08:00, with one real open notice."""
    notice = record(RecordKind.OPEN, **{"end": "23:00", "provenance": Provenance.REAL, **changes})
    return context(CALM, **LIVE, records=(notice,))


@pytest.mark.parametrize(
    "asked, departure, status, stale",
    [
        ("16:00", "16:00", VERIFIED, False),  # home before the notice is 12 hours old
        ("18:59:59", "19:30", UNVERIFIED, False),  # not old yet, but will be on entry
        ("19:00", "19:30", UNVERIFIED, True),
        ("19:00:01", "19:30", UNVERIFIED, True),
    ],
)
def test_a_notice_expires_by_the_request_clock_not_the_snapshot(asked, departure, status, stale):
    """Confirmed at 07:00, so 12 hours old at 19:00 although the snapshot is from 08:00."""
    result = ask(live_opening(), now=at(asked), departure_time_local=departure)
    assert result["status"] == status
    assert result["official_records"][0]["stale"] is stale


def test_a_context_kept_between_requests_still_ages_its_notices():
    kept = live_opening()
    morning = ask(kept, now=at("09:00"))
    evening = ask(kept, now=at("20:00"), departure_time_local="20:00")
    assert (morning["status"], evening["status"]) == (VERIFIED, UNVERIFIED)
    # The same journey, asked about twice.
    first, second = (ask(kept, now=at(c), departure_time_local="20:30") for c in ("09:00", "20:00"))
    assert [r["official_records"][0]["stale"] for r in (first, second)] == [False, True]
    assert first["plan_id"] == second["plan_id"]
    assert not {t["trace_id"] for t in first["traces"]} & {t["trace_id"] for t in second["traces"]}


def test_trace_ids_do_not_contain_the_clock():
    kept = live_opening()
    assert ask(kept, now=at("09:00")) == ask(kept, now=at("09:07"))


@pytest.mark.parametrize("field", ["published", "confirmed"])
@pytest.mark.parametrize("issued, status", [("09:00", VERIFIED), ("09:00:01", UNVERIFIED)])
def test_a_notice_dated_after_the_request_is_not_relied_on(field, issued, status):
    assert ask(live_opening(**{field: at(issued)}), now=at("09:00"))["status"] == status


# Outbound A is entered at 09:30 and the whole trip ends at 11:42.
@pytest.mark.parametrize(
    "start, end, status",
    [
        ("09:30", "11:42", VERIFIED),  # exactly the journey
        ("09:30:01", "11:42", UNVERIFIED),  # begins just after entry
        ("09:30", "11:41:59", UNVERIFIED),  # ends just before arriving home
        ("06:00", "09:30", UNVERIFIED),  # expired on entry
    ],
)
def test_an_opening_must_cover_every_entry_and_exit(start, end, status):
    assert ask(live_opening(start=start, end=end), now=at("09:00"))["status"] == status


def test_an_opening_without_an_end_verifies_nothing():
    assert ask(live_opening(end=None), now=at("09:00"))["status"] == UNVERIFIED


def test_age_never_weakens_a_closure():
    closure = record(provenance=Provenance.REAL)
    nine_days_on = at("07:00") + timedelta(days=9)
    result = ask(context(CALM, **LIVE, records=(closure,)), now=nine_days_on, travel_date_local="2026-01-10")
    assert result["status"] == "NOT_ADVISABLE_OFFICIAL"


@pytest.mark.parametrize("ctx", [live_opening(), context(CALM, **LIVE)], ids=["one notice", "no notices"])
def test_live_cannot_be_assessed_without_the_request_time(ctx):
    trip = TripInputs("START", "END", at("09:30"), 120, None, "UNSPECIFIED")
    with pytest.raises(ValueError, match="time of the request"):
        assess(ctx, trip)


def test_a_replay_keeps_its_own_clock():
    notice = record(RecordKind.OPEN, end="23:00")
    past = context(CALM, **REPLAY, records=(notice,))
    assert ask(past, now=at("09:00") + timedelta(days=300)) == ask(past)
    assert ask(past)["status"] == VERIFIED
    with pytest.raises(ValueError, match="fixed clock"):
        context(**REPLAY, evaluated_at=at("09:00"))


# --- ... and again on entry to each segment (owner decision, F2 correction) --
#
# The notice is confirmed at 06:00, so it is 12 hours old at 18:00. The question
# is asked at 17:00. Segments A and B take three minutes each.

OPEN, STALE = ("OPEN", "FRESH"), ("UNKNOWN", "STALE")


def drive(entry, stay=0, mode=LIVE, kind=RecordKind.OPEN, **changes):
    """Verdict, (access, evidence) for each passage in order, and the whole result."""
    own = Provenance.REAL if mode is LIVE else Provenance.HISTORICAL
    notice = record(kind, **{"end": "23:00", "confirmed": at("06:00"), "provenance": own, **changes})
    calm = ("B", "01:00", "01:01", Tier.HIGH)
    if mode is LIVE:
        ctx = replace(
            context(calm, **LIVE, records=(notice,)), evaluated_at=at("17:00"),
            forecast_fetched=at("17:00"), model_run_started=at("17:00"),
        )
    else:
        ctx = context(calm, **mode, records=(notice,), reference_time=at("17:00"))
    result = assess(ctx, TripInputs("START", "END", at(entry), stay, None, "UNSPECIFIED"))
    passages = result["outbound"]["traversals"] + result["return"]["traversals"]
    return result["status"], [(t["accessibility"], t["evidence_quality"]) for t in passages], result


@pytest.mark.parametrize("mode", [LIVE, REPLAY], ids=["live", "replay"])
def test_a_notice_fresh_when_asked_but_stale_on_entry_verifies_nothing(mode):
    """Owner's example: 11 hours old when asked at 17:00, 13 hours old on entry at 19:00."""
    status, passages, result = drive("19:00", mode=mode)
    assert status == UNVERIFIED
    assert passages == [STALE] * 4
    # The notice is still shown. Its own flag describes the moment of asking.
    assert [(r["record_id"], r["stale"]) for r in result["official_records"]] == [("fixture-record", False)]


@pytest.mark.parametrize(
    "entry, first", [("17:59:59", OPEN), ("18:00:00", STALE), ("18:00:01", STALE)]
)
def test_the_limit_is_judged_at_the_second_of_entry(entry, first):
    status, passages, _ = drive(entry)
    assert passages == [first, STALE, STALE, STALE]
    assert status == UNVERIFIED


def test_a_trip_that_enters_every_segment_in_time_is_verified():
    # The last segment is entered at 17:59.
    assert drive("17:50")[:2] == (VERIFIED, [OPEN] * 4)


def test_freshness_can_end_between_two_segments():
    """Segment A is entered at 17:57 and segment B at 18:00, exactly at the limit."""
    status, _, result = drive("17:57:00")
    first, second = result["outbound"]["traversals"]
    assert (first["segment_id"], first["accessibility"], first["evidence_quality"]) == ("A", *OPEN)
    assert (second["segment_id"], second["accessibility"], second["evidence_quality"]) == ("B", *STALE)
    assert (status, result["access_summary"]) == (UNVERIFIED, "UNKNOWN")

    # The explanation: only B is unverified on the way out, and its trace names the notice.
    warning = {"code": "ACCESS_UNVERIFIED", "leg": "OUTBOUND", "distance_m": second["length_m"]}
    assert [w for w in result["warnings"] if w["leg"] == "OUTBOUND"] == [warning]
    trace = next(t for t in result["traces"] if t["trace_id"] == second["trace_id"])
    assert (trace["segment_id"], trace["evidence_record_ids"]) == ("B", ["fixture-record"])


def test_freshness_one_second_earlier_still_covers_the_second_segment():
    assert drive("17:56:59")[1][:2] == [OPEN, OPEN]


def test_a_fresh_way_out_does_not_verify_a_stale_way_back():
    status, passages, _ = drive("17:30", stay=60)
    assert passages == [OPEN, OPEN, STALE, STALE]
    assert status == UNVERIFIED


def test_a_notice_fresh_on_entry_must_also_stay_valid_until_exit():
    # Segment A is entered at 17:30 and left at 17:33.
    missing = ("UNKNOWN", "INSUFFICIENT")
    status, passages, _ = drive("17:30", end="17:32:59")
    assert (status, passages) == (UNVERIFIED, [missing] * 4)
    assert drive("17:30", end="17:33")[1] == [OPEN, missing, missing, missing]


@pytest.mark.parametrize(
    "kind, changes, access_shown",
    [
        (RecordKind.CLOSED, {}, "CLOSED"),
        (RecordKind.RESTRICTED, {"vehicle_effects": {"UNSPECIFIED": VehicleEffect.BLOCKS}}, "RESTRICTED"),
    ],
)
@pytest.mark.parametrize("confirmed, evidence", [("06:00", "FRESH"), ("05:00", "STALE")])
def test_an_old_closure_or_restriction_still_blocks(kind, changes, access_shown, confirmed, evidence):
    """13 or 14 hours old on entry. Its label is still judged when asked."""
    status, passages, _ = drive("19:00", kind=kind, confirmed=at(confirmed), **changes)
    assert status == "NOT_ADVISABLE_OFFICIAL"
    assert passages == [(access_shown, evidence)] * 4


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


# --- Past departures (audit finding F17, owner decision D10) -------------------


@pytest.mark.parametrize("asked", ["09:30:01", "09:31", "23:00"])
def test_a_live_departure_in_the_past_is_refused(asked):
    with pytest.raises(ApiError) as caught:
        ask(context(CALM, **LIVE), now=at(asked))
    assert (caught.value.status, caught.value.body["code"], caught.value.body["field"]) == (
        400, "VALIDATION_ERROR", "departure_time_local",
    )


def test_a_departure_at_the_moment_of_asking_is_accepted():
    assert ask(context(CALM, **LIVE), now=at("09:30"))["mode"] == "LIVE"


def test_a_delay_does_not_rescue_a_past_departure():
    with pytest.raises(ApiError):
        ask(context(CALM, **LIVE), now=at("09:45"), selected_delay_min=60)


def test_a_replay_may_leave_at_any_covered_time():
    assert ask(context(CALM, **REPLAY), now=at("23:00"))["mode"] == "HISTORICAL_REPLAY"
