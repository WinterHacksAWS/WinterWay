"""Check Copernicus GLO-30 along the real road: python -m scripts.validate_terrain

Downloads one tile and its quality masks to data/raw (about 90 MB, not
committed), then records the tile's identity, coverage, quality, agreement with
an independent elevation source, and the behaviour of the horizon and sun
geometry in docs/evidence/m2-terrain.json.
"""

import json
import re
import time
from collections import Counter

import numpy as np
import pandas as pd
import pvlib
import pyproj

from backend.io.route_asset import current_route
from scripts.common import EVIDENCE, RAW, ROOT, ROUTES, fetch, now_utc, sha256, write_json
from scripts.terrain import FIRST_M, REACH_M, STEP_M, TILE, TILE_URL, WGS84, Surface, horizon, require_checksum

LAYERS = {
    "DEM": f"{TILE}_DEM.tif",
    "EDM": f"AUXFILES/{TILE}_EDM.tif",
    "FLM": f"AUXFILES/{TILE}_FLM.tif",
    "HEM": f"AUXFILES/{TILE}_HEM.tif",
}
EDITING = {0: "void", 1: "not edited", 2: "filled from another source", 3: "interpolated", 4: "smoothed",
           7: "flattened", 9: "lake", 10: "river", 12: "morphed", 13: "shifted"}
FILLING = {0: "void", 1: "edited", 2: "not filled", 3: "ASTER", 4: "SRTM90", 5: "SRTM30", 6: "GMTED2010",
           7: "SRTM30plus", 8: "TerraSAR-X", 9: "AW3D30"}
SUN_DATE = "2026-01-22"
SOURCE = ROOT / "data" / "terrain" / "source-manifest.json"


def download() -> tuple[dict, dict]:
    """The tile and its masks. A file that differs from the recorded one is refused."""
    recorded = json.loads(SOURCE.read_text(encoding="utf-8"))["files"] if SOURCE.exists() else {}
    paths, files = {}, {}
    for layer, name in LAYERS.items():
        path = RAW / name.split("/")[-1]
        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(fetch(f"{TILE_URL}/{name}"))
        if layer in recorded:
            require_checksum(path, recorded[layer]["sha256"])
        paths[layer] = path
        files[layer] = {"url": f"{TILE_URL}/{name}", "bytes": path.stat().st_size, "sha256": sha256(path.read_bytes())}
    return paths, files


def srtm(samples) -> np.ndarray:
    """Heights from NASA's SRTM, a separate radar mission, for comparison only."""
    heights = []
    for i in range(0, len(samples), 100):
        where = "|".join(f"{s.lat:.6f},{s.lon:.6f}" for s in samples[i : i + 100])
        answer = json.loads(fetch("https://api.opentopodata.org/v1/srtm30m", {"locations": where, "interpolation": "bilinear"}))
        heights += [r["elevation"] for r in answer["results"]]
        time.sleep(1.5)
    return np.array(heights, dtype=float)


def on_copernicus_geoid(heights: np.ndarray, lon: np.ndarray, lat: np.ndarray) -> np.ndarray:
    """SRTM heights are above the EGM96 geoid and Copernicus heights above EGM2008."""
    pyproj.network.set_network_enabled(True)  # PROJ downloads the two geoid grids.
    move = pyproj.Transformer.from_crs("EPSG:4326+5773", "EPSG:4326+3855", always_xy=True, only_best=True)
    return move.transform(lon, lat, heights)[2]


def spread(values) -> dict:
    values = np.asarray(values, dtype=float)
    values = values[~np.isnan(values)]
    return {
        "count": len(values),
        "median": round(float(np.median(values)), 2),
        "p95": round(float(np.percentile(values, 95)), 2),
        "max": round(float(values.max()), 2),
    }


def sun_reference() -> dict:
    """The worked example published with NREL's Solar Position Algorithm."""
    when = pd.DatetimeIndex(["2003-10-17 12:30:30-07:00"])
    p = pvlib.solarposition.spa_python(
        when, 39.742476, -105.1786, altitude=1830.14, pressure=82000, temperature=11, delta_t=67
    ).iloc[0]
    return {
        "published_zenith_deg": 50.11162, "computed_zenith_deg": round(p.apparent_zenith, 5),
        "published_azimuth_deg": 194.34024, "computed_azimuth_deg": round(p.azimuth, 5),
    }


