"""Publish a record set: python -m scripts.publish_records <file.json>

Checks the file against the current road, stores it under data/evidence by its
content and points data/evidence/current.json at it. Earlier sets are kept.

E6 (AP-13): a notice may also name the OpenStreetMap ways it covers (`osm_way_ids`). The set is then
matched to the active area too, and the match is saved beside it as areas/<area version>.json, so that the
notice applies to every trip over those roads. A set with notices and no match for the area in use is
refused when an area trip is planned. No real notice may be published before this is in place.
"""

import json
import sys
from pathlib import Path

from backend.io.records import area_matches, current_records, parse_records, version_of
from backend.io.route_asset import current_route
from scripts.common import ROOT, ROUTES, sha256

EVIDENCE_SETS = ROOT / "data" / "evidence"
AREAS = ROOT / "data" / "areas"


def publish(data: bytes, root: Path, segment_ids: set[str], area=None) -> str:
    records = parse_records(data, segment_ids)
    if area is not None:
        unplaced = [raw["record_id"] for raw in json.loads(data)["records"] if not raw.get("osm_way_ids")]
        if unplaced:  # AT-16: every notice must reach area roads too, so it must name its OSM ways.
            raise SystemExit(f"these notices name no osm_way_ids, so area trips could not see them: {unplaced}")
    version = version_of(data)
    match = None
    if area is not None and records:
        match = area_matches({"evidence_version": version}, data, area)
        missed = [record_id for record_id, found in match["matches"].items() if not found["cells"]]
        if missed:  # A wrong or outdated way number would otherwise be dropped quietly on area roads (AT-16).
            raise SystemExit(f"these notices name OSM ways that are on no road of {area.version}: {missed}")
    folder = root / version
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "records.json").write_bytes(data)
    pointer = json.dumps({"evidence_version": version, "sha256": sha256(data)}, indent=2) + "\n"
    (root / "current.json").write_text(pointer, encoding="utf-8", newline="\n")
    current_records(root, segment_ids)
    if match is not None:
        (folder / "areas").mkdir(exist_ok=True)
        text = json.dumps(match, indent=1, sort_keys=True) + "\n"
        (folder / "areas" / f"{area.version}.json").write_text(text, encoding="utf-8", newline="\n")
        print(area.version, sum(1 for m in match["matches"].values() if m["cells"]), "notices on its roads")
    print(version, len(records), "records")
    return version


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit("usage: python -m scripts.publish_records <file.json>")
    asset = current_route(ROUTES)
    area = None
    if (AREAS / "current.json").exists():
        from backend.io.area_asset import current_area, load_settings

        area = current_area(AREAS, tuple(load_settings()["road"]["classes"]))
    publish(Path(sys.argv[1]).read_bytes(), EVIDENCE_SETS, {s.segment_id for s in asset.route.segments}, area)


if __name__ == "__main__":
    main()
