"""The prepared data of a supported hill area (E6): its format, its identity and its loader.

An area is built offline by scripts/build_area.py and lives in `data/areas/<area version>/`:

    manifest.json      format, sources with dates, checksums and licences, settings, counts, checks
    network.json.gz    cut points (nodes) and the road pieces between them (cells)
    terrain.bin.gz     for each cell: height, height error, quality codes and 72 horizon angles
    points.json        the forecast points
    places.json        towns, villages and passes with every spelling
    coverage.json      the squares that hold a supported road, for shading the map

`data/areas/current.json` names the active version and pins its manifest.

A version reads `<area>-r<revision>-<digest>`. The digest is made from the content of the files, not from
their compressed bytes, so the same build gives the same version on any computer. Nothing here needs a GIS
library, so it runs inside Lambda.
"""

import gzip
import hashlib
import json
import struct
from array import array
from dataclasses import dataclass
from pathlib import Path

FORMAT = "ww.area.v1"
NETWORK_FORMAT = "ww.area-network.v1"
POINTS_FORMAT = "ww.area-points.v1"
PLACES_FORMAT = "ww.area-places.v1"
COVERAGE_FORMAT = "ww.area-coverage.v1"
FILES = ("network.json.gz", "terrain.bin.gz", "points.json", "places.json", "coverage.json")
BROWSER_FILES = ("places.json", "coverage.json")  # Also copied to frontend/public/areas/<version>/.
PLACE_KINDS = ("city", "town", "village", "pass")
PLACE_COLUMNS = ("place_id", "name", "kind", "lon_e7", "lat_e7", "road_m", "near", "other_names")
TUNNEL_TAGGED, TUNNEL_NAME_ONLY = 1, 2  # the map tags a tunnel, or only names one
E7 = 10_000_000

# terrain.bin: a header, then one record per cell in cell order. Whole numbers only.
TERRAIN_MAGIC = b"WWAREAT1"
DIRECTIONS = 72  # Every 5 degrees, clockwise from true north, as on the stored road.
_HEADER = struct.Struct("<8sII")
_RECORD = struct.Struct("<iiBB72h9s")
_HEIGHT = struct.Struct("<i")  # The first field of a record
NO_HEIGHT = -(2**31)  # Height or error unknown. Never zero.
NO_ANGLE = -(2**15)  # A ray that crosses missing ground.


class AreaAssetError(ValueError):
    """The area data is missing, damaged, of another format, or not the pinned version."""


@dataclass(frozen=True)
class Network:
    """Cut points and the road pieces between them, as compact parallel arrays. Cell i runs from a[i] to b[i]."""

    classes: tuple[str, ...]
    strings: tuple[str, ...]
    lon_e7: array  # cut points
    lat_e7: array
    inside: array  # 1 if the cut point lies in the area, 0 if in its margin
    osm_node: array  # 0 where the point was cut between two mapped points
    a: array  # cells
    b: array
    length_mm: array
    road_class: array  # index into classes
    label: array  # index into strings, -1 for none: the road's numbers or name, as shown
    name: array  # index into strings, -1 for none: the mapped name, for tunnels and passes
    oneway: array  # 1: only from a to b
    tunnel: array  # 0, TUNNEL_TAGGED or TUNNEL_NAME_ONLY
    way: array  # OSM way ID
    shape_start: array  # cell i's inner points are shape points shape_start[i] to shape_start[i + 1] - 1
    shape_xy: array  # lon_e7, lat_e7 of each inner point
    shape_osm: array  # OSM node of each inner point, 0 where cut between two
    outline: tuple  # the area's boundary rings, for refusing a place outside it

    @property
    def nodes(self) -> int:
        return len(self.lon_e7)

    @property
    def cells(self) -> int:
        return len(self.a)

    def text(self, index: int) -> str | None:
        return None if index < 0 else self.strings[index]

    def line(self, cell: int) -> list[tuple[float, float]]:
        """The cell's mapped line from a to b, as (lon, lat)."""
        a, b = self.a[cell], self.b[cell]
        xy = self.shape_xy
        inner = [(xy[2 * i] / E7, xy[2 * i + 1] / E7) for i in range(self.shape_start[cell], self.shape_start[cell + 1])]
        return [(self.lon_e7[a] / E7, self.lat_e7[a] / E7), *inner, (self.lon_e7[b] / E7, self.lat_e7[b] / E7)]

    def position(self, node: int) -> tuple[float, float]:
        return self.lon_e7[node] / E7, self.lat_e7[node] / E7


