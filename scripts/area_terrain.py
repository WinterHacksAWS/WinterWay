"""Height and horizon at the middle of every road piece of an area (AP-05).

    python -m scripts.area_terrain [--area himachal] [--workers 4]

Uses the stored road's method and settings (scripts/terrain.py: 5 degree steps, 30 m to 8,000 m, every
10 m), with neighbouring tiles joined so that rays cross tile edges. Reads the tiles that
scripts/fetch_area.py listed, refusing any whose checksum changed. Writes one resumable file per tile to
build/any-route/terrain/<area>/; a finished tile is not computed again.
"""

import argparse
import gzip
import hashlib
import json
import math
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from scripts.area_roads import BUILD, SETTINGS
from scripts.fetch_area import TILES, tile_name
from scripts.terrain import WGS84, Mosaic, Surface, horizon, require_checksum

PAD = 400  # pixels of border from each neighbour: more than 8.1 km at these latitudes
NOT_FILLED = 2
E7 = 10_000_000


def whole(value: float, scale: int) -> int | None:
    return None if np.isnan(value) else int(round(float(value) * scale))


def code(value: float) -> int:
    """A mask code, or 0 where the mask has no value."""
    return 0 if np.isnan(value) else int(value)


def checked_tiles(area_id: str) -> dict[tuple[int, int], dict[str, Path]]:
    listed = json.loads((BUILD / f"{area_id}-terrain-sources.json").read_text(encoding="utf-8"))["tiles"]
    found = {}
    for tile in listed:
        paths = {}
        for layer, entry in tile["files"].items():
            path = TILES / entry["url"].rsplit("/", 1)[-1]
            require_checksum(path, entry["sha256"])
            paths[layer] = path
        found[(tile["lat"], tile["lon"])] = paths
    return found


def mosaics(tiles: dict, lat: int, lon: int) -> dict[str, Mosaic]:
    out = {}
    for layer in ("DEM", "FLM", "EDM", "HEM"):
        neighbours = {
            (dr, dc): tiles.get((lat - dr, lon + dc), {}).get(layer)
            for dr in (-1, 0, 1) for dc in (-1, 0, 1)
        }
        out[layer] = Mosaic.join(tiles[(lat, lon)][layer], neighbours, PAD)
    return out


def measure(layers: dict[str, Surface], lon: float, lat: float) -> list:
    """One row: height, error, filling and editing codes, 72 angles and which obstructions are patched."""
    surface, filling, editing, error = (layers[k] for k in ("DEM", "FLM", "EDM", "HEM"))
    found = horizon(surface, lon, lat)
    there_lon, there_lat, _ = WGS84.fwd(
        np.full(len(found.azimuths), lon), np.full(len(found.azimuths), lat), found.azimuths, found.distances,
    )
    patched = filling.nearest(there_lon, there_lat) != NOT_FILLED
    return [
        whole(float(surface.at(lon, lat)), 100),
        whole(float(error.nearest(lon, lat)), 100),
        code(float(filling.nearest(lon, lat))),
        code(float(editing.nearest(lon, lat))),
        [whole(angle, 100) for angle in found.angles],
        "".join("?" if np.isnan(a) else "1" if p else "0" for a, p in zip(found.angles, patched)),
    ]


def run_tile(args) -> tuple[str, int, float]:
    area_id, tiles, lat, lon, positions, out = args
    started = time.time()
    layers = mosaics(tiles, lat, lon)
    rows = {f"{x},{y}": measure(layers, x / E7, y / E7) for x, y in positions}
    data = json.dumps({"tile": tile_name(lat, lon), "rows": rows}, sort_keys=True, separators=(",", ":")).encode()
    out.parent.mkdir(parents=True, exist_ok=True)
    part = out.with_suffix(".part")
    part.write_bytes(gzip.compress(data, mtime=0))
    part.replace(out)
    return tile_name(lat, lon), len(positions), time.time() - started


def tile_file(area_id: str, lat: int, lon: int) -> Path:
    return BUILD / "terrain" / area_id / f"{tile_name(lat, lon)}.json.gz"


def load_rows(area_id: str, positions: list[tuple[int, int]]) -> dict[tuple[int, int], list]:
    """The stored rows for these positions. A position without one is missing from the answer."""
    found = {}
    for path in sorted((BUILD / "terrain" / area_id).glob("*.json.gz")):
        for key, row in json.loads(gzip.decompress(path.read_bytes()))["rows"].items():
            x, y = key.split(",")
            found[(int(x), int(y))] = row
    return {p: found[p] for p in positions if p in found}


def middles_of(area_id: str) -> list[tuple[int, int]]:
    from scripts.area_network import build_network
    from scripts.area_places import cell_lines, middle

    extract = json.loads(gzip.decompress((BUILD / f"{area_id}-osm.json.gz").read_bytes()))
    road = SETTINGS["road"]
    network, _ = build_network(
        area_id, extract["ways"], extract["outline"]["rings"], road["classes"], road["cell_m"],
        SETTINGS["limits"]["area_margin_m"],
    )
    return [tuple(round(v * E7) for v in middle(line)) for line in cell_lines(network)]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--area", default="himachal")
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    tiles = checked_tiles(args.area)
    positions = sorted(set(middles_of(args.area)))
    by_tile: dict[tuple[int, int], list] = {}
    for x, y in positions:
        by_tile.setdefault((math.floor(y / E7), math.floor(x / E7)), []).append((x, y))
    jobs = []
    for (lat, lon), chosen in sorted(by_tile.items()):
        if (lat, lon) not in tiles:
            print("no tile for", tile_name(lat, lon), len(chosen), "positions", flush=True)
            continue
        out = tile_file(args.area, lat, lon)
        if out.exists():
            done = json.loads(gzip.decompress(out.read_bytes()))["rows"]
            if all(f"{x},{y}" in done for x, y in chosen):
                print("already done", out.name, flush=True)
                continue
        jobs.append((args.area, tiles, lat, lon, chosen, out))
    print(len(positions), "positions in", len(by_tile), "tiles;", len(jobs), "to compute", flush=True)
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        for name, count, seconds in pool.map(run_tile, jobs):
            print(name, count, "positions", round(seconds), "s", flush=True)
    digest = hashlib.sha256()
    for path in sorted((BUILD / "terrain" / args.area).glob("*.json.gz")):
        digest.update(path.read_bytes())
    print("terrain rows ready", digest.hexdigest())


if __name__ == "__main__":
    main()
