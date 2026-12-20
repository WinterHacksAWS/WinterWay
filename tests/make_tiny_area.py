"""Make the tiny test area (AP-03): python -m tests.make_tiny_area

Every road, place, height and horizon here is MADE UP, for tests only. It goes through the same build as
a real area (scripts/build_area.assemble), into tests/fixtures/tiny_area/, never into data/.

What it holds, west to east:
- Avalon to Brook on TR-1, with a divided part: two one-way carriageways about 33 m apart
- Brook to Cedar on PR-2, with the 1.4 km "Test Tunnel" and, after it, two map points 1.4 km apart
- a lane north to one of the two villages called Elm
- Cedar north to Delta over "Test Pass" (3,200 m), and a longer low road round it that leaves the
  area's outline for about 2 km (inside the 30 km margin)
- a loose bit of road that joins nothing, which the build must drop
- one road piece without terrain
"""

import json
import math

from scripts.build_area import assemble
from tests.pilot_cases import ROOT

FIXTURE = ROOT / "tests" / "fixtures" / "tiny_area"
E7 = 10_000_000
SPACING_M = 100
TUNNEL = (76.640, 76.655)
GAP = (76.655, 76.670)  # no map point between these two
GAP_CELL_AT = (76.620, 32.000)  # the road piece nearest this has no terrain

_ids: dict[tuple[int, int], int] = {}


def node(lon: float, lat: float) -> list[int]:
    key = (round(lon * E7), round(lat * E7))
    if key not in _ids:
        _ids[key] = len(_ids) + 1
    return [_ids[key], *key]


def line(*vertices: tuple[float, float], dense: bool = True) -> list[list[int]]:
    """Map points every 100 m between the given vertices; the vertices themselves are kept and shared."""
    out = [node(*vertices[0])]
    for (x1, y1), (x2, y2) in zip(vertices, vertices[1:]):
        metres = math.hypot((x2 - x1) * 111_320 * math.cos(math.radians(y1)), (y2 - y1) * 110_574)
        steps = max(1, round(metres / SPACING_M)) if dense else 1
        for k in range(1, steps + 1):
            out.append(node(x1 + (x2 - x1) * k / steps, y1 + (y2 - y1) * k / steps))
    return out


def ways() -> list:
    tr1 = {"highway": "trunk", "ref": "TR 1"}
    pr2 = {"highway": "primary", "ref": "PR 2"}
    return [
        [101, tr1, line((76.500, 32.000), (76.550, 32.000))],
        [102, tr1 | {"oneway": "yes"}, line((76.550, 32.000), (76.552, 31.9997), (76.568, 31.9997), (76.570, 32.000))],
        [103, tr1 | {"oneway": "yes"}, line((76.570, 32.000), (76.568, 32.0003), (76.552, 32.0003), (76.550, 32.000))],
        [104, tr1, line((76.570, 32.000), (76.580, 32.000), (76.600, 32.000))],
        [105, pr2, line((76.600, 32.000), (TUNNEL[0], 32.000))],
        [106, pr2 | {"tunnel": "yes", "name": "Test Tunnel"}, line((TUNNEL[0], 32.000), (TUNNEL[1], 32.000))],
        [107, pr2, line((GAP[0], 32.000), (GAP[1], 32.000), dense=False) + line((GAP[1], 32.000), (76.700, 32.000))[1:]],
        [108, {"highway": "secondary", "ref": "SR 3", "name": "Pass Road"}, line((76.700, 32.000), (76.700, 32.050), (76.700, 32.100))],
        [109, {"highway": "tertiary", "name": "Low Road"}, line((76.700, 32.000), (76.780, 32.000), (76.780, 32.100), (76.700, 32.100))],
        [110, {"highway": "tertiary", "name": "Loose Lane"}, line((76.520, 32.150), (76.540, 32.150))],
        [111, {"highway": "tertiary", "name": "Village Lane"}, line((76.580, 32.000), (76.580, 32.030))],
        [112, {"highway": "residential", "name": "Not a main road"}, line((76.500, 32.000), (76.500, 32.020))],
        [113, {"highway": "tertiary", "access": "private", "name": "Closed Road"}, line((76.600, 32.000), (76.600, 32.020))],
    ]


OUTLINE = [[[round(x * E7), round(y * E7)] for x, y in ((76.45, 31.95), (76.76, 31.95), (76.76, 32.20), (76.45, 32.20), (76.45, 31.95))]]


def places() -> list:
    def place(number, lon, lat, **tags):
        return [900_000 + number, tags, round(lon * E7), round(lat * E7)]

    return [
        place(1, 76.5005, 32.0008, place="town", name="Avalon", **{"name:hi": "एवलॉन"}),
        place(2, 76.6003, 32.0006, place="village", name="Brook"),
        place(3, 76.7004, 31.9995, place="town", name="Cedar", old_name="Cedarbury"),
        place(4, 76.7002, 32.1003, place="village", name="Delta", **{"name:en": "Delta", "alt_name": "Deltaganj;Delta Bazar"}),
        place(5, 76.5802, 32.0302, place="village", name="Elm"),
        place(6, 76.7102, 32.0705, place="village", name="Elm"),
        place(7, 76.7000, 32.0500, mountain_pass="yes", name="Test Pass", ele="3200"),
        place(8, 76.6200, 32.0300, place="village", name="Fir"),
        place(9, 76.7900, 32.0500, place="village", name="Outer"),
    ]


def height_m(lon: float, lat: float) -> float:
    if abs(lon - 76.700) < 0.0005 and 32.0 < lat < 32.1:  # the pass road
        return 1600 + 1600 * (lat - 32.0) / 0.05 if lat <= 32.05 else 3200 - 1400 * (lat - 32.05) / 0.05
    return 1500 + 2000 * (lon - 76.5)


def terrain(positions: list[tuple[int, int]]) -> dict:
    gap = min(positions, key=lambda p: (abs(p[0] / E7 - GAP_CELL_AT[0]) + abs(p[1] / E7 - GAP_CELL_AT[1]), p))
    rows = {}
    for x, y in positions:
        if (x, y) == gap:
            continue
        angles = [500 + 100 * round(math.cos(math.radians(5 * k)) * 3) for k in range(72)]
        rows[(x, y)] = [round(height_m(x / E7, y / E7) * 100), 150, 2, 1, angles, "0" * 72]
    return rows


SOURCES = [{
    "name": "MADE-UP test area for WinterWay's tests. Not a real place, road or height.",
    "licence": "Invented for tests; no source", "url": "https://example.invalid/winterway-tiny-area", "retrieved": None,
}]


def main() -> None:
    _ids.clear()
    version, report = assemble(
        FIXTURE, area_id="tiny", name="Made-up test area", revision=1, ways=ways(), outline_rings=OUTLINE,
        raw_places=places(), terrain_rows=terrain, sources=SOURCES,
        built_from={"made_by": "tests/make_tiny_area.py", "invented": True},
    )
    for other in FIXTURE.iterdir():
        if other.is_dir() and other.name != version:
            for file in other.iterdir():
                file.unlink()
            other.rmdir()
    print(version, json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    main()
