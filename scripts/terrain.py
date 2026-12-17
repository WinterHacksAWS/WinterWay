"""Reading the Copernicus GLO-30 surface and estimating horizons (PRD 5.2).

The surface includes trees and buildings, so every angle here is an estimate of
what may block the sun, not a survey. Earth curvature and refraction are left
out; at the 8 km reach they change an angle by less than 0.04 degrees.
"""

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import rasterio
from pyproj import Geod

WGS84 = Geod(ellps="WGS84")
AZIMUTH_STEP_DEG = 5
FIRST_M, REACH_M, STEP_M = 30, 8000, 10
TILE = "Copernicus_DSM_COG_10_N31_00_E077_00"
TILE_URL = f"https://copernicus-dem-30m.s3.amazonaws.com/{TILE}_DEM"


class Surface:
    """A geographic height grid. Anything outside it or marked no-data is NaN."""

    def __init__(self, heights: np.ndarray, west: float, north: float, dx: float, dy: float):
        """`west` and `north` are the centre of the top-left pixel."""
        self.heights, self.west, self.north, self.dx, self.dy = heights, west, north, dx, dy

    @classmethod
    def open(cls, path: Path) -> "Surface":
        with rasterio.open(path) as source:
            if source.crs.to_epsg() != 4326:
                raise ValueError(f"unexpected coordinate system {source.crs}")
            heights = source.read(1).astype("float64")
            if source.nodata is not None:
                heights[heights == source.nodata] = np.nan
            t = source.transform
            return cls(heights, t.c + t.a / 2, t.f + t.e / 2, t.a, -t.e)

    def _grid(self, lon, lat):
        return (np.asarray(lon) - self.west) / self.dx, (self.north - np.asarray(lat)) / self.dy

    def at(self, lon, lat) -> np.ndarray:
        """Bilinear height. NaN if any of the four neighbours is missing."""
        x, y = self._grid(lon, lat)
        rows, columns = self.heights.shape
        inside = (x >= 0) & (y >= 0) & (x <= columns - 1) & (y <= rows - 1)
        x, y = np.where(inside, x, 0), np.where(inside, y, 0)
        c = np.minimum(x.astype(int), columns - 2)
        r = np.minimum(y.astype(int), rows - 2)
        fx, fy = x - c, y - r
        h = self.heights
        value = (h[r, c] * (1 - fx) + h[r, c + 1] * fx) * (1 - fy) + (
            h[r + 1, c] * (1 - fx) + h[r + 1, c + 1] * fx
        ) * fy
        return np.where(inside, value, np.nan)

    def nearest(self, lon, lat) -> np.ndarray:
        """The raw pixel containing each position, for mask layers."""
        x, y = self._grid(lon, lat)
        return self.heights[np.rint(y).astype(int), np.rint(x).astype(int)]


@dataclass(frozen=True)
class Horizon:
    azimuths: np.ndarray  # degrees clockwise from true north
    angles: np.ndarray  # highest obstruction in each direction; NaN if any part of the ray is missing
    distances: np.ndarray  # how far away that obstruction is, in metres

    def towards(self, azimuth) -> np.ndarray:
        """Obstruction angle between bins, wrapping through north."""
        step = 360 / len(self.azimuths)
        position = np.mod(azimuth, 360) / step
        low = np.floor(position).astype(int) % len(self.azimuths)
        share = position - np.floor(position)
        return self.angles[low] * (1 - share) + self.angles[(low + 1) % len(self.azimuths)] * share


def horizon(
    surface: Surface, lon: float, lat: float, step_deg: float = AZIMUTH_STEP_DEG, first_m: float = FIRST_M
) -> Horizon:
    azimuths = np.arange(0, 360, step_deg, dtype=float)
    reach = np.arange(first_m, REACH_M + 1, STEP_M, dtype=float)
    az, distance = np.meshgrid(azimuths, reach, indexing="ij")
    there_lon, there_lat, _ = WGS84.fwd(np.full(az.shape, lon), np.full(az.shape, lat), az, distance)
    rise = surface.at(there_lon, there_lat) - surface.at(lon, lat)
    angle = np.degrees(np.arctan2(rise, distance))
    broken = np.isnan(angle).any(axis=1)
    best = np.where(np.isnan(angle), -90, angle).argmax(axis=1)
    rows = np.arange(len(azimuths))
    return Horizon(azimuths, np.where(broken, np.nan, angle[rows, best]), reach[best])
