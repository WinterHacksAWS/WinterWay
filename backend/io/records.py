"""The stored, versioned set of official notices (PRD 9.1, 10).

Every notice ever loaded stays in its set: expiry and replacement never delete
or edit one. A set is named by its content and pinned by current.json. There is
no live source, so the published set is empty (owner decision D12) and the app
says road access is unverified.
"""

import hashlib
import json
import re
from dataclasses import replace
from datetime import datetime, timedelta
from pathlib import Path

from backend.domain.models import (
    Direction,
    OfficialRecord,
    Provenance,
    RecordKind,
    SpatialMatch,
    VehicleEffect,
    Verification,
)

FORMAT = "ww.records.v1"
_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}", re.ASCII)
_FIELDS = {
    "record_id", "kind", "authority", "reference", "text", "published_utc", "confirmed_utc", "start_utc",
    "end_utc", "provenance", "ingested_utc", "segment_ids", "direction", "vehicle_applicability",
    "vehicle_effects", "superseded_by", "spatial_match", "verification", "time_interpretation",
}


# E6, AP-13: a notice may also name the OpenStreetMap road pieces it covers, so that it applies to every
# trip over them. It still names the stored road's stretches, so the stored set is read as before.
_OPTIONAL = {"osm_way_ids"}
AREA_MATCH_FORMAT = "ww.records-area.v1"


class RecordsError(ValueError):
    """The record set is missing, altered or holds a notice that cannot be used."""


def version_of(data: bytes) -> str:
    return f"evidence-{hashlib.sha256(data).hexdigest()[:12]}"


def current_records(root: Path, segment_ids: set[str]) -> tuple[str, tuple[OfficialRecord, ...]]:
    """The pinned set: its version and every notice in it."""
    try:
        pointer = json.loads((root / "current.json").read_text(encoding="utf-8"))
        version, pin = pointer["evidence_version"], pointer["sha256"]
        data = (root / version / "records.json").read_bytes()
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise RecordsError(f"no pinned record set can be read ({type(error).__name__})") from error
    if hashlib.sha256(data).hexdigest() != pin or version_of(data) != version:
        raise RecordsError(f"{version} is not the pinned record set")
    return version, parse_records(data, segment_ids)


def parse_records(data: bytes, segment_ids: set[str]) -> tuple[OfficialRecord, ...]:
    """Every notice, checked. One bad notice refuses the whole set."""
    try:
        content = json.loads(data)
        if content["format"] != FORMAT:
            raise RecordsError("unknown record format")
        records = tuple(_record(r, segment_ids) for r in content["records"])
    except RecordsError:
        raise
    except (AttributeError, KeyError, TypeError, ValueError) as error:
        raise RecordsError(f"a notice cannot be read ({type(error).__name__}: {error})") from error
    _check_links(records)
    return records


def _record(raw: dict, segment_ids: set[str]) -> OfficialRecord:
    if set(raw) - _OPTIONAL != _FIELDS:
        raise RecordsError(f"a notice has missing or unknown fields: {sorted((set(raw) - _OPTIONAL) ^ _FIELDS)}")
    record_id = raw["record_id"]
    ways = raw.get("osm_way_ids", [])
    if not (isinstance(ways, list) and all(type(w) is int and w > 0 for w in ways) and len(set(ways)) == len(ways)):
        raise RecordsError(f"{record_id}: osm_way_ids must be distinct OpenStreetMap way numbers")

    def need(condition: bool, why: str) -> None:
        if not condition:
            raise RecordsError(f"{record_id}: {why}")

    need(isinstance(record_id, str) and bool(_ID.fullmatch(record_id)), "unusable record ID")
    for field in ("authority", "reference", "text", "time_interpretation"):
        need(isinstance(raw[field], str) and bool(raw[field].strip()), f"{field} is empty")
    covered = raw["segment_ids"]
    need(bool(covered) and len(set(covered)) == len(covered) and set(covered) <= segment_ids,
         "segments must be distinct segments of the road")
    start, end = _instant(raw["start_utc"]), raw["end_utc"] and _instant(raw["end_utc"])
    need(end is None or start < end, "ends before it starts")
    need(end is not None or "no end" in raw["time_interpretation"].lower(),
         "without an end time, say that the source gives no end")
    provenance, verification = Provenance(raw["provenance"]), Verification(raw["verification"])
    need(provenance is not Provenance.SIMULATED or verification is Verification.UNVERIFIED,
         "a simulated notice is never verified")
    groups = tuple((g["vehicle_class"], VehicleEffect(g["effect"])) for g in raw["vehicle_applicability"])
    need(len({name for name, _ in groups}) == len(groups), "a vehicle group is listed twice")
    replaced_by = tuple(raw["superseded_by"])
    need(len(set(replaced_by)) == len(replaced_by), "a replacement is listed twice")
    return OfficialRecord(
        record_id=record_id,
        kind=RecordKind(raw["kind"]),
        segment_ids=frozenset(covered),
        start=start,
        end=end,
        published=_instant(raw["published_utc"]),
        confirmed=_instant(raw["confirmed_utc"]),
        authority=raw["authority"],
        reference=raw["reference"],
        text=raw["text"],
        provenance=provenance,
        ingested=_instant(raw["ingested_utc"]),
        time_interpretation=raw["time_interpretation"],
        spatial_match=SpatialMatch(raw["spatial_match"]),
        verification=verification,
        direction=Direction(raw["direction"]) if raw["direction"] is not None else None,
        vehicle_effects={k: VehicleEffect(v) for k, v in raw["vehicle_effects"].items()},
        vehicle_groups=groups,
        superseded_by=replaced_by,
    )


