"""The area forecast job (AP-14; AT-14, AT-15), against the in-memory store and a STAND-IN provider.

The provider is faked: its answers are INVENTED values in the shape of Open-Meteo's (tests/area_testing.py).
No test calls the network or AWS. The real area in data/areas gives 537 points in 11 batches; the tiny
made-up area gives one batch.
"""

import json
import socket
from datetime import UTC, datetime, timedelta
from urllib.parse import parse_qs, urlsplit

import pytest

from backend.api.contract import validator
from backend.io import area_snapshot
from backend.io.area_asset import current_area, load_settings
from backend.io.aws_store import area_keys
from backend.io.store import MemoryStore
from backend.jobs import area_handler
from backend.jobs.area_ingest import (
    area_health, area_ingest, area_points, folder_of, object_key, pause_seconds, read_stored,
)
from backend.jobs.ingest import DUPLICATE_SLOT, FAILED, LIVE, PUBLISHED, SUPERSEDED, FetchError
from tests.area_testing import invented_payload
from tests.make_tiny_area import FIXTURE
from tests.pilot_cases import ROOT

SETTINGS = load_settings()
CLASSES = tuple(SETTINGS["road"]["classes"])
SLOT = datetime(2026, 12, 19, 3, 0, tzinfo=UTC)
FETCHED = SLOT + timedelta(minutes=12)
HEALTH = validator("LivePipelineHealth")


def meta(started: datetime) -> bytes:
    return json.dumps({
        "last_run_initialisation_time": int(started.timestamp()),
        "last_run_availability_time": int((started + timedelta(hours=5)).timestamp()),
        "update_interval_seconds": 21600,
    }).encode()


