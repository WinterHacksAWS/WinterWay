"""AP-05, AT-13: the area's terrain uses the stored road's method, and rays cross tile edges."""

import json
from pathlib import Path

import numpy as np
import pytest

from scripts.terrain import Mosaic, Surface, horizon

ROOT = Path(__file__).resolve().parents[1]
TILES = ROOT / "data" / "raw" / "copernicus"


def grid(rows: int, columns: int, west: float, north: float, step: float, fill) -> Surface:
    y, x = np.mgrid[0:rows, 0:columns]
    return Surface(fill(x, y).astype("float64"), west, north, step, step)


def test_inside_the_centre_tile_it_is_the_single_tile_reader():
    step = 1 / 120
    tile = grid(120, 120, 77.0, 32.0, step, lambda x, y: 1000 + 3.7 * x + 1.3 * y + (x * y) % 7)
    mosaic = Mosaic(np.pad(tile.heights, 10, constant_values=np.nan), 77.0, 32.0, step, step, 10)
    lon = np.linspace(77.0, 77.0 + 119 * step, 301)
    lat = np.linspace(32.0, 32.0 - 119 * step, 301)
    assert np.array_equal(mosaic.at(lon, lat), tile.at(lon, lat), equal_nan=True)
    assert np.array_equal(mosaic.nearest(lon, lat), tile.nearest(lon, lat), equal_nan=True)


def test_a_ray_crosses_into_the_neighbouring_tile(tmp_path):
    """One tile alone leaves a gap where a ray leaves it; joined with its neighbours it doesn't."""
    step = 1 / 360  # about 300 m north to south, so 8 km rays need about 27 pixels
    tiles = {}
    for dr in (-1, 0, 1):
        for dc in (-1, 0, 1):
            tiles[(dr, dc)] = grid(360, 360, 77.0 + dc, 32.0 - dr, step, lambda x, y: 2000 + 0 * x + 0 * y)
    # A ridge 2 km east of the edge, in the eastern neighbour.
    tiles[(0, 1)].heights[:, 7] = 2500
    mosaic = Mosaic.join("centre", {k: k for k in tiles}, 40, reader=lambda key: tiles["centre" == key and (0, 0) or key])
    lon, lat = 77.0 + 357 * step, 32.0 - 180 * step  # close to the eastern edge
    alone, joined = horizon(tiles[(0, 0)], lon, lat), horizon(mosaic, lon, lat)
    east = list(joined.azimuths).index(90.0)
    assert np.isnan(alone.angles[east])
    assert joined.angles[east] > 0 and not np.isnan(joined.angles).any()


def test_a_missing_neighbour_stays_a_gap():
    step = 1 / 360
    centre = grid(360, 360, 77.0, 32.0, step, lambda x, y: 2000 + 0 * x)
    mosaic = Mosaic.join("c", {(0, 0): "c", (0, 1): None}, 40, reader=lambda _: centre)
    found = horizon(mosaic, 77.0 + 357 * step, 32.0 - 180 * step)
    assert np.isnan(found.angles[list(found.azimuths).index(90.0)])


def stored_terrain() -> tuple[list, list]:
    from backend.io.route_asset import current_route

    asset = current_route(ROOT / "data" / "route")
    pointer = json.loads((ROOT / "data" / "terrain" / "current.json").read_text(encoding="utf-8"))
    rows = json.loads((ROOT / "data" / "terrain" / pointer["terrain_version"] / "terrain.json").read_text(encoding="utf-8"))["samples"]
    return list(asset.samples), rows


NEIGHBOURHOOD = [(lat, lon) for lat in (30, 31, 32) for lon in (76, 77, 78)]


@pytest.mark.skipif(
    not all((TILES / f"Copernicus_DSM_COG_10_N{lat:02d}_00_E{lon:03d}_00_DEM.tif").exists() for lat, lon in NEIGHBOURHOOD),
    reason="the Copernicus tiles around Shimla are not on this computer (python -m scripts.fetch_area --terrain)",
)
def test_the_area_method_gives_exactly_the_stored_values_for_shimla_narkanda():
    from scripts.area_terrain import measure, mosaics

    tiles = {
        (lat, lon): {
            layer: TILES / f"Copernicus_DSM_COG_10_N{lat:02d}_00_E{lon:03d}_00_{layer}.tif"
            for layer in ("DEM", "FLM", "EDM", "HEM")
        }
        for lat, lon in NEIGHBOURHOOD
    }
    layers = mosaics(tiles, 31, 77)
    samples, rows = stored_terrain()
    assert len(samples) == len(rows) > 100
    for sample, row in zip(samples, rows):
        assert (row[0], row[1]) == (sample.segment_id, sample.chainage_mm)
        height, error, filling, editing, angles, patched = measure(layers, sample.lon, sample.lat)
        assert (height, filling, editing, error, angles, patched) == tuple(row[2:]), sample
