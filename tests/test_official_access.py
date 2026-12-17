"""M3 stage 7: superseding, doubtful and expired notices, and the record set (R10).

Every notice here is synthetic. None describes a real road.
"""

import json

import pytest

from backend.domain.access import resolve_access
from backend.domain.models import Direction, SpatialMatch, Verification
from backend.domain.models import RecordKind as Kind
from backend.io.records import RecordsError, current_records, parse_records
from scripts.common import ROOT, ROUTES
from scripts.publish_records import EVIDENCE_SETS, publish
from tests.fixtures.two_segment import ROUTE, at, context, record, run

FORWARD = Direction.INCREASING_CHAINAGE


def access(*records, entry="09:00", exit_="09:10", segment=0, direction=FORWARD):
    ctx = context(records=records)
    return resolve_access(ctx, ROUTE.segments[segment], direction, at(entry), at(exit_), "CAR")


def closure(record_id="closure", **changes):
    return record(Kind.CLOSED, record_id=record_id, **changes)


def opening(record_id="opening", start="08:00", end="18:00", **changes):
    return record(Kind.OPEN, record_id=record_id, start=start, end=end, **changes)


def state(result):
    return result.accessibility.value, result.quality.value


# --- Replacement ----------------------------------------------------------------


def test_a_checked_reopening_replaces_the_closure():
    result = access(closure(superseded_by=("opening",)), opening())
    assert state(result) == ("OPEN", "FRESH")
    assert [r.record_id for r in result.records] == ["closure", "opening"]  # Both are still shown.


def test_without_the_replacement_link_the_closure_stands():
    assert state(access(closure(), opening())) == ("CLOSED", "CONTESTED")


@pytest.mark.parametrize(
    "changes",
    [
        {"verification": Verification.UNVERIFIED},
        {"spatial_match": SpatialMatch.UNCERTAIN},
        {"published": at("23:00")},  # Not issued yet.
        {"confirmed": at("23:00")},
        {"segments": "B"},  # Another part of the road.
        {"direction": Direction.DECREASING_CHAINAGE},
        {"start": "09:05"},  # Takes effect after this segment is entered.
        {"start": "17:00"},
    ],
    ids=["unverified", "uncertain-place", "unpublished", "unconfirmed", "other-segment", "other-way",
         "just-later", "much-later"],
)
def test_a_doubtful_or_later_replacement_leaves_the_closure(changes):
    result = access(closure(superseded_by=("opening",)), opening(**changes))
    assert result.accessibility.value == "CLOSED"
    assert result.blocking


def test_a_replacement_that_has_since_ended_gives_unknown_not_open():
    result = access(closure(superseded_by=("opening",)), opening(end="08:30"))
    assert result.accessibility.value == "UNKNOWN"
    # The replacement is not in force for this passage, but it explains why the closure is not.
    assert [r.record_id for r in result.records] == ["closure", "opening"]


def test_a_chain_of_replacements_is_followed():
    first = closure("first", superseded_by=("second",))
    second = closure("second", superseded_by=("third",))
    result = access(first, second, opening("third"))
    assert result.accessibility.value == "OPEN"
    assert [r.record_id for r in result.records] == ["first", "second", "third"]


def test_a_replaced_closure_that_ended_no_longer_outranks_an_older_opening():
    ended = closure("ended", start="06:00", end="08:30", confirmed=at("08:00"))
    assert access(ended, opening()).accessibility.value == "UNKNOWN"
    correction = opening("correction", confirmed=at("07:30"))
    replaced = closure("ended", start="06:00", end="08:30", confirmed=at("08:00"), superseded_by=("correction",))
    assert access(replaced, correction).accessibility.value == "OPEN"


def test_the_order_records_are_loaded_in_does_not_matter():
    old, new = closure(superseded_by=("opening",)), opening()
    assert access(old, new) == access(new, old)


def test_replacement_is_not_shown_as_contradiction_in_traces():
    result = run(context(records=(closure(superseded_by=("opening",)), opening())))
    qualities = {e["record_id"]: e["quality"] for e in result["official_records"]}
    assert set(qualities) == {"closure", "opening"} and "CONTESTED" not in qualities.values()


# --- Doubtful and expired notices -------------------------------------------------


@pytest.mark.parametrize(
    "changes", [{"verification": Verification.UNVERIFIED}, {"spatial_match": SpatialMatch.UNCERTAIN}]
)
def test_doubtful_openings_prove_nothing_but_doubtful_closures_still_warn(changes):
    assert access(opening(**changes)).accessibility.value == "UNKNOWN"
    assert access(closure(**changes)).accessibility.value == "CLOSED"


def test_the_quality_of_open_comes_from_the_notice_that_verified_it():
    old = opening("old", confirmed=at("00:00"), published=at("00:00"))
    assert state(access(old, opening(), entry="13:00", exit_="13:10")) == ("OPEN", "FRESH")


def test_an_expired_notice_stays_visible_with_its_source():
    result = run(context(records=(closure(start="06:00", end="08:00"),)))
    entries = result["official_records"]
    assert [(e["record_id"], e["reference"], e["provenance"]) for e in entries] == [("closure", "fixture://record", "SIMULATED")]
    assert result["access_summary"] == "UNKNOWN"


