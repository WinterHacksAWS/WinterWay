"""M3 stage 1: stored inputs cannot be altered or malformed without an error.

Covers audit findings F13 (replay manifest), F14 (weather answers), F15 (road
manifest), the content part of F7, L3 (one pace) and L8 (build settings).
"""

import copy
import hashlib
import json
import shutil
from dataclasses import replace
from datetime import timedelta

import pytest

from backend.domain import timing
from backend.domain.assess import assess, record_digest
from backend.domain.models import Provenance, RecordKind, RouteError, Tier, TripInputs
from backend.io.open_meteo import CONFIG, WeatherError, date_period, normalise
from backend.io.replay import current_replay, load_replay
from backend.io.route_asset import current_route, load_route
from scripts.common import CORRIDOR, ROOT, ROUTES, settings_digest
from tests.fixtures.two_segment import at, context, record, run

REPLAYS = ROOT / "data" / "replay"
REPLAY_ID = json.loads((REPLAYS / "current.json").read_text(encoding="utf-8"))["replay_id"]
MANIFEST, SNAPSHOT = current_replay(REPLAYS)
PAYLOAD = json.loads((REPLAYS / REPLAY_ID / "payload.json").read_bytes())
POINTS = MANIFEST["points"]
PERIOD = date_period(*CONFIG["replay"]["fetch_utc_dates"])
ASSET = current_route(ROUTES)


# --- F13: the replay manifest ----------------------------------------------------


def replay_copy(tmp_path, edit):
    """A copy of the pinned replay with its manifest edited after it was pinned."""
    shutil.copytree(REPLAYS / REPLAY_ID, tmp_path / REPLAY_ID)
    shutil.copy(REPLAYS / "current.json", tmp_path / "current.json")
    path = tmp_path / REPLAY_ID / "manifest.json"
    manifest = json.loads(path.read_text(encoding="utf-8"))
    # These edits start from a candidate, as the replay was before the owner accepted it (E8).
    manifest.pop("accepted", None)
    manifest.update(status="CANDIDATE", not_accepted_because=["Test."])
    edit(manifest)
    path.write_text(json.dumps(manifest), encoding="utf-8")
    return tmp_path


ACCEPT = lambda m: (m.update(status="ACCEPTED", accepted={"by": "x", "on": "y"}), m.pop("not_accepted_because"))


@pytest.mark.parametrize(
    "edit",
    [
        ACCEPT,
        lambda m: m.update(status="ACCEPTED"),
        lambda m: m.update(analysis_start_utc="1999-01-01T00:00:00Z"),
        lambda m: m.update(limitations=[]),
        lambda m: m.update(retrieved_utc="2020-01-01T00:00:00Z"),
        lambda m: m["grid"][0].update(elevation_m=0),
    ],
    ids=["accepted-with-record", "accepted", "dates", "limitations", "retrieved", "grid"],
)
def test_any_edit_of_the_pinned_manifest_is_refused(tmp_path, edit):
    with pytest.raises(WeatherError, match="not the pinned one"):
        current_replay(replay_copy(tmp_path, edit))


@pytest.mark.parametrize(
    "edit",
    [
        lambda m: m.update(status="ACCEPTED"),
        lambda m: m.update(status="APPROVED"),
        lambda m: m.pop("not_accepted_because"),
        lambda m: m.update(limitations=[]),
        lambda m: m.update(retrieved_utc="yesterday"),
        lambda m: m.update(analysis_start_utc="1999-01-01T00:00:00Z"),
        lambda m: m.update(local_dates=["2026-02-01"]),
        lambda m: m.update(coverage_end_utc="2026-01-26T00:00:00Z"),
        lambda m: m.update(holes=["2026-01-22T00:00:00Z"]),
        lambda m: m["hours_per_local_date"].update({"2026-01-22": 3}),
        lambda m: m["grid"][0].update(elevation_m=0),
        lambda m: m.update(distinct_grid_cells=5),
        lambda m: m.update(request=m["request"].replace("end_date=2026-01-25", "end_date=2026-01-24")),
        lambda m: m.update(request=m["request"].replace("models=era5", "models=gfs_global")),
    ],
)
def test_a_manifest_that_does_not_describe_its_data_is_refused_even_unpinned(tmp_path, edit):
    folder = replay_copy(tmp_path, edit) / REPLAY_ID
    with pytest.raises(WeatherError):
        load_replay(folder)


