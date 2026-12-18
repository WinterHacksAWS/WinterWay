"""Build the processed research dataset from stored raw files: python -m scripts.research.build

Offline and deterministic: reads only data/raw/research/ files listed, with
matching checksums, in data/research/raw-manifest.json. Writes
data/research/processed/ and data/research/processed-manifest.json.

Missing values stay missing. Nothing is averaged across sources. No record
from January 2026 IST may appear; the build stops if one does.
"""

import gzip
import io
import json
import math
import subprocess
from datetime import UTC, date, datetime, timedelta

import numpy as np
import pandas as pd

from scripts.common import now_utc, sha256
from scripts.research.common import CLASSES, array_meta, HOLDOUT_END, HOLDOUT_START, IST, OUT, RAW, SOURCES, load_manifest, season_of

PROCESSED = OUT / "processed"
EXPECTED_UNITS = {
    "temperature_2m": "°C", "dew_point_2m": "°C", "relative_humidity_2m": "%", "precipitation": "mm", "rain": "mm",
    "snowfall": "cm", "cloud_cover": "%", "wind_speed_10m": "km/h", "shortwave_radiation": "W/m²",
    "soil_temperature_0_to_7cm": "°C", "snow_depth": "m",
}
ACCUMULATED = {"precipitation", "rain", "snowfall", "shortwave_radiation"}
PROVIDER_ALIGNMENT = {True: "preceding-hour sum ending at time_utc", False: "instantaneous at time_utc"}


class BuildError(RuntimeError):
    pass


def _verified_files() -> dict:
    manifest = load_manifest()
    files = {}
    for rel, entry in manifest["files"].items():
        if entry["class"] not in CLASSES or entry["class"] == "SYNTHETIC":
            raise BuildError(f"{rel}: class {entry['class']} cannot enter the historical dataset")
        body = (RAW / rel).read_bytes()
        if sha256(body) != entry["sha256"]:
            raise BuildError(f"{rel}: checksum differs from the manifest")
        files[rel] = (entry, body)
    return files


def _guard(times: pd.Series, what: str) -> None:
    t = pd.to_datetime(times, utc=True)
    bad = (t >= HOLDOUT_START) & (t < HOLDOUT_END)
    if bad.any():
        raise BuildError(f"{what}: {int(bad.sum())} records fall in January 2026 IST")


# --- Open-Meteo hourly ---------------------------------------------------------------------

def open_meteo_rows(files: dict, locs: dict) -> pd.DataFrame:
    frames = []
    for rel, (entry, body) in sorted(files.items()):
        if not entry["source"].startswith("om_"):
            continue
        source = entry["source"]
        cfg = SOURCES["sources"][source]
        payload = json.loads(body)
        payload = payload if isinstance(payload, list) else [payload]
        if len(payload) != len(entry["locations"]):
            raise BuildError(f"{rel}: {len(payload)} answers for {len(entry['locations'])} locations")
        for loc_id, answer in zip(entry["locations"], payload):
            hourly, units = answer["hourly"], answer["hourly_units"]
            times = pd.to_datetime(hourly["time"], utc=True)
            for var in cfg["hourly"]:
                if units.get(var) != EXPECTED_UNITS[var]:
                    raise BuildError(f"{rel}: {var} unit {units.get(var)!r}")
                values = pd.array(hourly[var], dtype="Float64")
                frames.append(pd.DataFrame({
                    "time_utc": times,
                    "location_id": loc_id,
                    "source": source,
                    "class": entry["class"],
                    "model": cfg["model"],
                    "variable": var,
                    "value": values,
                    "unit": EXPECTED_UNITS[var],
                    "original_variable": var,
                    "time_meaning": PROVIDER_ALIGNMENT[var in ACCUMULATED],
                    "transformation": "none (Open-Meteo height adjustment applied by provider)" if cfg["elevation"] == "default" else "none (grid-cell value, elevation=nan)",
                    "spatial_resolution": cfg["resolution"],
                    "grid_lat": answer["latitude"],
                    "grid_lon": answer["longitude"],
                    "grid_elevation_m": answer.get("elevation"),
                    "quality_flag": np.where(pd.isna(values), "MISSING_IN_SOURCE", "OK"),
                    "raw_file": rel,
                    "retrieved_utc": entry["retrieved_utc"],
                }))
    df = pd.concat(frames, ignore_index=True)
    _guard(df["time_utc"], "hourly")
    df["time_ist"] = (df["time_utc"] + IST).dt.tz_localize(None)
    df["date_ist"] = (df["time_utc"] - pd.Timedelta(minutes=30) + IST).dt.date  # an accumulation ending at :30 IST belongs to the hour before it
    df["season"] = [season_of(d) for d in df["date_ist"]]
    return df


# --- NASA POWER daily ----------------------------------------------------------------------

