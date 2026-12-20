"""Reading the Copernicus GLO-30 surface and estimating horizons (PRD 5.2).

The surface includes trees and buildings, so every angle here is an estimate of
what may block the sun, not a survey. Earth curvature and refraction are left
out; at the 8 km reach they change an angle by less than 0.04 degrees.
"""

import hashlib
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import rasterio
from pyproj import Geod
from rasterio.errors import RasterioError

WGS84 = Geod(ellps="WGS84")
AZIMUTH_STEP_DEG = 5
FIRST_M, REACH_M, STEP_M = 30, 8000, 10
TILE = "Copernicus_DSM_COG_10_N31_00_E077_00"
TILE_URL = f"https://copernicus-dem-30m.s3.amazonaws.com/{TILE}_DEM"


# Nothing on Earth's surface is outside these limits. The mask layers fit inside them too.
LOWEST_M, HIGHEST_M = -500, 9000


class TerrainError(ValueError):
    """A terrain file is missing, damaged, unsuitable or not the recorded one."""


def require_checksum(path: Path, expected: str) -> None:
    """A swapped tile opens normally, so only its checksum can show the change."""
    if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
        raise TerrainError(f"{path.name} does not match its recorded checksum")


class Surface:
    """A geographic height grid. Anything outside it or missing is NaN."""

    def __init__(self, heights: np.ndarray, west: float, north: float, dx: float, dy: float):
        """`west` and `north` are the centre of the top-left pixel."""
        self.heights, self.west, self.north, self.dx, self.dy = heights, west, north, dx, dy

    @classmethod
    def open(cls, path: Path) -> "Surface":
        try:
            with rasterio.open(path) as source:
                crs, layers, nodata, t = source.crs, source.count, source.nodata, source.transform
                heights = source.read(1).astype("float64")
        except (RasterioError, OSError) as error:
            raise TerrainError(f"{Path(path).name} cannot be read: {error}") from error
        if crs is None or crs.to_epsg() != 4326:
            raise TerrainError(f"unexpected coordinate system {crs}")
        if layers != 1 or min(heights.shape) < 2:
            raise TerrainError(f"expected one layer of heights, got {layers} of {heights.shape}")
        if t.b or t.d or t.a <= 0 or t.e >= 0:
            raise TerrainError("the grid is not aligned north up")
        if nodata is not None:
            heights[heights == nodata] = np.nan
        # Copernicus declares no gap value, so an impossible height is a gap as well.
        heights[~((heights >= LOWEST_M) & (heights <= HIGHEST_M))] = np.nan
        if np.isnan(heights).all():
            raise TerrainError(f"{Path(path).name} contains no heights")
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


class Mosaic(Surface):
    """One tile with a border taken from its neighbours, so that 8 km rays cross tile edges (AP-05).

    Positions are measured from the centre tile's own grid, exactly as Surface does for that tile alone,
    and only then moved by the border, so a position inside the centre tile gives bit for bit the same
    height as the single-tile reader.
    """

    def __init__(self, heights: np.ndarray, west: float, north: float, dx: float, dy: float, pad: int):
        super().__init__(heights, west, north, dx, dy)
        self.pad = pad

    @classmethod
    def join(cls, centre: Path, neighbours: dict[tuple[int, int], Path | None], pad: int, reader=None) -> "Mosaic":
        """`neighbours` maps (row step, column step), each -1, 0 or 1, to a tile path; None for a missing tile.

        A missing neighbour leaves its border missing (NaN), so a ray into it becomes a gap, as before.
        """
        reader = reader or Surface.open
        middle = reader(centre)
        rows, columns = middle.heights.shape
        heights = np.full((rows + 2 * pad, columns + 2 * pad), np.nan)
        for (dr, dc), path in neighbours.items():
            if path is None:
                continue
            tile = middle if (dr, dc) == (0, 0) else reader(path)
            if tile.heights.shape != (rows, columns) or tile.dx != middle.dx or tile.dy != middle.dy:
                raise TerrainError(f"{Path(path).name} does not share the centre tile's grid")
            r0, c0 = pad + dr * rows, pad + dc * columns
            top, left = max(r0, 0), max(c0, 0)
            bottom, right = min(r0 + rows, heights.shape[0]), min(c0 + columns, heights.shape[1])
            heights[top:bottom, left:right] = tile.heights[top - r0:bottom - r0, left - c0:right - c0]
        return cls(heights, middle.west, middle.north, middle.dx, middle.dy, pad)

    def at(self, lon, lat) -> np.ndarray:
        x, y = self._grid(lon, lat)
        p = self.pad
        rows, columns = self.heights.shape
        inside = (x >= -p) & (y >= -p) & (x <= columns - 1 - p) & (y <= rows - 1 - p)
        x, y = np.where(inside, x, 0), np.where(inside, y, 0)
        c = np.minimum(np.floor(x).astype(int), columns - 2 - p)
        r = np.minimum(np.floor(y).astype(int), rows - 2 - p)
        fx, fy = x - c, y - r
        h = self.heights
        value = (h[r + p, c + p] * (1 - fx) + h[r + p, c + p + 1] * fx) * (1 - fy) + (
            h[r + p + 1, c + p] * (1 - fx) + h[r + p + 1, c + p + 1] * fx
        ) * fy
        return np.where(inside, value, np.nan)

    def nearest(self, lon, lat) -> np.ndarray:
        x, y = self._grid(lon, lat)
        return self.heights[np.rint(y).astype(int) + self.pad, np.rint(x).astype(int) + self.pad]
