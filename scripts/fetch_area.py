"""Download the files an area is built from, and nothing else (AP-04, AP-05, AD-10).

    python -m scripts.fetch_area [--area himachal] [--roads] [--terrain]

--roads    the dated Geofabrik files that config/areas.json names, checked against their published MD5
--terrain  the Copernicus GLO-30 tiles (surface, filling, editing and height-error layers) within 8.1 km of
           any road of the area, worked out from build/any-route/<area>-osm.json.gz

Files go to data/raw/ (ignored by Git). A file already there is kept, and an interrupted one is resumed.
The tile list, with sizes and SHA-256, is written to build/any-route/<area>-terrain-sources.json.
"""

import argparse
import gzip
import hashlib
import json
import math
import time
import urllib.request
from pathlib import Path

from scripts.area_roads import BUILD, OSM, SETTINGS, area_settings, osm_files
from scripts.common import RAW

TILES = RAW / "copernicus"
TILE_BASE = "https://copernicus-dem-30m.s3.amazonaws.com"
LAYERS = {"DEM": "{t}_DEM/{t}_DEM.tif", "EDM": "{t}_DEM/AUXFILES/{t}_EDM.tif", "FLM": "{t}_DEM/AUXFILES/{t}_FLM.tif", "HEM": "{t}_DEM/AUXFILES/{t}_HEM.tif"}
AGENT = "WinterWay-build/0.1 (offline area build)"
REACH_M = 8100  # The horizon reach of 8 km, and a little more.


def tile_name(lat: int, lon: int) -> str:
    return f"Copernicus_DSM_COG_10_{'N' if lat >= 0 else 'S'}{abs(lat):02d}_00_{'E' if lon >= 0 else 'W'}{abs(lon):03d}_00"


def download(url: str, path: Path, expected_bytes: int | None = None, tries: int = 5) -> None:
    """Resume a partial file; retry with a growing pause."""
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_suffix(path.suffix + ".part")
    for attempt in range(1, tries + 1):
        try:
            have = part.stat().st_size if part.exists() else 0
            request = urllib.request.Request(url, headers={"User-Agent": AGENT, **({"Range": f"bytes={have}-"} if have else {})})
            with urllib.request.urlopen(request, timeout=60) as answer, part.open("ab" if have and answer.status == 206 else "wb") as out:
                while block := answer.read(1 << 20):
                    out.write(block)
            if expected_bytes is not None and part.stat().st_size != expected_bytes:
                raise OSError(f"{path.name}: {part.stat().st_size} bytes, expected {expected_bytes}")
            part.replace(path)
            return
        except OSError as error:
            print(f"  attempt {attempt} for {path.name} failed: {error}", flush=True)
            if attempt == tries:
                raise
            time.sleep(10 * attempt)


def roads(area: dict) -> None:
    for source in area["sources"]:
        if source["url"].endswith(".osm.pbf"):
            path = OSM / source["url"].rsplit("/", 1)[-1]
            if not path.exists():
                download(source["url"], path, source["bytes"])
    osm_files(area)  # Refuses a file whose MD5 differs from the published one.
    print("road files present and checked")


def needed_tiles(area_id: str) -> list[tuple[int, int]]:
    """Tiles within the horizon reach of any point of the area's network, built from the extract."""
    from scripts.area_network import build_network

    extract = json.loads(gzip.decompress((BUILD / f"{area_id}-osm.json.gz").read_bytes()))
    road = SETTINGS["road"]
    network, _ = build_network(
        area_id, extract["ways"], extract["outline"]["rings"], road["classes"], road["cell_m"],
        SETTINGS["limits"]["area_margin_m"],
    )
    points = list(zip(network["nodes"]["lon"], network["nodes"]["lat"]))
    for shape in network["cells"]["shape"]:
        points += [(shape[i], shape[i + 1]) for i in range(0, len(shape), 3)]
    tiles = set()
    for lon_e7, lat_e7 in points:
        lon, lat = lon_e7 / 1e7, lat_e7 / 1e7
        pad_lat = REACH_M / 110_574
        pad_lon = REACH_M / (111_320 * math.cos(math.radians(lat)))
        for x in (lon - pad_lon, lon, lon + pad_lon):
            for y in (lat - pad_lat, lat, lat + pad_lat):
                tiles.add((math.floor(y), math.floor(x)))
    return sorted(tiles)


def terrain(area_id: str) -> None:
    listed = []
    for lat, lon in needed_tiles(area_id):
        name = tile_name(lat, lon)
        files = {}
        for layer, pattern in LAYERS.items():
            relative = pattern.format(t=name)
            url = f"{TILE_BASE}/{relative}"
            path = TILES / relative.rsplit("/", 1)[-1]
            if not path.exists():
                print("downloading", path.name, flush=True)
                download(url, path)
            files[layer] = {"url": url, "bytes": path.stat().st_size, "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
        listed.append({"tile": name, "lat": lat, "lon": lon, "files": files})
        print("tile", name, "ready", flush=True)
    out = {"format": "ww.area-terrain-sources.v1", "area_id": area_id, "product": "Copernicus DEM GLO-30 (DSM)", "tiles": listed}
    BUILD.mkdir(parents=True, exist_ok=True)
    (BUILD / f"{area_id}-terrain-sources.json").write_text(json.dumps(out, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    print(len(listed), "tiles", sum(f["bytes"] for t in listed for f in t["files"].values()) // 1_000_000, "MB")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--area", default="himachal")
    parser.add_argument("--roads", action="store_true")
    parser.add_argument("--terrain", action="store_true")
    args = parser.parse_args()
    area = area_settings(args.area)
    if args.roads or not args.terrain:
        roads(area)
    if args.terrain:
        terrain(args.area)


if __name__ == "__main__":
    main()