def power_rows(files: dict) -> pd.DataFrame:
    rows = []
    for rel, (entry, body) in sorted(files.items()):
        if entry["source"] != "nasa_power":
            continue
        payload = json.loads(body)
        fill = payload["header"]["fill_value"]
        lon, lat, elev = payload["geometry"]["coordinates"]
        for var, series in payload["properties"]["parameter"].items():
            unit = payload["parameters"][var]["units"]
            for day, value in series.items():
                d = datetime.strptime(day, "%Y%m%d").date()
                if (d.year, d.month) == (2026, 1):
                    raise BuildError(f"{rel}: January 2026 present")
                missing = value is None or value == fill
                rows.append({
                    "date_local_solar": d, "location_id": entry["locations"][0], "source": "nasa_power", "class": entry["class"],
                    "model": "MERRA-2 via POWER", "variable": var, "value": None if missing else float(value), "unit": unit,
                    "original_variable": var, "transformation": "none",
                    "time_meaning": "daily value over the local solar day (about UTC+5:09 here; IST is UTC+5:30)",
                    "spatial_resolution": SOURCES["sources"]["nasa_power"]["resolution"],
                    "grid_lat": lat, "grid_lon": lon, "grid_elevation_m": elev,
                    "quality_flag": "MISSING_IN_SOURCE" if missing else "OK", "raw_file": rel, "retrieved_utc": entry["retrieved_utc"],
                    "season": season_of(d),
                })
    return pd.DataFrame(rows)


# --- IMD gridded rainfall -----------------------------------------------------------------

def imd_cell(lat: float, lon: float) -> tuple[int, int, float, float]:
    """Nearest IMD 0.25 degree grid point: (lat index, lon index, lat, lon)."""
    j = round((lat - 6.5) / 0.25)
    i = round((lon - 66.5) / 0.25)
    return j, i, 6.5 + 0.25 * j, 66.5 + 0.25 * i


def imd_rows(files: dict, locs: dict, days: set[date]) -> pd.DataFrame:
    rows = []
    for rel, (entry, body) in sorted(files.items()):
        if entry["source"] != "imd_rf025":
            continue
        year = entry["year"]
        grid = np.frombuffer(body, "<f4").reshape(-1, 129, 135)
        for p in locs["weather_points"]:
            j, i, glat, glon = imd_cell(p["lat"], p["lon"])
            for n in range(grid.shape[0]):
                d = date(year, 1, 1) + timedelta(days=n)
                if d not in days:
                    continue
                value = float(grid[n, j, i])
                missing = value <= -998
                flag = "MISSING_IN_SOURCE" if missing else "OK"
                if d == date(2025, 12, 31):
                    continue  # its 24-hour window may run into 1 January 2026 IST; dropped, see quality report
                rows.append({
                    "date_ist": d, "location_id": p["location_id"], "source": "imd_rf025", "class": entry["class"],
                    "model": "IMD gauge-based gridded rainfall (Pai et al. 2014)", "variable": "rainfall", "value": None if missing else value,
                    "unit": "mm", "original_variable": "rf (yearly binary record)", "transformation": "nearest 0.25 degree grid point; no interpolation",
                    "time_meaning": "IMD daily total for the date; exact 24-hour window not stated on the download page (tested in the quality report)",
                    "spatial_resolution": "0.25 degree", "grid_lat": glat, "grid_lon": glon, "grid_elevation_m": None,
                    "quality_flag": flag, "raw_file": rel, "retrieved_utc": entry["retrieved_utc"], "season": season_of(d),
                })
    return pd.DataFrame(rows)


# --- MODIS ----------------------------------------------------------------------------------

SNOW_CODES = {200: "MISSING", 201: "NO_DECISION", 211: "NIGHT", 237: "INLAND_WATER", 239: "OCEAN", 250: "CLOUD", 254: "DETECTOR_SATURATED", 255: "FILL"}


def _modis_arrays(entry: dict, body: bytes) -> dict:
    npz = np.load(io.BytesIO(body))
    return {m["key"]: (array_meta(entry, m), npz[f"a{i}"]) for i, m in enumerate(entry["array_index"])}


def _latest_items(arrays: dict) -> tuple[list[str], list[str]]:
    """One granule per product and date: the latest production. Returns (kept, dropped)."""
    best: dict[tuple, str] = {}
    for m, _ in arrays.values():
        key = (m["item_id"][:3], m["date"])
        cur = best.get(key)
        if cur is None or m["item_id"].rsplit(".", 1)[1] > cur.rsplit(".", 1)[1]:
            best[key] = m["item_id"]
    kept = sorted(set(best.values()))
    dropped = sorted({m["item_id"] for m, _ in arrays.values()} - set(kept))
    return kept, dropped


DUPLICATES_DROPPED: list[str] = []


def _unique_pixels(samples: list[dict], pixels: list, segment: str) -> list[tuple[int, int]]:
    seen = []
    for s, px in zip(samples, pixels):
        if s["segment_id"] == segment and tuple(px) not in seen:
            seen.append(tuple(px))
    return seen


