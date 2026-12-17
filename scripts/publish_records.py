"""Publish a record set: python -m scripts.publish_records <file.json>

Checks the file against the current road, stores it under data/evidence by its
content and points data/evidence/current.json at it. Earlier sets are kept.
"""

import json
import sys
from pathlib import Path

from backend.io.records import current_records, parse_records, version_of
from backend.io.route_asset import current_route
from scripts.common import ROOT, ROUTES, sha256

EVIDENCE_SETS = ROOT / "data" / "evidence"


def publish(data: bytes, root: Path, segment_ids: set[str]) -> str:
    records = parse_records(data, segment_ids)
    version = version_of(data)
    folder = root / version
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "records.json").write_bytes(data)
    pointer = json.dumps({"evidence_version": version, "sha256": sha256(data)}, indent=2) + "\n"
    (root / "current.json").write_text(pointer, encoding="utf-8", newline="\n")
    current_records(root, segment_ids)
    print(version, len(records), "records")
    return version


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit("usage: python -m scripts.publish_records <file.json>")
    asset = current_route(ROUTES)
    publish(Path(sys.argv[1]).read_bytes(), EVIDENCE_SETS, {s.segment_id for s in asset.route.segments})


if __name__ == "__main__":
    main()