@dataclass(frozen=True)
class CellTerrain:
    height_cm: int | None
    error_cm: int | None
    filling: int
    editing: int
    angles: tuple[int | None, ...]  # hundredths of a degree
    patched: tuple[bool, ...]


@dataclass(frozen=True)
class Area:
    version: str
    area_id: str
    name: str
    manifest: dict
    network: Network
    terrain_bytes: bytes  # The uncompressed terrain records, read one cell at a time.
    points: tuple[dict, ...]  # weather_point_id, lon_e7, lat_e7, height_cm, name
    cell_point: list[int]  # for each cell, the index of its nearest forecast point
    places: tuple[dict, ...]  # PLACE_COLUMNS as keys
    coverage: dict

    def height_cm(self, cell: int) -> int | None:
        """One cell's height alone. A road search asks for it up to 200,000 times, so nothing else is unpacked."""
        (height,) = _HEIGHT.unpack_from(self.terrain_bytes, _HEADER.size + cell * _RECORD.size)
        return None if height == NO_HEIGHT else height

    def terrain(self, cell: int) -> CellTerrain:
        """One cell's terrain. Unknown values are None, never zero."""
        values = _RECORD.unpack_from(self.terrain_bytes, _HEADER.size + cell * _RECORD.size)
        height, error, filling, editing, flags = values[0], values[1], values[2], values[3], values[-1]
        known = tuple(None if a == NO_ANGLE else a for a in values[4:4 + DIRECTIONS])
        bits = int.from_bytes(flags, "little")
        return CellTerrain(
            None if height == NO_HEIGHT else height,
            None if error == NO_HEIGHT else error,
            filling, editing, known,
            tuple(bool(bits >> i & 1) for i in range(DIRECTIONS)),
        )

    def heights_cm(self) -> list[int | None]:
        """Every cell's height, as `terrain` gives it, read in one pass."""
        records = _RECORD.iter_unpack(memoryview(self.terrain_bytes)[_HEADER.size:_HEADER.size + self.network.cells * _RECORD.size])
        return [None if values[0] == NO_HEIGHT else values[0] for values in records]

    @property
    def settings(self) -> dict:
        return self.manifest["settings"]


def content_digest(content_sha256: dict[str, str]) -> str:
    """The digest of an area's content: one line per file, `name:sha256 of its uncompressed bytes`."""
    lines = "\n".join(f"{name}:{content_sha256[name]}" for name in sorted(content_sha256))
    return hashlib.sha256(lines.encode()).hexdigest()


def version_name(area_id: str, revision: int, content_sha256: dict[str, str]) -> str:
    return f"{area_id}-r{revision}-{content_digest(content_sha256)[:12]}"