# --- The stored set -------------------------------------------------------------

SEGMENTS = {"A", "B"}


def notice(record_id="n-1", **changes):
    return {
        "record_id": record_id, "kind": "CLOSED", "authority": "Fixture authority", "reference": "fixture://n",
        "text": "Synthetic notice", "published_utc": "2026-01-01T00:00:00Z", "confirmed_utc": "2026-01-01T00:00:00Z",
        "start_utc": "2026-01-01T00:00:00Z", "end_utc": "2026-01-01T06:00:00Z", "provenance": "SIMULATED",
        "ingested_utc": "2026-01-01T00:00:00Z", "segment_ids": ["A"], "direction": None,
        "vehicle_applicability": [], "vehicle_effects": {}, "superseded_by": [], "spatial_match": "CERTAIN",
        "verification": "UNVERIFIED", "time_interpretation": "Synthetic times.", **changes,
    }


def encode(*notices):
    return json.dumps({"format": "ww.records.v1", "records": list(notices)}).encode()


def test_a_good_set_is_read_completely():
    records = parse_records(encode(notice(superseded_by=["n-2"]), notice("n-2")), SEGMENTS)
    assert [r.record_id for r in records] == ["n-1", "n-2"] and records[0].superseded_by == ("n-2",)


def test_a_notice_with_no_end_must_say_so():
    with pytest.raises(RecordsError, match="no end"):
        parse_records(encode(notice(end_utc=None)), SEGMENTS)
    open_ended = notice(end_utc=None, time_interpretation="The source gives no end time.")
    assert parse_records(encode(open_ended), SEGMENTS)[0].end is None


@pytest.mark.parametrize(
    "notices",
    [
        [notice(record_id="bad id")],
        [notice(), notice()],
        [notice(superseded_by=["missing"])],
        [notice(superseded_by=["n-1"])],
        [notice(superseded_by=["n-2"]), notice("n-2", superseded_by=["n-1"])],
        [notice(superseded_by=["n-2", "n-2"]), notice("n-2")],
        [notice(segment_ids=[])],
        [notice(segment_ids=["C"])],
        [notice(segment_ids=["A", "A"])],
        [notice(end_utc="2025-12-31T00:00:00Z")],
        [notice(start_utc="2026-01-01T05:30:00+05:30")],
        [notice(start_utc="2026-01-01T00:00:00")],
        [notice(verification="VERIFIED")],  # Simulated notices are never verified.
        [notice(kind="CLEAR")],
        [notice(authority=" ")],
        [notice(reference=None)],
        [notice(extra=1)],
        [{k: v for k, v in notice().items() if k != "verification"}],
        [notice(vehicle_applicability=[{"vehicle_class": "cars", "effect": "BLOCKS"}] * 2)],
        [notice(vehicle_effects={"CAR": "BLOCKS"})],  # No group names it.
    ],
)
def test_one_bad_notice_refuses_the_whole_set(notices):
    with pytest.raises(RecordsError):
        parse_records(encode(*notices), SEGMENTS)


@pytest.mark.parametrize("data", [b"", b"[]", b'{"format": "ww.records.v2", "records": []}', b'{"records": []}'])
def test_other_files_are_refused(data):
    with pytest.raises(RecordsError):
        parse_records(data, SEGMENTS)


def test_published_sets_are_pinned_and_earlier_ones_kept(tmp_path):
    first = publish(encode(notice()), tmp_path, SEGMENTS)
    second = publish(encode(notice(), notice("n-2")), tmp_path, SEGMENTS)
    version, records = current_records(tmp_path, SEGMENTS)
    assert version == second != first and len(records) == 2
    assert (tmp_path / first / "records.json").exists()
    stored = tmp_path / second / "records.json"
    stored.write_bytes(stored.read_bytes().replace(b"CLOSED", b"OPEN"))
    with pytest.raises(RecordsError):
        current_records(tmp_path, SEGMENTS)


def test_the_pointer_pins_the_whole_hash(tmp_path):
    version = publish(encode(notice()), tmp_path, SEGMENTS)
    pointer = tmp_path / "current.json"
    content = json.loads(pointer.read_text(encoding="utf-8"))
    pointer.write_text(json.dumps({**content, "sha256": content["sha256"][:12] + "0" * 52}), encoding="utf-8")
    with pytest.raises(RecordsError, match=version):
        current_records(tmp_path, SEGMENTS)


def test_a_bad_set_is_not_published(tmp_path):
    with pytest.raises(RecordsError):
        publish(encode(notice(segment_ids=["C"])), tmp_path, SEGMENTS)
    with pytest.raises(RecordsError):
        current_records(tmp_path, SEGMENTS)


def test_the_published_set_is_empty():
    """D12: no official feed, so the road is never shown as open."""
    from backend.io.route_asset import current_route

    segment_ids = {s.segment_id for s in current_route(ROUTES).route.segments}
    assert EVIDENCE_SETS == ROOT / "data" / "evidence"
    version, records = current_records(EVIDENCE_SETS, segment_ids)
    assert records == () and version.startswith("evidence-")