def test_an_acceptance_that_names_who_and_when_is_readable(tmp_path):
    """Publishing an accepted replay is checked where contexts are built, not here."""
    manifest, _ = load_replay(replay_copy(tmp_path, ACCEPT) / REPLAY_ID)
    assert manifest["status"] == "ACCEPTED"


@pytest.mark.parametrize("pointer", ['{"replay_id": "x"}', "{}", "[]", "not json"])
def test_a_missing_pin_is_refused(tmp_path, pointer):
    (tmp_path / "current.json").write_text(pointer, encoding="utf-8")
    with pytest.raises(WeatherError):
        current_replay(tmp_path)


def test_the_stored_replay_is_accepted_by_the_owner():
    """E8: shown publicly, only as a labelled historical example."""
    assert MANIFEST["status"] == "ACCEPTED" and MANIFEST["accepted"]["by"] == "Project Owner"


# --- F14: malformed weather answers ----------------------------------------------


def shifted(seconds):
    def edit(p):
        for location in p:
            location["hourly"]["time"] = [t + seconds for t in location["hourly"]["time"]]

    return edit


def shortened(p):
    for location in p:
        for name, column in location["hourly"].items():
            location["hourly"][name] = column[:-24]


MALFORMED = {
    "location is null": lambda p: p.__setitem__(1, None),
    "first location is null": lambda p: p.__setitem__(0, None),
    "hourly is null": lambda p: p[1].__setitem__("hourly", None),
    "no units": lambda p: p[1].pop("hourly_units"),
    "no longitude": lambda p: p[1].pop("longitude"),
    "no elevation": lambda p: p[1].pop("elevation"),
    "longitude NaN": lambda p: p[1].__setitem__("longitude", float("nan")),
    "latitude infinite": lambda p: p[1].__setitem__("latitude", float("inf")),
    "elevation NaN": lambda p: p[1].__setitem__("elevation", float("nan")),
    "longitude is text": lambda p: p[1].__setitem__("longitude", "77"),
    "longitude is a flag": lambda p: p[1].__setitem__("longitude", True),
    "value NaN": lambda p: p[1]["hourly"]["temperature_2m"].__setitem__(3, float("nan")),
    "column is a number": lambda p: p[1]["hourly"].__setitem__("temperature_2m", 4),
    "column is text": lambda p: p[1]["hourly"].__setitem__("snowfall", "x"),
    "times are text": lambda p: p[0]["hourly"].__setitem__("time", "now"),
    "absurd times": shifted(3600 * 10**9),
    "a year early": shifted(-365 * 86400),
    "one hour late": shifted(3600),
    "a day short": shortened,
}


@pytest.mark.parametrize("name", MALFORMED)
def test_a_malformed_answer_is_refused_with_a_label(name):
    payload = copy.deepcopy(PAYLOAD)
    MALFORMED[name](payload)
    with pytest.raises(WeatherError) as refused:
        normalise(payload, POINTS, CONFIG["replay"], PERIOD)
    assert refused.value.code.isupper()


@pytest.mark.parametrize("points", [[{}], [{"weather_point_id": "X", "lon": "a", "lat": 1}]])
def test_a_malformed_request_side_is_labelled_too(points):
    with pytest.raises(WeatherError):
        normalise(PAYLOAD[:1], points, CONFIG["replay"])


def test_the_stored_answer_still_passes():
    assert normalise(PAYLOAD, POINTS, CONFIG["replay"], PERIOD) == SNAPSHOT


# --- F15: the road manifest ------------------------------------------------------


def route_copy(tmp_path, edit):
    shutil.copytree(ROUTES / ASSET.version, tmp_path / ASSET.version)
    shutil.copy(ROUTES / "current.json", tmp_path / "current.json")
    path = tmp_path / ASSET.version / "manifest.json"
    manifest = json.loads(path.read_text(encoding="utf-8"))
    edit(manifest)
    path.write_text(json.dumps(manifest), encoding="utf-8")
    return tmp_path


ROUTE_EDITS = {
    "a town moved": lambda m: m["measurements"]["waypoints"][1].update(road_lon_lat=[0, 0]),
    "a town re-measured": lambda m: m["measurements"]["waypoints"][1].update(chainage_m=1.0),
    "a town dropped": lambda m: m["measurements"]["waypoints"].pop(),
    "a failed check": lambda m: m["checks"][0].update(passed=False),
    "a check passed by text": lambda m: m["checks"][0].update(passed="yes"),
    "no checks": lambda m: m.update(checks=[]),
    "another length": lambda m: m["measurements"].update(route_length_m=1.0),
    "fewer segments": lambda m: m["measurements"].update(segments=1),
}