def _check_links(records: tuple[OfficialRecord, ...]) -> None:
    by_id = {r.record_id: r for r in records}
    if len(by_id) != len(records):
        raise RecordsError("record IDs repeat")
    for record in records:
        seen, pending = set(), list(record.superseded_by)
        while pending:
            new_id = pending.pop()
            if new_id not in by_id:
                raise RecordsError(f"{record.record_id} is replaced by {new_id}, which is not in the set")
            if new_id == record.record_id:
                raise RecordsError(f"{record.record_id} replaces itself through a chain")
            if new_id not in seen:
                seen.add(new_id)
                pending.extend(by_id[new_id].superseded_by)


def _instant(text: str) -> datetime:
    instant = datetime.fromisoformat(text.replace("Z", "+00:00"))
    if instant.utcoffset() != timedelta(0):
        raise ValueError("times are UTC")
    return instant


def area_matches(content: dict, records_data: bytes, area) -> dict:
    """Match every notice of a set to the road pieces of an area version, by the OSM ways it names.

    Written beside the set when it is published (scripts/publish_records.py), one file per area version.
    """
    ways = {}
    for raw in json.loads(records_data)["records"]:
        ways[raw["record_id"]] = set(raw.get("osm_way_ids", []))
    network = area.network
    cells = {record_id: [c for c in range(network.cells) if network.way[c] in named] for record_id, named in ways.items()}
    return {
        "format": AREA_MATCH_FORMAT,
        "evidence_version": content["evidence_version"],
        "area_version": area.version,
        "matches": {record_id: {"osm_way_ids": sorted(ways[record_id]), "cells": found} for record_id, found in sorted(cells.items())},
    }


def area_records(root: Path, evidence_version: str, records: tuple[OfficialRecord, ...], area, path, asset) -> tuple[OfficialRecord, ...]:
    """The notices that cover an area road, named by the road's own stretches (AR-14).

    A set with notices must carry its match for this area version, or nothing is answered: a notice is
    never skipped quietly. A notice given for one direction of the stored road applies to both directions
    of an area road, because the stored road's directions do not carry over (the safer reading).
    """
    if not records:
        return ()
    file = root / evidence_version / "areas" / f"{area.version}.json"
    try:
        content = json.loads(file.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise RecordsError(f"{evidence_version} has no match for {area.version}") from error
    if (content.get("format"), content.get("evidence_version"), content.get("area_version")) != (
        AREA_MATCH_FORMAT, evidence_version, area.version,
    ):
        raise RecordsError(f"the match beside {evidence_version} is for other data")
    matches = content.get("matches", {})
    if set(matches) != {r.record_id for r in records}:
        raise RecordsError(f"the match beside {evidence_version} does not list every notice")
    unplaced = sorted(r.record_id for r in records if not matches[r.record_id].get("osm_way_ids"))
    if unplaced:
        # A notice that names no OSM way can't be placed on an area road, so no area trip is answered
        # (AT-16: a notice is never skipped quietly). The stored trip still uses it.
        raise RecordsError(f"{len(unplaced)} notice(s) of {evidence_version} name no OSM way")
    stretch_of = {cell: sample.segment_id for cell, sample in zip(path.cells, asset.samples)}
    found = []
    for record in records:
        stretches = frozenset(stretch_of[c] for c in matches[record.record_id]["cells"] if c in stretch_of)
        if stretches:
            found.append(replace(record, segment_ids=stretches, direction=None, direction_stated=None))
    return tuple(found)