def modis_snow_rows(files: dict, locs: dict) -> pd.DataFrame:
    rows = []
    samples = locs["samples"]
    segments = [s["segment_id"] for s in locs["segments"]]
    for rel, (entry, body) in sorted(files.items()):
        if entry["source"] != "modis_snow":
            continue
        arrays = _modis_arrays(entry, body)
        items, dropped = _latest_items(arrays)
        DUPLICATES_DROPPED.extend(dropped)
        for item in items:
            snow_m, snow = arrays.get(f"{item}|NDSI_Snow_Cover", (None, None))
            qa_m, qa = arrays.get(f"{item}|NDSI_Snow_Cover_Basic_QA", (None, None))
            if snow is None:
                continue
            d = date.fromisoformat(snow_m["date"])
            if (d.year, d.month) == (2026, 1):
                raise BuildError(f"{rel}: January 2026 present")
            platform = "Terra" if item.startswith("MOD") else "Aqua"
            for seg in segments:
                px = _unique_pixels(samples, snow_m["sample_pixels"], seg)
                vals = [int(snow[r, c]) for r, c in px]
                qas = [int(qa[r, c]) if qa is not None else None for r, c in px]
                snowy = [v for v in vals if 1 <= v <= 100]
                clear = [v for v in vals if 0 <= v <= 100]
                codes = {name: sum(v == code for v in vals) for code, name in SNOW_CODES.items()}
                rows.append({
                    "date": d, "segment_id": seg, "platform": platform, "source": "modis_snow", "class": entry["class"],
                    "pixels": len(vals), "clear_pixels": len(clear), "snow_pixels": len(snowy),
                    "no_snow_pixels": sum(v == 0 for v in vals),
                    "cloud_pixels": codes["CLOUD"], "night_pixels": codes["NIGHT"], "other_unusable_pixels": len(vals) - len(clear) - codes["CLOUD"] - codes["NIGHT"],
                    "mean_ndsi_snow_cover_of_snow_pixels": round(sum(snowy) / len(snowy), 1) if snowy else None,
                    "qa_best_or_good_pixels": sum(q in (0, 1) for q in qas if q is not None),
                    "snow_observed": (len(snowy) > 0) if clear else None,
                    "quality_flag": "OK" if clear else "NO_CLEAR_PIXEL",
                    "original_variable": "NDSI_Snow_Cover (0-100 = snow cover where NDSI > 0; 0 = no snow), NDSI_Snow_Cover_Basic_QA",
                    "transformation": "count of distinct 500 m pixels under the segment's road samples; no threshold applied",
                    "spatial_resolution": "500 m", "item_id": item, "raw_file": rel, "retrieved_utc": entry["retrieved_utc"], "season": season_of(d),
                })
    return pd.DataFrame(rows)


def modis_lst_rows(files: dict, locs: dict) -> pd.DataFrame:
    rows = []
    samples = locs["samples"]
    segments = [s["segment_id"] for s in locs["segments"]]
    for rel, (entry, body) in sorted(files.items()):
        if entry["source"] != "modis_lst":
            continue
        arrays = _modis_arrays(entry, body)
        items, dropped = _latest_items(arrays)
        DUPLICATES_DROPPED.extend(dropped)
        for item in items:
            for part in ("Day", "Night"):
                lst_m, lst = arrays.get(f"{item}|LST_{part}_1km", (None, None))
                qc_m, qc = arrays.get(f"{item}|QC_{part}", (None, None))
                vt_m, vt = arrays.get(f"{item}|{part}_view_time", (None, None))
                if lst is None:
                    continue
                d = date.fromisoformat(lst_m["date"])
                if (d.year, d.month) == (2026, 1):
                    raise BuildError(f"{rel}: January 2026 present")
                for seg in segments:
                    px = _unique_pixels(samples, lst_m["sample_pixels"], seg)
                    good, times = [], []
                    for r, c in px:
                        raw = int(lst[r, c])
                        q = int(qc[r, c]) if qc is not None else 3
                        if raw == 0 or (q & 0b11) not in (0, 1):
                            continue
                        good.append(raw * 0.02 - 273.15)
                        if vt is not None and int(vt[r, c]) != 255:
                            times.append(int(vt[r, c]) * 0.1)
                    rows.append({
                        "date": d, "segment_id": seg, "overpass": part.upper(), "source": "modis_lst", "class": entry["class"],
                        "pixels": len(px), "valid_pixels": len(good),
                        "lst_mean_c": round(float(np.mean(good)), 2) if good else None,
                        "lst_min_c": round(min(good), 2) if good else None,
                        "lst_max_c": round(max(good), 2) if good else None,
                        "view_time_local_solar_h": round(float(np.mean(times)), 2) if times else None,
                        "quality_flag": "OK" if good else "NO_VALID_PIXEL",
                        "original_variable": f"LST_{part}_1km (K x 50), QC_{part}, {part}_view_time",
                        "transformation": "value*0.02-273.15; pixels kept only when QC bits 0-1 are 00 or 01; mean of distinct 1 km pixels",
                        "spatial_resolution": "1 km", "item_id": item, "raw_file": rel, "retrieved_utc": entry["retrieved_utc"], "season": season_of(d),
                    })
    return pd.DataFrame(rows)