@pytest.mark.parametrize("name", ROUTE_EDITS)
def test_an_altered_road_manifest_is_refused(tmp_path, name):
    root = route_copy(tmp_path, ROUTE_EDITS[name])
    with pytest.raises(RouteError, match="not the pinned one"):
        current_route(root)
    with pytest.raises(RouteError):  # And on its own, without the pin.
        load_route(root / ASSET.version)


def test_an_edit_the_content_checks_cannot_see_is_caught_by_the_pin(tmp_path):
    root = route_copy(tmp_path, lambda m: m["roads"][0].update(tags={}))
    load_route(root / ASSET.version)  # The road itself is unchanged.
    with pytest.raises(RouteError, match="not the pinned one"):
        current_route(root)


@pytest.mark.parametrize("pointer", ['{"route_version": "x"}', "{}", "not json"])
def test_a_route_pointer_without_a_checksum_is_refused(tmp_path, pointer):
    (tmp_path / "current.json").write_text(pointer, encoding="utf-8")
    with pytest.raises(RouteError):
        current_route(tmp_path)


def test_towns_are_read_from_the_checksummed_road():
    stated = {w["waypoint_id"]: tuple(w["road_lon_lat"]) for w in ASSET.manifest["measurements"]["waypoints"]}
    assert ASSET.places == stated


# --- L8 and L3 --------------------------------------------------------------------


def test_the_road_manifest_records_its_build_settings():
    assert ASSET.manifest["build_settings_sha256"] == settings_digest(CORRIDOR)
    assert settings_digest({**CORRIDOR, "sample_spacing_m": 251}) != settings_digest(CORRIDOR)


@pytest.mark.parametrize("pace", [28, 14, 40])
def test_the_arithmetic_uses_the_displayed_pace(monkeypatch, pace):
    monkeypatch.setattr(timing, "PACE_KMH", pace)
    assert timing.elapsed(2 * pace * 1_000_000) == timedelta(hours=1)  # pace km, in half-millimetres


# --- F7: what a notice says decides the trace identity ----------------------------


def trace_ids(*records, **overrides):
    result = run(context(("B", "20:00", "20:01", Tier.HIGH), records=records, **overrides))
    return [t["trace_id"] for t in result["traces"]]


NOTICE = record(RecordKind.OPEN, end="23:00")


@pytest.mark.parametrize(
    "change",
    [
        {"text": "other words"},
        {"confirmed": at("06:00")},
        {"published": at("06:00")},
        {"end": at("22:00")},
        {"authority": "Another"},
        {"reference": "fixture://other"},
        {"superseded_by": ("later",)},
    ],
)
def test_changed_notice_content_changes_the_trace_ids(change):
    assert set(trace_ids(NOTICE)).isdisjoint(trace_ids(replace(NOTICE, **change)))


def test_the_same_notice_gives_the_same_trace_ids():
    twin = replace(NOTICE, segment_ids=frozenset(["B", "A"]))
    assert trace_ids(NOTICE) == trace_ids(twin)
    assert record_digest(NOTICE) == record_digest(twin)


def test_a_notice_that_becomes_usable_changes_the_trace_ids():
    """Dated 09:01 and asked about at 09:00, then 09:02: only its standing differs (LIVE)."""
    later = replace(NOTICE, published=at("09:01"), confirmed=at("09:01"), provenance=Provenance.REAL)
    live = context(
        ("B", "20:00", "20:01", Tier.HIGH), records=(later,), mode="LIVE",
        provenance=Provenance.REAL, ruleset_publishable=True,
    )
    trip = TripInputs("START", "END", at("09:30"), 120, 90, "UNSPECIFIED")
    before, after = (assess(replace(live, evaluated_at=at(t)), trip) for t in ("09:00", "09:02"))
    assert (before["access_summary"], after["access_summary"]) == ("UNKNOWN", "OPEN")
    assert {t["trace_id"] for t in before["traces"]}.isdisjoint(t["trace_id"] for t in after["traces"])


def test_record_digest_is_a_hash_of_every_field():
    assert len(record_digest(NOTICE)) == len(hashlib.sha256(b"").hexdigest())
