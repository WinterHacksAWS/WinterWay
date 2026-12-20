"""Read the roads, places, passes and state outline of an area from the OpenStreetMap files (AP-04).

    python -m scripts.area_roads [--area himachal]

Reads the dated Geofabrik files that config/areas.json names from data/raw/osm/, refusing any whose MD5
differs from the published one, and writes one compact extract to build/any-route/<area>-osm.json.gz.
Ways that appear in both files are joined by their OSM ID. Downloads nothing (scripts/fetch_area.py does).
"""

import argparse
import gzip
import hashlib
import json
from pathlib import Path

import osmium

from scripts.common import RAW, ROOT

SETTINGS = json.loads((ROOT / "config" / "areas.json").read_text(encoding="utf-8"))
BUILD = ROOT / "build" / "any-route"
OSM = RAW / "osm"
E7 = 10_000_000

ROAD_TAGS = (
    "highway", "oneway", "junction", "access", "motor_vehicle", "motorcar", "vehicle", "area",
    "name", "name:en", "ref", "tunnel", "layer", "bridge",
)
PLACE_TAGS = ("place", "name", "name:en", "name:hi", "alt_name", "old_name", "ele", "mountain_pass", "natural", "population")
PLACE_KINDS = {"city", "town", "village"}


def area_settings(area_id: str) -> dict:
    for area in SETTINGS["areas"]:
        if area["area_id"] == area_id:
            return area
    raise SystemExit(f"no area {area_id} in config/areas.json")


def osm_files(area: dict) -> list[tuple[dict, Path]]:
    found = []
    for source in area["sources"]:
        if not source["url"].endswith(".osm.pbf"):
            continue
        path = OSM / source["url"].rsplit("/", 1)[-1]
        if not path.exists():
            raise SystemExit(f"{path.name} is missing. Run python -m scripts.fetch_area to download it.")
        digest = hashlib.md5()
        with path.open("rb") as handle:
            for block in iter(lambda: handle.read(1 << 22), b""):
                digest.update(block)
        if digest.hexdigest() != source["md5"] or path.stat().st_size != source["bytes"]:
            raise SystemExit(f"{path.name} does not match its published checksum")
        found.append((source, path))
    return found


def keep(tags, names) -> dict:
    return {k: tags[k] for k in names if k in tags}


def read(path: Path, classes: set[str], iso: str, out: dict) -> None:
    """One pass: roads of the given types with their node positions, places, passes and the outline."""
    processor = (
        osmium.FileProcessor(str(path))
        .with_locations()
        .with_areas(osmium.filter.TagFilter(("ISO3166-2", iso)))
        .with_filter(osmium.filter.KeyFilter("highway", "place", "mountain_pass", "ISO3166-2", "natural"))
    )
    for obj in processor:
        tags = obj.tags
        if obj.is_way():
            if tags.get("highway") not in classes or obj.id in out["ways"]:
                continue
            try:
                nodes = [[n.ref, round(n.lon * E7), round(n.lat * E7)] for n in obj.nodes]
            except osmium.InvalidLocationError:
                out["broken_ways"] += 1
                continue
            out["ways"][obj.id] = {"tags": keep(tags, ROAD_TAGS), "nodes": nodes}
        elif obj.is_node():
            pass_ = tags.get("mountain_pass") == "yes" or tags.get("natural") == "saddle"
            if (tags.get("place") in PLACE_KINDS or pass_) and "name" in tags and obj.id not in out["places"]:
                out["places"][obj.id] = {
                    "tags": keep(tags, PLACE_TAGS),
                    "lon_e7": round(obj.location.lon * E7),
                    "lat_e7": round(obj.location.lat * E7),
                }
        elif obj.is_area():
            if tags.get("ISO3166-2") != iso or tags.get("admin_level") != "4" or obj.from_way():
                continue
            rings = []
            for outer in obj.outer_rings():
                rings.append([[round(n.lon * E7), round(n.lat * E7)] for n in outer])
                for inner in obj.inner_rings(outer):
                    rings.append([[round(n.lon * E7), round(n.lat * E7)] for n in inner])
            out["outlines"].append({"relation": obj.orig_id(), "file": path.name, "rings": rings, "name": tags.get("name", "")})


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--area", default="himachal")
    args = parser.parse_args()
    area = area_settings(args.area)
    classes = set(SETTINGS["road"]["classes"])
    out = {"ways": {}, "places": {}, "outlines": [], "broken_ways": 0}
    sources = []
    for source, path in osm_files(area):
        read(path, classes, area["osm_iso_code"], out)
        sources.append({"file": path.name, "md5": source["md5"], "bytes": source["bytes"]})
        print(path.name, len(out["ways"]), "ways", len(out["places"]), "places", len(out["outlines"]), "outlines", flush=True)
    if not out["outlines"]:
        raise SystemExit(f"no closed outline for {area['osm_iso_code']} in the files")
    # The same relation can come from both files; they must agree.
    first = out["outlines"][0]
    for other in out["outlines"][1:]:
        if other["relation"] != first["relation"] or other["rings"] != first["rings"]:
            raise SystemExit("the files hold different outlines for the area")
    extract = {
        "format": "ww.area-osm-extract.v1",
        "area_id": args.area,
        "sources": sources,
        "outline": {"relation": first["relation"], "name": first["name"], "rings": first["rings"]},
        "broken_ways": out["broken_ways"],
        "ways": [[way_id, out["ways"][way_id]["tags"], out["ways"][way_id]["nodes"]] for way_id in sorted(out["ways"])],
        "places": [[node_id, p["tags"], p["lon_e7"], p["lat_e7"]] for node_id, p in sorted(out["places"].items())],
    }
    BUILD.mkdir(parents=True, exist_ok=True)
    data = json.dumps(extract, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    (BUILD / f"{args.area}-osm.json.gz").write_bytes(gzip.compress(data, mtime=0))
    print("extract", len(extract["ways"]), "ways", len(extract["places"]), "places", "sha256", hashlib.sha256(data).hexdigest())


if __name__ == "__main__":
    main()