# --- Derived features -----------------------------------------------------------------------

def wet_bulb_stull(t_c: np.ndarray, rh: np.ndarray) -> np.ndarray:
    """Stull (2011), J. Appl. Meteor. Climatol. 50:2267. Valid for RH 5-99% and T -20 to 50 C; outside it, NaN."""
    t = np.asarray(t_c, float)
    r = np.asarray(rh, float)
    tw = (t * np.arctan(0.151977 * np.sqrt(r + 8.313659)) + np.arctan(t + r) - np.arctan(r - 1.676331)
          + 0.00391838 * r ** 1.5 * np.arctan(0.023101 * r) - 4.686035)
    ok = (r >= 5) & (r <= 99) & (t >= -20) & (t <= 50)
    return np.where(ok, tw, np.nan)


def relative_humidity(t_c, td_c):
    """Magnus form (Alduchov and Eskridge 1996) over water, percent."""
    a, b = 17.625, 243.04
    return 100 * np.exp(a * td_c / (b + td_c) - a * t_c / (b + t_c))


def snow_ratio_check(hourly: pd.DataFrame) -> dict:
    """How the provider's snowfall (cm) relates to precipitation (mm) in hours cold enough to be all snow."""
    out = {}
    for source in ("om_era5_points", "om_ifs", "om_gfs_hist"):
        w = hourly[hourly["source"] == source].pivot_table(index=["location_id", "time_utc"], columns="variable", values="value", aggfunc="first")
        if not {"snowfall", "precipitation", "temperature_2m"} <= set(w.columns):
            continue
        cold = w[(w["temperature_2m"] <= -5) & (w["precipitation"] >= 0.5)].dropna(subset=["snowfall", "precipitation"])
        ratio = (cold["snowfall"] / cold["precipitation"]).astype(float)
        out[source] = {"hours": int(len(ratio)), "median_cm_per_mm": None if ratio.empty else round(float(ratio.median()), 3),
                       "p05": None if ratio.empty else round(float(ratio.quantile(0.05)), 3), "p95": None if ratio.empty else round(float(ratio.quantile(0.95)), 3)}
    return out


def daily_features(hourly: pd.DataFrame, cm_per_mm: float | None) -> pd.DataFrame:
    w = hourly.pivot_table(index=["source", "location_id", "date_ist", "time_utc"], columns="variable", values="value", aggfunc="first").astype(float)
    w = w.reset_index()
    if "dew_point_2m" in w and "temperature_2m" in w:
        rh = w["relative_humidity_2m"] if "relative_humidity_2m" in w else pd.Series(np.nan, index=w.index)
        rh = rh.fillna(pd.Series(relative_humidity(w["temperature_2m"], w["dew_point_2m"]), index=w.index))
        w["wet_bulb_c"] = wet_bulb_stull(w["temperature_2m"], rh)
        w["dew_point_depression_c"] = w["temperature_2m"] - w["dew_point_2m"]
    g = w.groupby(["source", "location_id", "date_ist"])
    feats = pd.DataFrame({"hours_present": g["time_utc"].count()})

    def full(col, fn):
        if col not in w:
            return None
        s = g[col].agg(fn)
        n = g[col].count()
        return s.where(n == 24)  # a day statistic needs all 24 hours; otherwise it stays missing

    spec = {
        "t2m_min_c": ("temperature_2m", "min"), "t2m_max_c": ("temperature_2m", "max"), "t2m_mean_c": ("temperature_2m", "mean"),
        "td_min_c": ("dew_point_2m", "min"), "dpd_min_c": ("dew_point_depression_c", "min"), "wet_bulb_min_c": ("wet_bulb_c", "min"),
        "precip_sum_mm": ("precipitation", "sum"), "snowfall_sum_cm": ("snowfall", "sum"),
        "soil0_7_min_c": ("soil_temperature_0_to_7cm", "min"), "soil0_7_max_c": ("soil_temperature_0_to_7cm", "max"),
        "snow_depth_max_m": ("snow_depth", "max"),
    }
    for name, (col, fn) in spec.items():
        s = full(col, fn)
        if s is not None:
            feats[name] = s
    if "temperature_2m" in w:
        below = (w["temperature_2m"] <= 0).where(w["temperature_2m"].notna())
        feats["hours_t2m_at_or_below_0c"] = below.groupby([w["source"], w["location_id"], w["date_ist"]]).sum(min_count=24)
        feats["air_crossed_0c"] = ((feats["t2m_min_c"] < 0) & (feats["t2m_max_c"] > 0)).astype("boolean").mask(feats["t2m_min_c"].isna())
    if {"precipitation", "temperature_2m"} <= set(w.columns):
        both = ((w["precipitation"] > 0) & (w["temperature_2m"] <= 0)).where(w["precipitation"].notna() & w["temperature_2m"].notna())
        feats["hours_precip_with_t2m_at_or_below_0c"] = both.groupby([w["source"], w["location_id"], w["date_ist"]]).sum(min_count=24)
        feats["precip_hours"] = (w["precipitation"] > 0).where(w["precipitation"].notna()).groupby([w["source"], w["location_id"], w["date_ist"]]).sum(min_count=24)
    if "snowfall" in w:
        feats["snowfall_hours"] = (w["snowfall"] > 0).where(w["snowfall"].notna()).groupby([w["source"], w["location_id"], w["date_ist"]]).sum(min_count=24)
    if "soil0_7_min_c" in feats:
        feats["soil0_7_crossed_0c"] = ((feats["soil0_7_min_c"] < 0) & (feats["soil0_7_max_c"] > 0)).astype("boolean").mask(feats["soil0_7_min_c"].isna())
    if cm_per_mm and {"snowfall_sum_cm", "precip_sum_mm"} <= set(feats.columns):
        frac = (feats["snowfall_sum_cm"] / cm_per_mm) / feats["precip_sum_mm"]
        feats["provider_snow_fraction"] = frac.where(feats["precip_sum_mm"] > 0).clip(upper=1.0)
    feats = feats.reset_index()
    feats["season"] = [season_of(d) for d in feats["date_ist"]]
    # persistence: consecutive days within a season and series
    for col, name in (("snowfall_sum_cm", "consecutive_snowfall_days"), ("snow_depth_max_m", "consecutive_snow_on_ground_days")):
        if col in feats:
            feats[name] = _run_lengths(feats, col)
    feats["class"] = "MODELLED"
    feats["derivation"] = "daily statistics over the 24 hourly values of the IST day; a statistic is missing unless all 24 are present"
    return feats


