"""Horizon geometry on landscapes with known answers (groundwork for T02)."""

import json

import pytest

pytest.importorskip("rasterio", reason="install the gis extra to test terrain")
np = pytest.importorskip("numpy")
pytest.importorskip("pyproj")

from scripts.common import EVIDENCE, ROOT, ROUTES  # noqa: E402
from scripts.terrain import REACH_M, STEP_M, WGS84, Surface, horizon  # noqa: E402

LON, LAT = 77.3, 31.1
PIXEL = 1 / 3600


def landscape(height_at, half_width=400):
    """A grid around the observer. height_at(east_m, north_m) gives each pixel's height."""
    offsets = np.arange(-half_width, half_width + 1) * PIXEL
    north = offsets[::-1] * 110_860
    east = offsets * 95_430
    grid = height_at(*np.meshgrid(east, north))
    return Surface(grid.astype(float), LON + offsets[0], LAT + offsets[-1], PIXEL, PIXEL)


def test_flat_ground_hides_nothing():
    assert np.allclose(horizon(landscape(lambda e, n: e * 0 + 2000), LON, LAT).angles, 0)


def test_a_wall_to_the_south_has_the_expected_angle():
    """A 500 m rise 1 km south is 26.6 degrees, seen up to one pixel and one step late."""
    view = horizon(landscape(lambda e, n: np.where(n <= -1000, 2500, 2000)), LON, LAT)
    latest = np.degrees(np.arctan(500 / (1000 + 31 + STEP_M)))
    assert latest <= view.towards(180) <= np.degrees(np.arctan(500 / 1000))
    assert view.distances[36] == pytest.approx(1000, abs=40)
    assert view.towards(0) == pytest.approx(0, abs=0.01)
    assert view.towards(90) == pytest.approx(0, abs=0.01)


def test_directions_are_clockwise_from_true_north():
    view = horizon(landscape(lambda e, n: np.where(e >= 800, 2300, 2000)), LON, LAT)
    assert view.towards(90) > 19 and view.towards(270) == pytest.approx(0, abs=0.01)


def test_interpolation_wraps_through_north():
    view = horizon(landscape(lambda e, n: np.where((n >= 1000) & (e >= 0), 2500, 2000)), LON, LAT)
    between = view.towards(357.5)
    assert between == pytest.approx((view.angles[71] + view.angles[0]) / 2)
    assert view.towards(360) == view.towards(0) == view.towards(-360)


def test_missing_ground_makes_only_its_directions_unknown():
    def hole(e, n):
        return np.where((e > 3000) & (abs(n) < 400), np.nan, 2000)

    view = horizon(landscape(hole), LON, LAT)
    assert np.isnan(view.towards(90))
    assert view.towards(270) == pytest.approx(0, abs=0.01)


def test_ground_beyond_the_tile_is_unknown_not_flat():
    view = horizon(landscape(lambda e, n: e * 0 + 2000, half_width=150), LON, LAT)
    assert np.isnan(view.angles).all()


def test_heights_are_interpolated_between_pixel_centres():
    slope = landscape(lambda e, n: 2000 + n)
    for metres in (0, 13, 200):
        lon, lat, _ = WGS84.fwd(LON, LAT, 0, metres)
        assert slope.at(lon, lat) == pytest.approx(2000 + metres, abs=0.5)


def test_recorded_evidence_describes_the_current_route_and_tile():
    report = json.loads((EVIDENCE / "m2-terrain.json").read_text(encoding="utf-8"))
    source = json.loads((ROOT / "data" / "terrain" / "source-manifest.json").read_text(encoding="utf-8"))
    assert report["route_version"] == json.loads((ROUTES / "current.json").read_text())["route_version"]
    assert report["tile"] == source["tile"]
    assert report["settings"]["reach_m"] == REACH_M
    assert report["coverage"]["samples_without_height"] == 0
    assert report["coverage"]["horizon_directions_missing"] == 0
