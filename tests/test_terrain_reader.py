"""Opening real and damaged terrain files (groundwork for T02).

kufri_glo30.tif is a 60 x 60 pixel cut from the Copernicus GLO-30 tile we use,
produced using Copernicus WorldDEM-30. See the data credits in README.md.
"""

import hashlib
from pathlib import Path

import pytest

rasterio = pytest.importorskip("rasterio", reason="install the gis extra to test terrain")
np = pytest.importorskip("numpy")

from rasterio.transform import from_origin  # noqa: E402

from scripts.terrain import Surface, TerrainError, require_checksum  # noqa: E402

REAL = Path(__file__).parent / "fixtures" / "kufri_glo30.tif"
KUFRI = (77.2635837, 31.1012238)  # The route's road point, OpenStreetMap node 523037153.
PIXEL = 1 / 3600


def write(path, heights, crs="EPSG:4326", transform=None, **extra):
    heights = np.asarray(heights)
    bands = heights if heights.ndim == 3 else heights[None]
    # Like Copernicus, pixel centres fall on whole arc-seconds: 77.0 east, 32.0 north.
    transform = transform or from_origin(77 - PIXEL / 2, 32 + PIXEL / 2, PIXEL, PIXEL)
    with rasterio.open(path, "w", driver="GTiff", height=bands.shape[1], width=bands.shape[2],
                       count=bands.shape[0], dtype=bands.dtype, crs=crs, transform=transform, **extra) as out:
        out.write(bands)
    return path


def grid(rows=20, columns=20):
    """Every pixel has its own height: 1000 + 10 per row + 1 per column."""
    r, c = np.mgrid[:rows, :columns]
    return (1000 + 10 * r + c).astype("float32")


# --- The real tile ----------------------------------------------------------


def test_real_tile_gives_the_known_height_at_kufri():
    surface = Surface.open(REAL)
    assert float(surface.at(*KUFRI)) == pytest.approx(2536.3, abs=0.05)
    assert float(surface.nearest(*KUFRI)) == pytest.approx(2536.3, abs=15)


def test_real_tile_keeps_its_place_on_the_ground():
    """Read pixel centres straight from the file and ask the reader for the same places."""
    surface = Surface.open(REAL)
    with rasterio.open(REAL) as source:
        raw = source.read(1)
        for row, column in ((1, 1), (7, 40), (58, 3)):
            lon, lat = source.xy(row, column)
            assert float(surface.at(lon, lat)) == pytest.approx(float(raw[row, column]), abs=1e-3)
            assert float(surface.nearest(lon, lat)) == float(raw[row, column])


# --- Position and gaps ------------------------------------------------------


def test_rows_run_south_and_columns_run_east(tmp_path):
    surface = Surface.open(write(tmp_path / "t.tif", grid()))
    for row, column in ((0, 0), (0, 5), (5, 0), (12, 7)):
        assert float(surface.at(77 + column * PIXEL, 32 - row * PIXEL)) == pytest.approx(1000 + 10 * row + column, abs=1e-3)
    halfway = float(surface.at(77 + 3.5 * PIXEL, 32 - 2.5 * PIXEL))
    assert halfway == pytest.approx(1028.5, abs=1e-3)


def test_a_declared_gap_is_missing(tmp_path):
    heights = grid()
    heights[4, 4] = -32767
    surface = Surface.open(write(tmp_path / "t.tif", heights, nodata=-32767))
    assert np.isnan(surface.at(77 + 4 * PIXEL, 32 - 4 * PIXEL))
    assert float(surface.at(77 + 10 * PIXEL, 32 - 10 * PIXEL)) == pytest.approx(1110)


@pytest.mark.parametrize("junk", [-32767, 99999, np.nan, np.inf])
def test_an_undeclared_gap_is_missing_too(tmp_path, junk):
    """The real tile declares no gap value, so an impossible height must not pass as ground."""
    heights = grid()
    heights[4, 4] = junk
    surface = Surface.open(write(tmp_path / "t.tif", heights))
    assert np.isnan(surface.at(77 + 4 * PIXEL, 32 - 4 * PIXEL))


# --- Files that must be refused ---------------------------------------------


@pytest.mark.parametrize(
    "heights, options",
    [
        (grid(), {"crs": "EPSG:32643"}),  # metres, not degrees
        (grid(), {"crs": None}),
        (np.stack([grid(), grid()]), {}),  # two layers
        (grid(1, 1), {}),
        (np.full((5, 5), -32767, "float32"), {}),  # nothing but gap
        (grid(), {"transform": from_origin(77, 32, PIXEL, PIXEL) @ rasterio.Affine.rotation(10)}),
    ],
)
def test_unsuitable_files_are_refused(tmp_path, heights, options):
    path = write(tmp_path / "t.tif", heights, **options)
    with pytest.raises(TerrainError):
        Surface.open(path)


@pytest.mark.parametrize(
    "damage",
    [
        lambda b: b"",
        lambda b: b"not a raster",
        lambda b: b[: len(b) // 2],  # an interrupted download
        lambda b: b[:200] + bytes(len(b) - 200),
    ],
)
def test_damaged_files_are_refused(tmp_path, damage):
    path = tmp_path / "t.tif"
    path.write_bytes(damage(REAL.read_bytes()))
    with pytest.raises(TerrainError):
        Surface.open(path)


def test_a_missing_file_is_refused(tmp_path):
    with pytest.raises(TerrainError):
        Surface.open(tmp_path / "absent.tif")


def test_a_valid_file_with_other_heights_fails_its_checksum(tmp_path):
    """A swapped tile opens perfectly well, so only the checksum can notice."""
    expected = hashlib.sha256(REAL.read_bytes()).hexdigest()
    require_checksum(REAL, expected)
    swapped = write(tmp_path / "t.tif", grid())
    Surface.open(swapped)
    with pytest.raises(TerrainError, match="checksum"):
        require_checksum(swapped, expected)