def _run_lengths(feats: pd.DataFrame, col: str) -> pd.Series:
    out = pd.Series(pd.NA, index=feats.index, dtype="Int64")
    for _, idx in feats.groupby(["source", "location_id", "season"]).groups.items():
        sub = feats.loc[idx].sort_values("date_ist")
        run, prev = 0, None
        for i, row in sub.iterrows():
            v = row[col]
            if pd.isna(v) or (prev is not None and (row["date_ist"] - prev).days != 1):
                run = 0 if pd.isna(v) else (1 if v > 0 else 0)
                out[i] = pd.NA if pd.isna(v) else run
            else:
                run = run + 1 if v > 0 else 0
                out[i] = run
            prev = row["date_ist"]
    return out


# --- Comparisons ---------------------------------------------------------------------------

def _stats(a: pd.Series, b: pd.Series, wet: float | None = None) -> dict:
    j = pd.concat([a.rename("a"), b.rename("b")], axis=1).dropna().astype(float)
    if len(j) < 3:
        return {"n": int(len(j))}
    d = j["a"] - j["b"]
    out = {"n": int(len(j)), "mean_a": round(j["a"].mean(), 3), "mean_b": round(j["b"].mean(), 3), "mean_diff_a_minus_b": round(d.mean(), 3),
           "mae": round(d.abs().mean(), 3), "diff_p05": round(d.quantile(0.05), 3), "diff_p95": round(d.quantile(0.95), 3),
           "pearson_r": None if j["a"].std() == 0 or j["b"].std() == 0 else round(float(np.corrcoef(j["a"], j["b"])[0, 1]), 3)}
    if wet is not None:
        wa, wb = j["a"] >= wet, j["b"] >= wet
        out.update({"wet_both": int((wa & wb).sum()), "wet_a_only": int((wa & ~wb).sum()), "wet_b_only": int((~wa & wb).sum()), "dry_both": int((~wa & ~wb).sum())})
    return out


