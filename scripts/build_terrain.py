"""Store the horizon around every road sample: python -m scripts.build_terrain

Reads the Copernicus tile and its quality masks from data/raw, refusing any file
whose checksum differs from data/terrain/source-manifest.json. Downloads
nothing. Writes data/terrain/<version>/terrain.json and points
data/terrain/current.json at it. All values are whole numbers, so rebuilding
from the same files gives the same bytes.
"""

import json

import numpy as np

from backend.io.route_asset import RouteAsset, current_route, encode
from backend.io.terrain_asset import FORMAT, SETTINGS, UNITS, version_of
from scripts.common import RAW, ROOT, ROUTES, sha256, write_json
from scripts.terrain import TILE, WGS84, Surface, horizon, require_checksum

TERRAIN = ROOT / "data" / "terrain"
NOT_FILLED = 2  # The filling-mask code for an original measured pixel.


def open_layers() -> tuple[dict, dict]:
    """The four recorded files, opened only if their checksums still match."""
    recorded = json.loads((TERRAIN / "source-manifest.json").read_text(encoding="utf-8"))["files"]
    surfaces, checksums = {}, {}
    for layer, entry in recorded.items():
        path = RAW / entry["url"].rsplit("/", 1)[-1]
        if not path.exists():
            raise SystemExit(f"{path.name} is missing. Run python -m scripts.validate_terrain to fetch it.")
        require_checksum(path, entry["sha256"])
        surfaces[layer], checksums[layer] = Surface.open(path), entry["sha256"]
    return surfaces, checksums


def whole(value: float, scale: int) -> int | None:
    return None if np.isnan(value) else int(round(float(value) * scale))


def tunnels(asset: RouteAsset) -> list[dict]:
    """Every stretch the map tags as a tunnel, or names one without tagging it."""
    found = []
    for road in asset.manifest["roads"]:
        tags = road["tags"]
        tagged = tags.get("tunnel", "no") != "no"
        if tagged or "tunnel" in tags.get("name", "").lower():
            found.append(
                {
                    "from_mm": round(road["from_m"] * 1000),
                    "to_mm": round(road["to_m"] * 1000),
                    "name": tags.get("name", ""),
                    "osm_way_id": road["osm_way_id"],
                    "basis": "TAGGED" if tagged else "NAME_ONLY",
                }
            )
    return found


def build(asset: RouteAsset, surfaces: dict, checksums: dict) -> dict:
    surface, filling, editing, error = (surfaces[k] for k in ("DEM", "FLM", "EDM", "HEM"))
    rows, heights = [], {}
    for sample in asset.samples:
        found = horizon(surface, sample.lon, sample.lat)
        there_lon, there_lat, _ = WGS84.fwd(
            np.full(len(found.azimuths), sample.lon), np.full(len(found.azimuths), sample.lat),
            found.azimuths, found.distances,
        )
        patched = filling.nearest(there_lon, there_lat) != NOT_FILLED
        height = float(surface.at(sample.lon, sample.lat))
        rows.append(
            [
                sample.segment_id,
                sample.chainage_mm,
                whole(height, 100),
                int(filling.nearest(sample.lon, sample.lat)),
                int(editing.nearest(sample.lon, sample.lat)),
                whole(float(error.nearest(sample.lon, sample.lat)), 100),
                [whole(angle, 100) for angle in found.angles],
                "".join("?" if np.isnan(a) else "1" if p else "0" for a, p in zip(found.angles, patched)),
            ]
        )
        if not np.isnan(height):
            heights.setdefault(sample.segment_id, []).append((height, sample.weight_mm))
    return {
        "format": FORMAT,
        "route_version": asset.version,
        "tile": TILE,
        "tile_sha256": checksums,
        "settings": SETTINGS,
        "units": UNITS,
        "segment_height_cm": {
            s.segment_id: (
                whole(np.average([h for h, _ in heights[s.segment_id]], weights=[w for _, w in heights[s.segment_id]]), 100)
                if s.segment_id in heights else None
            )
            for s in asset.route.segments
        },
        "samples": rows,
        "tunnels": tunnels(asset),
    }


def main() -> None:
    asset = current_route(ROUTES)
    surfaces, checksums = open_layers()
    data = encode(build(asset, surfaces, checksums))
    version = version_of(data)
    folder = TERRAIN / version
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "terrain.json").write_bytes(data)
    write_json(TERRAIN / "current.json", {"terrain_version": version, "sha256": sha256(data)})
    print(version, len(asset.samples), "samples")


if __name__ == "__main__":
    main()