def encode(content: dict) -> bytes:
    """Canonical JSON: sorted keys, no spaces, no floats to round differently."""

    def refuse(value):
        if isinstance(value, float):
            raise TypeError("area content must use whole numbers only")
        if isinstance(value, dict):
            for child in value.values():
                refuse(child)
        elif isinstance(value, (list, tuple)):
            for child in value:
                refuse(child)

    refuse(content)
    return json.dumps(content, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def compress(data: bytes) -> bytes:
    """gzip with a fixed time and no file name, so the same content gives the same bytes here."""
    return gzip.compress(data, compresslevel=9, mtime=0)


def pack_terrain(rows: list[CellTerrain]) -> bytes:
    out = bytearray(_HEADER.pack(TERRAIN_MAGIC, len(rows), DIRECTIONS))
    for row in rows:
        if len(row.angles) != DIRECTIONS or len(row.patched) != DIRECTIONS:
            raise ValueError("a horizon must have every direction")
        bits = sum(1 << i for i, (p, a) in enumerate(zip(row.patched, row.angles)) if p and a is not None)
        out += _RECORD.pack(
            NO_HEIGHT if row.height_cm is None else row.height_cm,
            NO_HEIGHT if row.error_cm is None else row.error_cm,
            row.filling, row.editing,
            *(NO_ANGLE if a is None else a for a in row.angles),
            bits.to_bytes(9, "little"),
        )
    return bytes(out)


def current_area(root: Path, classes: tuple[str, ...]) -> Area:
    """The version that `root/current.json` names, with the manifest it pins."""
    try:
        pointer = json.loads((root / "current.json").read_text(encoding="utf-8"))
        version, pin = pointer["area_version"], pointer["manifest_sha256"]
        manifest = (root / version / "manifest.json").read_bytes()
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise AreaAssetError(f"no pinned area can be read ({type(error).__name__})") from error
    if hashlib.sha256(manifest).hexdigest() != pin:
        raise AreaAssetError(f"the {version} manifest is not the pinned one")
    return load_area(root / version, classes)


def load_area(folder: Path, classes: tuple[str, ...]) -> Area:
    """Load one version, refusing anything altered, incomplete or of an unknown kind.

    `classes` are the road types this server knows (config/areas.json); any other is refused.
    """
    try:
        return _load(folder, classes)
    except AreaAssetError:
        raise
    except (OSError, ValueError, KeyError, IndexError, TypeError, struct.error, EOFError, gzip.BadGzipFile) as error:
        raise AreaAssetError(f"{folder.name} is missing or damaged ({type(error).__name__}: {error})") from error


def _load(folder: Path, classes: tuple[str, ...]) -> Area:
    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    if manifest["format"] != FORMAT:
        raise AreaAssetError(f"unsupported area format {manifest['format']}")
    if set(manifest["files"]) != set(FILES):
        raise AreaAssetError("the manifest does not list exactly the area's files")
    content, recorded = {}, {}
    for name in FILES:
        entry = manifest["files"][name]
        raw = (folder / name).read_bytes()
        if hashlib.sha256(raw).hexdigest() != entry["sha256"] or len(raw) != entry["bytes"]:
            raise AreaAssetError(f"{name} does not match its recorded checksum")
        data = gzip.decompress(raw) if name.endswith(".gz") else raw
        if hashlib.sha256(data).hexdigest() != entry["content_sha256"]:
            raise AreaAssetError(f"the content of {name} does not match its recorded checksum")
        content[name], recorded[name] = data, entry["content_sha256"]
    version = version_name(manifest["area_id"], manifest["revision"], recorded)
    if manifest["area_version"] != version or folder.name != version:
        raise AreaAssetError(f"{folder.name} is not the version its content makes ({version})")
    checks = manifest["checks"]
    if not checks or any(check["passed"] is not True for check in checks):
        raise AreaAssetError(f"{version} has a failed or missing build check")

    network = _network(json.loads(content["network.json.gz"]), manifest, classes)
    terrain = content["terrain.bin.gz"]
    magic, cells, directions = _HEADER.unpack_from(terrain)
    if magic != TERRAIN_MAGIC or directions != DIRECTIONS:
        raise AreaAssetError("terrain.bin is of another format")
    if cells != network.cells or len(terrain) != _HEADER.size + cells * _RECORD.size:
        raise AreaAssetError("the terrain does not have one record for every road piece")
    points = json.loads(content["points.json"])
    places = json.loads(content["places.json"])
    coverage = json.loads(content["coverage.json"])
    for document, kind in ((points, POINTS_FORMAT), (places, PLACES_FORMAT), (coverage, COVERAGE_FORMAT)):
        if document["format"] != kind or document["area_id"] != manifest["area_id"]:
            raise AreaAssetError(f"a file of {version} is not a {kind} file of this area")
    if not points["points"] or len({p["weather_point_id"] for p in points["points"]}) != len(points["points"]):
        raise AreaAssetError("forecast points are missing or not unique")
    if len(points["cell_point"]) != network.cells or any(
        not 0 <= i < len(points["points"]) for i in points["cell_point"]
    ):
        raise AreaAssetError("a road piece has no forecast point")
    if tuple(places["columns"]) != PLACE_COLUMNS or any(len(row) != len(PLACE_COLUMNS) for row in places["places"]):
        raise AreaAssetError("places.json has other columns")
    place_rows = tuple(dict(zip(PLACE_COLUMNS, row)) for row in places["places"])
    if any(p["kind"] not in PLACE_KINDS for p in place_rows):
        raise AreaAssetError("a place is of an unknown kind")
    counts = manifest["counts"]
    if (counts["nodes"], counts["cells"], counts["points"], counts["places"]) != (
        network.nodes, network.cells, len(points["points"]), len(places["places"])
    ):
        raise AreaAssetError("the manifest counts do not match the files")
    return Area(
        version, manifest["area_id"], manifest["name"], manifest, network, terrain,
        tuple(points["points"]), points["cell_point"], place_rows, coverage,
    )


def _network(content: dict, manifest: dict, known: tuple[str, ...]) -> Network:
    if content["format"] != NETWORK_FORMAT or content["area_id"] != manifest["area_id"]:
        raise AreaAssetError("network.json is not a network of this area")
    classes = tuple(content["classes"])
    if not set(classes) <= set(known):
        raise AreaAssetError(f"unknown road type {sorted(set(classes) - set(known))}")
    nodes, cells = content["nodes"], content["cells"]
    count = len(nodes["lon"])
    if any(len(nodes[k]) != count for k in ("lat", "inside", "osm")):
        raise AreaAssetError("the cut points are incomplete")
    columns = ("a", "b", "mm", "cls", "label", "name", "oneway", "tunnel", "way", "shape")
    total = len(cells["a"])
    if any(len(cells[k]) != total for k in columns):
        raise AreaAssetError("the road pieces are incomplete")
    strings = tuple(content["strings"])
    for column in ("a", "b"):
        if any(not 0 <= n < count for n in cells[column]):
            raise AreaAssetError("a road piece names a cut point that does not exist")
    if any(a == b for a, b in zip(cells["a"], cells["b"])):
        raise AreaAssetError("a road piece starts and ends at the same cut point")
    if any(type(mm) is not int or mm <= 0 for mm in cells["mm"]):
        raise AreaAssetError("a road piece has no length")
    if any(not 0 <= c < len(classes) for c in cells["cls"]):
        raise AreaAssetError("a road piece has an unknown road type")
    for column in ("label", "name"):
        if any(not -1 <= s < len(strings) for s in cells[column]):
            raise AreaAssetError("a road piece names a text that does not exist")
    if not set(cells["oneway"]) <= {0, 1}:
        raise AreaAssetError("oneway must be 0 or 1")
    if not set(cells["tunnel"]) <= {0, TUNNEL_TAGGED, TUNNEL_NAME_ONLY}:
        raise AreaAssetError("tunnel must be 0, 1 or 2")
    if not set(nodes["inside"]) <= {0, 1}:
        raise AreaAssetError("inside must be 0 or 1")
    if any(len(s) % 3 for s in cells["shape"]):
        raise AreaAssetError("a road piece's shape is incomplete")
    coordinates = list(zip(nodes["lon"], nodes["lat"]))
    for shape in cells["shape"]:
        coordinates += [(shape[i], shape[i + 1]) for i in range(0, len(shape), 3)]
    if any(not (abs(lon) <= 180 * E7 and abs(lat) <= 90 * E7) for lon, lat in coordinates):
        raise AreaAssetError("a coordinate is not a longitude and latitude")
    if not content["outline"] or any(len(ring) < 4 or ring[0] != ring[-1] for ring in content["outline"]):
        raise AreaAssetError("the area's outline is not closed")
    starts, xy, osm = array("i", [0]), array("i"), array("q")
    for shape in cells["shape"]:
        for i in range(0, len(shape), 3):
            xy.append(shape[i])
            xy.append(shape[i + 1])
            osm.append(shape[i + 2])
        starts.append(len(osm))
    return Network(
        classes, strings, array("i", nodes["lon"]), array("i", nodes["lat"]), array("b", nodes["inside"]),
        array("q", nodes["osm"]), array("i", cells["a"]), array("i", cells["b"]), array("i", cells["mm"]),
        array("b", cells["cls"]), array("i", cells["label"]), array("i", cells["name"]), array("b", cells["oneway"]),
        array("b", cells["tunnel"]), array("q", cells["way"]), starts, xy, osm,
        tuple(tuple(tuple(p) for p in ring) for ring in content["outline"]),
    )


def load_settings() -> dict:
    """config/areas.json, packaged with the server."""
    from backend.resources import load_json

    settings = load_json("config", "areas.json")
    if settings.get("format") != "ww.areas.v1":
        raise AreaAssetError("config/areas.json is of another format")
    return settings


def write_area(
    root: Path, *, area_id: str, name: str, revision: int, network: dict, terrain: list[CellTerrain],
    points: dict, places: dict, coverage: dict, sources: list[dict], settings: dict, checks: list[dict],
    built_from: dict, make_current: bool = True,
) -> str:
    """Write one version into `root/<version>/` and, if asked, pin it in `root/current.json`.

    The same content always gives the same version, and with the same zlib the same files: another zlib, such
    as zlib-ng in Python 3.14 on Windows, packs the .gz files into other bytes. Returns the version.
    """
    content = {
        "network.json.gz": encode(network),
        "terrain.bin.gz": pack_terrain(terrain),
        "points.json": encode(points),
        "places.json": encode(places),
        "coverage.json": encode(coverage),
    }
    content_sha256 = {n: hashlib.sha256(d).hexdigest() for n, d in content.items()}
    version = version_name(area_id, revision, content_sha256)
    stored = {n: compress(d) if n.endswith(".gz") else d for n, d in content.items()}
    manifest = {
        "format": FORMAT,
        "area_id": area_id,
        "name": name,
        "revision": revision,
        "area_version": version,
        "content_digest": content_digest(content_sha256),
        "sources": sources,
        "built_from": built_from,
        "settings": settings,
        "counts": {
            "nodes": len(network["nodes"]["lon"]),
            "cells": len(network["cells"]["a"]),
            "points": len(points["points"]),
            "places": len(places["places"]),
        },
        "checks": checks,
        "bounds_e7": coverage["bounds_e7"],
        "files": {
            n: {
                "bytes": len(stored[n]),
                "sha256": hashlib.sha256(stored[n]).hexdigest(),
                "content_sha256": content_sha256[n],
            }
            for n in FILES
        },
    }
    folder = root / version
    folder.mkdir(parents=True, exist_ok=True)
    for n, data in stored.items():
        (folder / n).write_bytes(data)
    manifest_bytes = json.dumps(manifest, indent=1, sort_keys=True, ensure_ascii=False).encode("utf-8") + b"\n"
    (folder / "manifest.json").write_bytes(manifest_bytes)
    if make_current:
        pointer = {"area_version": version, "manifest_sha256": hashlib.sha256(manifest_bytes).hexdigest()}
        (root / "current.json").write_bytes(json.dumps(pointer, indent=1, sort_keys=True).encode() + b"\n")
    return version