def comparisons(feats: pd.DataFrame, power: pd.DataFrame, imd: pd.DataFrame, hourly: pd.DataFrame, snow: pd.DataFrame, lst: pd.DataFrame, locs: dict) -> tuple[list, dict]:
    rows = []
    f = feats.set_index(["source", "location_id", "date_ist"])
    pw = power.pivot_table(index=["location_id", "date_local_solar"], columns="variable", values="value", aggfunc="first")
    pw.index = pw.index.set_names(["location_id", "date_ist"])
    im = imd.set_index(["location_id", "date_ist"])["value"]
    for p in [x["location_id"] for x in locs["weather_points"]]:
        era = f.loc["om_era5_points"].loc[p] if ("om_era5_points", p) in {(s, l) for s, l, _ in f.index} else None
        if era is None:
            continue
        for other, col_b, label in (("om_ifs", "precip_sum_mm", "IFS"), ("om_gfs_hist", "precip_sum_mm", "GFS archived forecast"), ("om_era5_cells", "precip_sum_mm", "ERA5 grid cell")):
            try:
                ob = f.loc[other].loc[p][col_b]
            except KeyError:
                continue
            rows.append({"quantity": "daily precipitation, IST day (mm)", "location_id": p, "a": "ERA5 (Open-Meteo, points)", "b": label, **_stats(era["precip_sum_mm"], ob, wet=1.0)})
        if p in pw.index.get_level_values(0):
            mp = pw.loc[p]
            rows.append({"quantity": "daily precipitation (mm); MERRA-2 local solar day vs IST day", "location_id": p, "a": "ERA5 (Open-Meteo, points)", "b": "MERRA-2 PRECTOTCORR", **_stats(era["precip_sum_mm"], mp.get("PRECTOTCORR"), wet=1.0)})
            rows.append({"quantity": "daily mean air temperature (C)", "location_id": p, "a": "ERA5 (Open-Meteo, points)", "b": "MERRA-2 T2M", **_stats(era["t2m_mean_c"], mp.get("T2M"))})
            rows.append({"quantity": "daily minimum air temperature (C)", "location_id": p, "a": "ERA5 (Open-Meteo, points)", "b": "MERRA-2 T2M_MIN", **_stats(era["t2m_min_c"], mp.get("T2M_MIN"))})
        for other, label in (("om_ifs", "IFS"), ("om_gfs_hist", "GFS archived forecast"), ("om_era5_cells", "ERA5 grid cell (no height adjustment)")):
            try:
                ob = f.loc[other].loc[p]["t2m_mean_c"]
            except KeyError:
                continue
            rows.append({"quantity": "daily mean air temperature (C)", "location_id": p, "a": "ERA5 (Open-Meteo, points)", "b": label, **_stats(era["t2m_mean_c"], ob)})
        if p in im.index.get_level_values(0):
            rows.append({"quantity": "daily precipitation (mm), IMD date = IST date", "location_id": p, "a": "ERA5 (Open-Meteo, points)", "b": "IMD gridded rainfall", **_stats(era["precip_sum_mm"], im.loc[p], wet=1.0)})

    # IMD day convention: correlate IMD with ERA5 24-hour totals for windows ending 08:30 IST on the date (03:00 UTC) and on the next date
    align = {}
    h = hourly[(hourly["source"] == "om_era5_points") & (hourly["variable"] == "precipitation")]
    for p in [x["location_id"] for x in locs["weather_points"]]:
        s = h[h["location_id"] == p].set_index("time_utc")["value"].astype(float).sort_index()
        roll = s.rolling("24h", closed="right").sum().where(s.rolling("24h", closed="right").count() == 24)
        at03 = roll[roll.index.hour == 3]
        ending_on_date = pd.Series(at03.values, index=[t.date() for t in at03.index])
        ending_next = pd.Series(at03.values, index=[t.date() - timedelta(days=1) for t in at03.index])
        if p in im.index.get_level_values(0):
            obs = im.loc[p]
            rows.append({"quantity": "daily precipitation (mm), ERA5 24 h ending 08:30 IST on the IMD date", "location_id": p, "a": "ERA5 (Open-Meteo, points)", "b": "IMD gridded rainfall", **_stats(ending_on_date, obs, wet=1.0)})
            align[p] = {"window_ends_0830_ist_on_date": _stats(obs, ending_on_date).get("pearson_r"),
                        "window_ends_0830_ist_next_day": _stats(obs, ending_next).get("pearson_r"),
                        "ist_calendar_day": _stats(obs, era["precip_sum_mm"] if (era := f.loc["om_era5_points"].loc[p]) is not None else None).get("pearson_r")}

    # ERA5-Land against ERA5 at the weather point most of the cell's segments use (both raw grid cells, no height adjustment)
    if "om_era5_land" in f.index.get_level_values(0):
        from collections import Counter
        votes: dict[str, Counter] = {}
        for sg in locs["segments"]:
            votes.setdefault(sg["era5_land_cell"], Counter())[sg["weather_point"]] += 1
        for cell, c in sorted(votes.items()):
            wp = c.most_common(1)[0][0]
            el = f.loc["om_era5_land"].loc[cell]
            for other, label in (("om_era5_cells", "ERA5 grid cell (no height adjustment)"), ("om_era5_points", "ERA5 height-adjusted point")):
                try:
                    ob = f.loc[other].loc[wp]
                except KeyError:
                    continue
                rows.append({"quantity": "daily mean air temperature (C)", "location_id": f"{cell} vs {wp}", "a": "ERA5-Land cell (no height adjustment)", "b": label, **_stats(el["t2m_mean_c"], ob["t2m_mean_c"])})
                rows.append({"quantity": "daily minimum soil temperature 0-7 cm (C)", "location_id": f"{cell} vs {wp}", "a": "ERA5-Land cell (no height adjustment)", "b": label, **_stats(el["soil0_7_min_c"], ob.get("soil0_7_min_c"))}) if "soil0_7_min_c" in ob else None

    # Snow on ground: ERA5-Land vs MODIS (clear views only), per ERA5-Land cell's segments
    seg_cell = {s["segment_id"]: s["era5_land_cell"] for s in locs["segments"]}
    if not snow.empty and ("om_era5_land" in f.index.get_level_values(0)):
        land = f.loc["om_era5_land"]["snow_depth_max_m"]
        for platform in ("Terra", "Aqua"):
            sn = snow[snow["snow_observed"].notna() & (snow["platform"] == platform)].copy()
            sn["cell"] = sn["segment_id"].map(seg_cell)
            obs = sn.groupby(["cell", "date"])["snow_observed"].apply(lambda x: bool(x.astype(bool).any()))
            for cell in sorted(set(seg_cell.values())):
                if cell not in land.index.get_level_values(0) or cell not in obs.index.get_level_values(0):
                    continue
                depth = land.loc[cell]
                model = (depth > 0).where(depth.notna())
                j = pd.concat([model.rename("model"), obs.loc[cell].rename("modis")], axis=1).dropna()
                m, o = j["model"].astype(bool), j["modis"].astype(bool)
                rows.append({"quantity": f"snow on ground, days with a clear MODIS {platform} view", "location_id": cell, "a": "ERA5-Land snow_depth > 0", "b": f"MODIS {platform}: any snow pixel near the road",
                             "n": int(len(j)), "both_snow": int((m & o).sum()), "model_only": int((m & ~o).sum()),
                             "modis_only": int((~m & o).sum()), "both_none": int((~m & ~o).sum())})

    # Surface temperature: MODIS clear-sky LST vs ERA5 air and soil temperature at the nearest hour (envelope only, not a road value)
    envelope = {}
    if not lst.empty:
        seg_wp = {s["segment_id"]: s["weather_point"] for s in locs["segments"]}
        hp = hourly[(hourly["source"] == "om_era5_points") & hourly["variable"].isin(["temperature_2m", "soil_temperature_0_to_7cm"])]
        hp = hp.pivot_table(index=["location_id", "time_utc"], columns="variable", values="value", aggfunc="first").astype(float)
        v = lst[lst["lst_mean_c"].notna() & lst["view_time_local_solar_h"].notna()].copy()
        lon_by_seg = {s["segment_id"]: s["lon"] for s in locs["segments"]}
        diffs = {"DAY": {"air": [], "soil": []}, "NIGHT": {"air": [], "soil": []}}
        for r in v.itertuples():
            utc = datetime.combine(r.date, datetime.min.time(), UTC) + timedelta(hours=r.view_time_local_solar_h - lon_by_seg[r.segment_id] / 15)
            hour = pd.Timestamp(utc).round("h")
            key = (seg_wp[r.segment_id], hour)
            if key in hp.index:
                air, soil = hp.loc[key].get("temperature_2m"), hp.loc[key].get("soil_temperature_0_to_7cm")
                if pd.notna(air):
                    diffs[r.overpass]["air"].append(r.lst_mean_c - air)
                if pd.notna(soil):
                    diffs[r.overpass]["soil"].append(r.lst_mean_c - soil)
        for part, d in diffs.items():
            for k, vals in d.items():
                if vals:
                    a = np.array(vals)
                    envelope[f"MODIS_LST_{part}_minus_ERA5_{k}"] = {"n": int(a.size), "median": round(float(np.median(a)), 2),
                                                                     "p05": round(float(np.percentile(a, 5)), 2), "p95": round(float(np.percentile(a, 95)), 2)}
    rows = [r for r in rows if r.get("n", 0) > 0]  # a pair with no common day says nothing
    return rows, {"imd_day_alignment_pearson_r": align, "surface_minus_air_envelope": envelope}