class Provider:
    """A stand-in for Open-Meteo. Answers each forecast address for exactly the points it asks for.

    `runs`: run start times given in turn by the metadata addresses (the last repeats).
    `broken`: forecast call numbers (from 0) that fail; `drop`: forecast call numbers whose answer lacks a point.
    """

    def __init__(self, runs=(SLOT - timedelta(hours=6),), broken=(), drop=(), fetched=FETCHED):
        # A run is available 5 hours after it starts, so these runs were out before the fetch.
        self.runs, self.broken, self.drop, self.fetched = list(runs), set(broken), set(drop), fetched
        self.forecasts = 0
        self.meta_calls = 0
        self.addresses: list[str] = []

    def __call__(self, url: str) -> bytes:
        self.addresses.append(url)
        if url in LIVE["run_metadata"]:
            index = min(self.meta_calls // len(LIVE["run_metadata"]), len(self.runs) - 1)
            self.meta_calls += 1
            return meta(self.runs[index])
        call, self.forecasts = self.forecasts, self.forecasts + 1
        if call in self.broken:
            raise FetchError("HTTP_ERROR", status=500, transient=False)
        query = parse_qs(urlsplit(url).query)
        lats = [float(v) for v in query["latitude"][0].split(",")]
        lons = [float(v) for v in query["longitude"][0].split(",")]
        points = [{"lon": lon, "lat": lat} for lon, lat in zip(lons, lats)]
        answer = json.loads(invented_payload(points, self.fetched))
        if call in self.drop:
            answer = answer[:-1]
        return json.dumps(answer).encode()


@pytest.fixture(scope="module")
def real():
    if not (ROOT / "data" / "areas" / "current.json").exists():
        pytest.skip("no built area in data/areas")
    return current_area(ROOT / "data" / "areas", CLASSES)


@pytest.fixture(scope="module")
def tiny():
    return current_area(FIXTURE, CLASSES)


def run(store, area, provider, slot=SLOT, fetched=FETCHED, waits=None):
    return area_ingest(
        store, area, SETTINGS, scheduled=slot, now=lambda: fetched, fetch=provider,
        sleep=(waits.append if waits is not None else lambda s: None), attempts=1,
    )


def test_every_point_in_batches_of_50_under_600_a_minute(real):
    store, provider, waits = MemoryStore(), Provider(), []
    result = run(store, real, provider, waits=waits)
    assert result.outcome == PUBLISHED
    forecasts = [a for a in provider.addresses if a not in LIVE["run_metadata"]]
    assert len(forecasts) == 11 and all(len(parse_qs(urlsplit(a).query)["latitude"][0].split(",")) <= 50 for a in forecasts)
    assert waits == [pause_seconds(SETTINGS)] * 10 and pause_seconds(SETTINGS) == 5.0  # 50 points every 5 s = 600 a minute
    assert provider.meta_calls == 2 * len(LIVE["run_metadata"])  # before and after
    pointer = store.read_pointer()
    assert pointer.folder.startswith(f"{real.version}/") and pointer.slot_id == "2026-12-19T03:00:00Z"
    manifest, payloads = read_stored(store, real.area_id, pointer.folder, pointer.manifest_sha256)
    assert manifest["area_version"] == real.version and len(manifest["points"]) == 537
    assert sorted(store.keys()) == sorted(object_key(real.area_id, pointer.folder, f) for f in [*(b["file"] for b in manifest["batches"]), "manifest.json"])
    assert all(key.startswith(f"areas/{real.area_id}/") for key in store.keys())


def test_the_published_forecast_answers_a_trip_on_the_area(tiny, tmp_path):
    """The stored objects, written out as data/area-forecasts, are what the API reads."""
    store = MemoryStore()
    assert run(store, tiny, Provider()).outcome == PUBLISHED
    pointer = store.read_pointer()
    manifest, payloads = read_stored(store, tiny.area_id, pointer.folder, pointer.manifest_sha256)
    root = tmp_path / area_snapshot.FOLDER / tiny.area_id
    area_snapshot.publish(root, payloads, manifest)
    stored, snapshot = area_snapshot.current(root)
    assert stored == manifest and len(snapshot["points"]) == len(tiny.points)


@pytest.mark.parametrize(("provider", "code"), [
    (lambda: Provider(broken={6}), "HTTP_ERROR"),  # one failed batch
    (lambda: Provider(drop={3}), None),  # one batch lacks a point
    # A new run during the first fetch and again during the second: each round reads the runs before and after.
    (lambda: Provider(runs=[SLOT - timedelta(hours=6, minutes=m) for m in (0, -10, -20, -30)]), "MODEL_RUN_CHANGED"),
])
def test_a_failure_leaves_the_old_forecast_in_place(real, provider, code):
    """AT-15: one failed batch, a missing point and a model run that keeps changing publish nothing."""
    store = MemoryStore()
    earlier = FETCHED - timedelta(hours=3)
    assert run(store, real, Provider(runs=[SLOT - timedelta(hours=9)], fetched=earlier), slot=SLOT - timedelta(hours=3), fetched=earlier).outcome == PUBLISHED
    before, objects = store.read_pointer(), set(store.keys())
    result = run(store, real, provider())
    assert result.outcome == FAILED and (code is None or result.error_code == code), result.error_code
    assert store.read_pointer() == before
    assert store.read_status().status == "FAILED"
    assert not any(key.endswith("manifest.json") for key in set(store.keys()) - objects)


def test_a_run_that_changes_once_starts_again_and_publishes(real):
    provider = Provider(runs=[SLOT - timedelta(hours=6), SLOT - timedelta(hours=5, minutes=50)])
    result = run(MemoryStore(), real, provider)
    assert result.outcome == PUBLISHED
    assert provider.forecasts == 22  # every batch twice: never joined across two runs


def test_a_late_older_run_and_a_repeated_slot_change_nothing(tiny):
    store = MemoryStore()
    later = FETCHED + timedelta(hours=3)
    assert run(store, tiny, Provider(fetched=later), slot=SLOT + timedelta(hours=3), fetched=later).outcome == PUBLISHED
    newer = store.read_pointer()
    provider = Provider()
    assert run(store, tiny, provider).outcome == SUPERSEDED and provider.addresses == []
    assert run(store, tiny, Provider(), slot=SLOT + timedelta(hours=3)).outcome == DUPLICATE_SLOT
    assert store.read_pointer() == newer


def test_the_area_s_status_is_its_own(tiny, real):
    store = MemoryStore()
    assert area_health(store, FETCHED, tiny.version)["status"] == "UNAVAILABLE"
    run(store, tiny, Provider())
    health = area_health(store, FETCHED + timedelta(minutes=5), tiny.version)
    HEALTH.validate(health)
    assert health["status"] == "OK"
    assert area_health(store, FETCHED + timedelta(minutes=5), real.version)["status"] == "UNAVAILABLE"  # another area version


def test_the_area_has_its_own_items():
    assert area_keys("himachal") == ("AREA#himachal#POINTER", "AREA#himachal#ATTEMPT")


def test_no_forecast_value_or_address_is_logged(tiny, caplog):
    caplog.set_level("DEBUG")
    provider = Provider()
    run(MemoryStore(), tiny, provider)
    text = caplog.text
    assert "latitude" not in text and "temperature" not in text
    assert all(f"{p['lat']:.4f}" not in text for p in area_points(tiny))


def test_the_handler_runs_the_job_with_the_bundled_area(tmp_path, monkeypatch):
    shutil = __import__("shutil")
    shutil.copytree(FIXTURE, tmp_path / "areas")
    area_handler._areas.clear()
    store = MemoryStore()
    environ = {"WW_BUCKET": "b", "WW_TABLE": "t", "WW_STATIC_DATA": str(tmp_path)}
    answer = area_handler.run({"scheduled_time": "2026-12-19T03:00:00Z"}, environ=environ, store=store,
                              fetch=Provider(), now=lambda: FETCHED, sleep=lambda s: None)
    assert answer["outcome"] == PUBLISHED and answer["provider_calls"] == 1 + 2 * len(LIVE["run_metadata"])
    assert area_handler.run({"time": "not a time"}, environ=environ, store=store)["error_code"] == "INVALID_EVENT"
    area_handler._areas.clear()
    broken = {**environ, "WW_STATIC_DATA": str(tmp_path / "missing")}
    assert area_handler.run({"scheduled_time": "2026-12-19T06:00:00Z"}, environ=broken, store=store)["error_code"] == "AREA_UNAVAILABLE"
    area_handler._areas.clear()


def test_nothing_reaches_the_network(tiny, monkeypatch):
    def refuse(*args, **kwargs):
        raise AssertionError("a network call was made")

    monkeypatch.setattr(socket, "create_connection", refuse)
    assert run(MemoryStore(), tiny, Provider()).outcome == PUBLISHED


def test_object_keys_never_leave_the_area_prefix(tiny):
    manifest = {"area_version": tiny.version, "snapshot_id": "s", "fetched_utc": "2026-12-19T03:12:00Z"}
    assert object_key("tiny", folder_of(manifest), "batch-000.json") == f"areas/tiny/{tiny.version}/s/2026-12-19T031200Z/batch-000.json"