def facing(surface: Surface, lon: float, lat: float) -> float:
    """Downhill direction of the ground around a point, degrees from north."""
    reach = 100
    n, e, s, w = (surface.at(*WGS84.fwd(lon, lat, az, reach)[:2]) for az in (0, 90, 180, 270))
    return float(np.degrees(np.arctan2(w - e, s - n)) % 360)


def main() -> None:
    asset = current_route(ROUTES)
    samples = asset.samples
    lon, lat = np.array([s.lon for s in samples]), np.array([s.lat for s in samples])
    paths, files = download()
    surface = Surface.open(paths["DEM"])
    stated = fetch(f"{TILE_URL}/AUXFILES/{TILE.replace('_COG', '')}_ACM.kml").decode()
    accuracy = [float(v) for v in re.findall(r"<value>([\d.]+)</value>", stated)]

    write_json(
        SOURCE,
        {
            "format": "ww.terrain-source.v1",
            "product": "Copernicus DEM GLO-30 (DSM), WorldDEM from TanDEM-X",
            "tile": TILE, "product_created": "2019-10-18", "checked_utc": now_utc(),
            "horizontal": "WGS84 geographic, 1 arc-second", "vertical": "metres above the EGM2008 geoid",
            "files": files,
            "licence": "Free use under the Copernicus DEM licence (INFO/eula_F.pdf in the tile).",
            "attribution": "© DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018 provided under COPERNICUS by the European Union and ESA; all rights reserved",
        },
    )

    heights = surface.at(lon, lat)
    horizons = [horizon(surface, s.lon, s.lat) for s in samples]
    angles = np.array([h.angles for h in horizons])
    distances = np.array([h.distances for h in horizons])
    srtm_egm96 = srtm(samples)
    reference = on_copernicus_geoid(srtm_egm96, lon, lat)
    gap = heights - reference

    fine = samples[::10]
    directions = np.arange(0, 360, 1.0)
    coarse_error = np.concatenate(
        [np.abs(horizon(surface, s.lon, s.lat, 1).angles - horizons[i * 10].towards(directions)) for i, s in enumerate(fine)]
    )

    mask = Surface.open(paths["FLM"])
    filling = mask.nearest(lon, lat).astype(int)
    directions_deg = np.arange(0, 360, 360 / angles.shape[1])
    patched_horizon = np.array(
        [
            mask.nearest(*WGS84.fwd(np.full(len(directions_deg), s.lon), np.full(len(directions_deg), s.lat), directions_deg, h.distances)[:2]) != 2
            for s, h in zip(samples, horizons)
        ]
    )
    editing = Surface.open(paths["EDM"]).nearest(lon, lat).astype(int)
    original = filling == 2
    error = Surface.open(paths["HEM"]).nearest(lon, lat)

    minutes = pd.date_range(f"{SUN_DATE} 00:00", f"{SUN_DATE} 23:50", freq="10min", tz="Asia/Kolkata")
    sun = pvlib.solarposition.spa_python(minutes, float(lat.mean()), float(lon.mean()), altitude=float(np.mean(heights)))
    day = sun[sun.apparent_elevation > 0]

    def in_shade(found):
        return np.array([day.apparent_elevation.values <= h.towards(day.azimuth.values) for h in found])

    shaded = in_shade(horizons)
    far_only = in_shade([horizon(surface, s.lon, s.lat, first_m=100) for s in samples])
    aspect = np.array([facing(surface, s.lon, s.lat) for s in samples])
    north, south = (aspect <= 45) | (aspect >= 315), (aspect >= 135) & (aspect <= 225)
    noon = day.apparent_elevation.idxmax()

    place = {}
    for w in asset.manifest["measurements"]["waypoints"]:
        x, y = w["road_lon_lat"]
        h = horizon(surface, x, y)
        place[w["waypoint_id"]] = {
            "height_m": round(float(surface.at(x, y)), 1),
            "horizon_deg": {d: round(float(h.towards(a)), 1) for d, a in (("N", 0), ("E", 90), ("SE", 135), ("S", 180), ("SW", 225), ("W", 270))},
        }

    west, east = surface.west, surface.west + surface.dx * (surface.heights.shape[1] - 1)
    south_edge = surface.north - surface.dy * (surface.heights.shape[0] - 1)
    margin_km = {
        "west": WGS84.inv(west, lat.mean(), lon.min(), lat.mean())[2] / 1000,
        "east": WGS84.inv(lon.max(), lat.mean(), east, lat.mean())[2] / 1000,
        "south": WGS84.inv(lon.mean(), south_edge, lon.mean(), lat.min())[2] / 1000,
        "north": WGS84.inv(lon.mean(), lat.max(), lon.mean(), surface.north)[2] / 1000,
    }
    report = {
        "checked_utc": now_utc(),
        "route_version": asset.version,
        "tile": TILE,
        "samples": len(samples),
        "settings": {"azimuths": angles.shape[1], "first_m": FIRST_M, "reach_m": REACH_M, "step_m": STEP_M},
        "coverage": {
            "samples_without_height": int(np.isnan(heights).sum()),
            "horizon_directions_missing": int(np.isnan(angles).sum()),
            "horizon_directions_total": int(angles.size),
            "tile_margin_beyond_route_km": {k: round(v, 1) for k, v in margin_km.items()},
        },
        "quality_at_samples": {
            "editing_mask": {EDITING.get(int(k), str(k)): v for k, v in Counter(editing).items()},
            "filling_mask": {FILLING.get(int(k), str(k)): v for k, v in Counter(filling).items()},
            "height_error_m_where_stated": spread(error),
            "samples_without_an_error_estimate": int(np.isnan(error).sum()),
            "void_pixels_in_tile": int((mask.heights == 0).sum()),
            "tile_vertical_accuracy_m": {"le90": accuracy[0], "le68": accuracy[1]},
            "patched_samples": [
                {
                    "segment_id": s.segment_id, "chainage_m": s.chainage_mm / 1000,
                    "source": FILLING[int(code)], "differs_from_srtm_m": round(float(d), 1),
                }
                for s, code, d in zip(samples, filling, gap) if code != 2
            ],
        },
        "heights_m": {"lowest": round(float(heights.min()), 1), "highest": round(float(heights.max()), 1)},
        "compared_with_srtm_m": {
            "original_pixels": {"mean": round(float(gap[original].mean()), 2), "absolute": spread(np.abs(gap[original]))},
            "patched_pixels": {"mean": round(float(gap[~original].mean()), 2), "absolute": spread(np.abs(gap[~original]))},
            "srtm_moved_to_egm2008_by_m": [round(float(v), 2) for v in ((reference - srtm_egm96).min(), (reference - srtm_egm96).max())],
            "note": "SRTM is a separate radar mission from 2000, read through OpenTopoData and moved to the EGM2008 geoid. Pixels patched with SRTM are not an independent comparison.",
        },
        "horizon_deg": {
            "all_directions": spread(angles),
            "share_set_within_100_m": round(float((distances <= 100).mean()), 3),
            "share_set_by_patched_ground": round(float(patched_horizon.mean()), 3),
            "samples_with_over_a_quarter_set_by_patched_ground": int((patched_horizon.mean(axis=1) > 0.25).sum()),
            "share_set_beyond_7_km": round(float((distances >= 7000).mean()), 3),
            "five_degree_bins_versus_one_degree_rays": spread(coarse_error),
        },
        "sun": {
            "algorithm_check": sun_reference(),
            "date": SUN_DATE,
            "noon_ist": noon.strftime("%H:%M"),
            "noon_elevation_deg": round(float(day.apparent_elevation.max()), 2),
            "noon_azimuth_deg": round(float(day.azimuth[noon]), 1),
            "daylight_time_in_terrain_shade": {
                "all_samples": round(float(shaded.mean()), 3),
                "north_facing": round(float(shaded[north].mean()), 3), "north_facing_samples": int(north.sum()),
                "south_facing": round(float(shaded[south].mean()), 3), "south_facing_samples": int(south.sum()),
                "all_samples_ignoring_the_nearest_100_m": round(float(far_only.mean()), 3),
            },
        },
        "waypoints": place,
    }
    write_json(EVIDENCE / "m2-terrain.json", report)
    print(json.dumps(report, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