def segment_elevations(hourly: pd.DataFrame, power: pd.DataFrame, locs: dict) -> pd.DataFrame:
    """Road height of each segment beside the heights each gridded source represents."""
    def heights(source):
        g = hourly[hourly["source"] == source].drop_duplicates("location_id")
        return dict(zip(g["location_id"], g["grid_elevation_m"]))
    pts, cells, land, ifs = heights("om_era5_points"), heights("om_era5_cells"), heights("om_era5_land"), heights("om_ifs")
    merra = dict(zip(power.drop_duplicates("location_id")["location_id"], power.drop_duplicates("location_id")["grid_elevation_m"])) if not power.empty else {}
    rows = []
    for s in locs["segments"]:
        wp, el = s["weather_point"], s["era5_land_cell"]
        row = {"segment_id": s["segment_id"], "road_height_m": s["road_height_m"], "weather_point": wp, "era5_land_cell": el,
               "openmeteo_point_height_m": pts.get(wp), "era5_cell_height_m": cells.get(wp), "era5_land_cell_height_m": land.get(el),
               "ifs_point_height_m": ifs.get(wp), "merra2_cell_height_m": merra.get(wp)}
        for k in ("openmeteo_point_height_m", "era5_cell_height_m", "era5_land_cell_height_m", "merra2_cell_height_m"):
            row[f"road_minus_{k.replace('_height_m', '')}_m"] = None if row[k] is None else round(row["road_height_m"] - row[k], 1)
        rows.append(row)
    return pd.DataFrame(rows)


def coverage(hourly: pd.DataFrame, power: pd.DataFrame, imd: pd.DataFrame, snow: pd.DataFrame, lst: pd.DataFrame) -> list:
    rows = []
    for (src, season, var), g in hourly.groupby(["source", "season", "variable"]):
        rows.append({"source": src, "season": season, "variable": var, "records": int(len(g)), "present": int(g["value"].notna().sum())})
    for name, df, var in (("nasa_power", power, "variable"), ("imd_rf025", imd, "variable")):
        for (season, v), g in df.groupby(["season", var]):
            rows.append({"source": name, "season": season, "variable": v, "records": int(len(g)), "present": int(g["value"].notna().sum())})
    for (season, plat), g in snow.groupby(["season", "platform"]) if not snow.empty else []:
        rows.append({"source": "modis_snow", "season": season, "variable": f"{plat} segment-days", "records": int(len(g)), "present": int(g["snow_observed"].notna().sum())})
    for (season, part), g in lst.groupby(["season", "overpass"]) if not lst.empty else []:
        rows.append({"source": "modis_lst", "season": season, "variable": f"LST {part} segment-days", "records": int(len(g)), "present": int(g["lst_mean_c"].notna().sum())})
    return rows


def _write_csv(df: pd.DataFrame, name: str, outputs: dict) -> None:
    PROCESSED.mkdir(parents=True, exist_ok=True)
    path = PROCESSED / name
    text = df.to_csv(index=False, lineterminator="\n", date_format="%Y-%m-%dT%H:%M:%SZ")
    data = gzip.compress(text.encode("utf-8"), mtime=0) if name.endswith(".gz") else text.encode("utf-8")
    path.write_bytes(data)
    outputs[name] = {"rows": int(len(df)), "sha256": sha256(data), "bytes": len(data), "columns": list(df.columns)}
    print(f"wrote data/research/processed/{name} ({len(df):,} rows)")


def main() -> None:
    locs = json.loads((OUT / "locations.json").read_text(encoding="utf-8"))
    files = _verified_files()
    hourly = open_meteo_rows(files, locs)
    power = power_rows(files)
    days = {d for d in hourly["date_ist"].unique()}
    imd = imd_rows(files, locs, days)
    snow = modis_snow_rows(files, locs)
    lst = modis_lst_rows(files, locs)
    ratio = snow_ratio_check(hourly)
    era_ratio = ratio.get("om_era5_points", {}).get("median_cm_per_mm")
    feats = daily_features(hourly, era_ratio)
    comp, extra = comparisons(feats, power, imd, hourly, snow, lst, locs)
    outputs: dict = {}
    _write_csv(hourly, "hourly_modelled.csv.gz", outputs)
    _write_csv(power, "daily_merra2_power.csv.gz", outputs)
    _write_csv(imd, "daily_imd_rainfall.csv.gz", outputs)
    _write_csv(snow, "daily_modis_snow_by_segment.csv.gz", outputs)
    _write_csv(lst, "daily_modis_lst_by_segment.csv.gz", outputs)
    _write_csv(feats, "daily_features_modelled.csv.gz", outputs)
    _write_csv(pd.DataFrame(comp), "source_comparisons.csv", outputs)
    _write_csv(pd.DataFrame(coverage(hourly, power, imd, snow, lst)), "coverage.csv", outputs)
    _write_csv(segment_elevations(hourly, power, locs), "segment_heights.csv", outputs)
    quality = {
        "snowfall_cm_per_precip_mm_in_hours_at_or_below_minus5c": ratio,
        **extra,
        "height_adjustment": "see source_comparisons.csv rows 'ERA5 grid cell (no height adjustment)'",
        "holdout_dropped": ["IMD 2025-12-31 (24-hour window may include 1 January 2026 IST)", "NASA POWER 2025-12-31 (local solar day ends 00:21 IST on 1 January)", "Open-Meteo hours 2025-12-31T18:30Z to 2026-01-31T18:30Z (never requested)", "MODIS dates in January 2026 (never requested)"],
    }
    (OUT / "quality.json").write_text(json.dumps(quality, indent=1, ensure_ascii=False, default=str) + "\n", encoding="utf-8", newline="\n")
    try:
        commit = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, cwd=OUT.parents[1]).stdout.strip()
    except OSError:
        commit = None
    (OUT / "processed-manifest.json").write_text(json.dumps({
        "format": "ww.research-processed-manifest.v1", "built_utc": now_utc(), "code_commit": commit,
        "note": "Built by scripts/research/build.py from data/research/raw-manifest.json. Uncommitted script changes are not reflected in code_commit.",
        "inputs": {rel: e["sha256"] for rel, (e, _) in sorted(files.items())}, "outputs": outputs,
    }, indent=1) + "\n", encoding="utf-8", newline="\n")
    print("wrote data/research/quality.json and processed-manifest.json")


if __name__ == "__main__":
    main()
