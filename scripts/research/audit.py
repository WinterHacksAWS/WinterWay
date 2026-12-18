"""Audit the research dataset: python -m scripts.research.audit

Read-only checks of the raw files and the processed tables. Writes
data/research/audit.json and prints a summary. Fails (exit 1) if a hard check
fails: a checksum, an unreadable file, a duplicate record, a January 2026
record, or a segment missing from a satellite table.
"""

import io
import json
import sys
from datetime import date, timedelta

import numpy as np
import pandas as pd

from scripts.common import sha256
from scripts.research.common import array_meta, HOLDOUT_END, HOLDOUT_START, OUT, RAW, SOURCES, load_manifest, season_days, seasons

P = OUT / "processed"
HARD: list[str] = []


def hard(ok: bool, message: str) -> None:
    if not ok:
        HARD.append(message)


def raw_files() -> dict:
    manifest = load_manifest()
    out = {"files": 0, "bytes": 0, "by_source": {}, "problems": []}
    for rel, e in sorted(manifest["files"].items()):
        path = RAW / rel
        if not path.exists():
            out["problems"].append(f"{rel}: missing on disk")
            continue
        body = path.read_bytes()
        if sha256(body) != e["sha256"]:
            out["problems"].append(f"{rel}: checksum differs")
            continue
        try:
            if rel.endswith(".json"):
                payload = json.loads(body)
                if e["source"].startswith("om_"):
                    payload = payload if isinstance(payload, list) else [payload]
                    if len(payload) != len(e["locations"]):
                        out["problems"].append(f"{rel}: {len(payload)} answers for {len(e['locations'])} locations")
            elif rel.endswith(".npz"):
                npz = np.load(io.BytesIO(body))
                if len(npz.files) != len(e["array_index"]) or not npz.files:
                    out["problems"].append(f"{rel}: {len(npz.files)} arrays for {len(e['array_index'])} index entries")
                for i, m in enumerate(e["array_index"]):
                    m = array_meta(e, m)
                    a = npz[f"a{i}"]
                    if a.size == 0 or max(max(r, c) for r, c in m["sample_pixels"]) >= max(a.shape):
                        out["problems"].append(f"{rel}: array {i} too small for its sample pixels")
                        break
            elif rel.endswith(".grd"):
                year = e["year"]
                days = 366 if year % 4 == 0 else 365
                if len(body) != days * 135 * 129 * 4:
                    out["problems"].append(f"{rel}: size {len(body)}")
        except Exception as error:  # noqa: BLE001 - every failure is reported
            out["problems"].append(f"{rel}: unreadable ({error})")
        out["files"] += 1
        out["bytes"] += len(body)
        s = out["by_source"].setdefault(e["source"], {"files": 0, "bytes": 0, "class": e["class"]})
        s["files"] += 1
        s["bytes"] += len(body)
    out["unavailable_requests"] = manifest.get("unavailable", {})
    out["replaced"] = manifest.get("replaced", {})
    hard(not out["problems"], f"raw files: {out['problems']}")
    return out


def expected_hours() -> dict[str, set]:
    out = {}
    for s in seasons():
        hours = set()
        for a, b in s["ranges"]:
            t = a
            while t <= b:
                hours.add(pd.Timestamp(t))
                t += timedelta(hours=1)
        out[s["season"]] = hours
    return out


def hourly_checks(h: pd.DataFrame) -> dict:
    out = {}
    dup = h.duplicated(["source", "location_id", "variable", "time_utc"]).sum()
    hard(dup == 0, f"hourly duplicates: {dup}")
    out["duplicate_rows"] = int(dup)
    exp = expected_hours()
    t = pd.to_datetime(h["time_utc"], utc=True)
    hard(not ((t >= HOLDOUT_START) & (t < HOLDOUT_END)).any(), "hourly: January 2026 present")
    gaps = []
    for (src, loc, season), g in h.assign(t=t).groupby(["source", "location_id", "season"]):
        have = set(g["t"])
        missing_ts = len(exp[season] - have)
        extra = len(have - exp[season])
        if missing_ts or extra:
            gaps.append({"source": src, "location_id": loc, "season": season, "missing_timestamps": missing_ts, "unexpected_timestamps": extra})
    out["timestamp_gaps"] = gaps
    hard(not [g for g in gaps if g["unexpected_timestamps"]], "hourly: timestamps outside the requested ranges")
    units = h.groupby("variable")["unit"].unique().apply(list).to_dict()
    out["units"] = units
    hard(all(len(v) == 1 for v in units.values()), f"hourly: mixed units {units}")
    v = h.groupby(["source", "variable"])["value"].agg(min="min", max="max", present="count", records="size")
    v["missing_pct"] = (100 * (1 - v["present"] / v["records"])).round(1)
    out["value_ranges"] = {f"{a}|{b}": {k: (None if pd.isna(x) else round(float(x), 3)) for k, x in r.items()} for (a, b), r in v.iterrows()}
    neg = h[(h["variable"].isin(["precipitation", "rain", "snowfall", "snow_depth", "shortwave_radiation"])) & (h["value"] < 0)]
    hard(neg.empty, f"hourly: {len(neg)} negative amounts")
    flag_ok = ((h["value"].isna()) == (h["quality_flag"] == "MISSING_IN_SOURCE")).all()
    hard(bool(flag_ok), "hourly: quality flag disagrees with missing values")
    out["missing_flag_consistent"] = bool(flag_ok)
    return out


def daily_checks(power: pd.DataFrame, imd: pd.DataFrame, snow: pd.DataFrame, lst: pd.DataFrame, locs: dict) -> dict:
    out = {}
    all_days = sorted({d for s in seasons() for d in season_days(s)})
    for name, df, keys, datecol in (("nasa_power", power, ["location_id", "variable", "date_local_solar"], "date_local_solar"),
                                    ("imd_rf025", imd, ["location_id", "date_ist"], "date_ist"),
                                    ("modis_snow", snow, ["segment_id", "platform", "date"], "date"),
                                    ("modis_lst", lst, ["segment_id", "overpass", "date"], "date")):
        dup = int(df.duplicated(keys).sum())
        hard(dup == 0, f"{name}: {dup} duplicate records")
        d = pd.to_datetime(df[datecol]).dt.date
        jan = int(((d >= date(2026, 1, 1)) & (d <= date(2026, 1, 31))).sum())
        hard(jan == 0, f"{name}: January 2026 present")
        present = set(d)
        out[name] = {"duplicates": dup, "january_2026_records": jan, "days_present": len(present),
                     "days_in_seasons": len(all_days), "missing_days": [x.isoformat() for x in all_days if x not in present]}
    segs = {s["segment_id"] for s in locs["segments"]}
    for name, df in (("modis_snow", snow), ("modis_lst", lst)):
        have = set(df["segment_id"])
        hard(have == segs, f"{name}: segments missing {sorted(segs - have)}")
        out[name]["segments_covered"] = len(have)
    # per-product missing days for MODIS
    for name, df, col in (("modis_snow", snow, "platform"), ("modis_lst", lst, "overpass")):
        per = {}
        for k, g in df.groupby(col):
            present = set(pd.to_datetime(g["date"]).dt.date)
            per[k] = [x.isoformat() for x in all_days if x not in present]
        out[name]["missing_days_by_" + col] = per
    return out


def cloud_checks(snow: pd.DataFrame, lst: pd.DataFrame) -> dict:
    out = {"snow": {}, "lst": {}}
    for (season, plat), g in snow.groupby(["season", "platform"]):
        n = len(g)
        out["snow"].setdefault(season, {})[plat] = {
            "segment_days": n,
            "with_clear_view_pct": round(100 * g["snow_observed"].notna().mean(), 1),
            "pixels_cloud_pct": round(100 * g["cloud_pixels"].sum() / g["pixels"].sum(), 1),
            "pixels_night_or_other_pct": round(100 * (g["night_pixels"].sum() + g["other_unusable_pixels"].sum()) / g["pixels"].sum(), 1),
        }
    for (season, part), g in lst.groupby(["season", "overpass"]):
        out["lst"].setdefault(season, {})[part] = {"segment_days": len(g), "with_valid_pixel_pct": round(100 * g["lst_mean_c"].notna().mean(), 1)}
    return out


def spatial(locs: dict) -> dict:
    from scripts.research.build import imd_cell
    imd_cells = {tuple(imd_cell(p["lat"], p["lon"])[2:]) for p in locs["weather_points"]}
    snow = pd.read_csv(P / "daily_modis_snow_by_segment.csv.gz", usecols=["segment_id", "pixels"]).groupby("segment_id")["pixels"].max()
    lst = pd.read_csv(P / "daily_modis_lst_by_segment.csv.gz", usecols=["segment_id", "pixels"]).groupby("segment_id")["pixels"].max()
    seg_len = {}
    for s in locs["samples"]:
        seg_len[s["segment_id"]] = seg_len.get(s["segment_id"], 0) + s["weight_mm"] / 1000
    h = pd.read_csv(P / "segment_heights.csv")
    return {
        "segments": len(locs["segments"]),
        "route_length_km": round(sum(seg_len.values()) / 1000, 2),
        "segment_length_m": {"min": round(min(seg_len.values())), "median": round(float(np.median(list(seg_len.values())))), "max": round(max(seg_len.values()))},
        "distinct_cells_along_route": {
            "ERA5 0.25 deg (Open-Meteo answers)": int(pd.read_csv(P / "hourly_modelled.csv.gz", usecols=["source", "grid_lat", "grid_lon"]).query("source == 'om_era5_cells'")[["grid_lat", "grid_lon"]].drop_duplicates().shape[0]),
            "ERA5-Land 0.1 deg": len(locs["era5_land_cells"]),
            "IMD rainfall 0.25 deg": len(imd_cells),
            # POWER echoes the requested coordinates; the cell height it reports tells its cells apart
            "MERRA-2 (POWER) 0.5 x 0.625 deg, by reported cell height": int(pd.read_csv(P / "daily_merra2_power.csv.gz", usecols=["grid_elevation_m"]).drop_duplicates().shape[0]),
        },
        "modis_snow_500m_pixels_per_segment": {"min": int(snow.min()), "max": int(snow.max())},
        "modis_lst_1km_pixels_per_segment": {"min": int(lst.min()), "max": int(lst.max())},
        "road_minus_grid_height_m": {c: {"min": float(h[c].min()), "max": float(h[c].max())} for c in h.columns if c.startswith("road_minus")},
    }


def provenance(h, power, imd, snow, lst, feats) -> dict:
    manifest = load_manifest()["files"]
    out = {}
    for name, df in (("hourly", h), ("power", power), ("imd", imd), ("modis_snow", snow), ("modis_lst", lst)):
        refs = set(df["raw_file"])
        unknown = sorted(refs - set(manifest))
        hard(not unknown, f"{name}: rows cite raw files not in the manifest: {unknown}")
        cols = [c for c in ("source", "class", "raw_file", "retrieved_utc", "transformation", "original_variable", "spatial_resolution", "quality_flag") if c in df]
        nulls = {c: int(df[c].isna().sum()) for c in cols}
        hard(not any(nulls.values()), f"{name}: provenance columns empty {nulls}")
        out[name] = {"raw_files_cited": len(refs), "provenance_columns": cols, "empty_provenance_cells": nulls}
    out["features"] = {"sources": sorted(feats["source"].unique()), "class": sorted(feats["class"].unique()),
                       "derivation_note_present": bool(feats["derivation"].notna().all()),
                       "note": "Derived rows carry source, location and IST date; their inputs are the hourly rows with the same keys."}
    return out


def main() -> None:
    locs = json.loads((OUT / "locations.json").read_text(encoding="utf-8"))
    h = pd.read_csv(P / "hourly_modelled.csv.gz")
    power = pd.read_csv(P / "daily_merra2_power.csv.gz")
    imd = pd.read_csv(P / "daily_imd_rainfall.csv.gz")
    snow = pd.read_csv(P / "daily_modis_snow_by_segment.csv.gz")
    lst = pd.read_csv(P / "daily_modis_lst_by_segment.csv.gz")
    feats = pd.read_csv(P / "daily_features_modelled.csv.gz")
    hard(feats.duplicated(["source", "location_id", "date_ist"]).sum() == 0, "features: duplicates")
    audit = {
        "raw": raw_files(),
        "hourly": hourly_checks(h),
        "daily": daily_checks(power, imd, snow, lst, locs),
        "cloud_and_night": cloud_checks(snow, lst),
        "spatial": spatial(locs),
        "provenance": provenance(h, power, imd, snow, lst, feats),
        "licences": {k: v["licence"] for k, v in SOURCES["sources"].items()},
        "hard_failures": HARD,
    }
    (OUT / "audit.json").write_text(json.dumps(audit, indent=1, ensure_ascii=False, default=str) + "\n", encoding="utf-8", newline="\n")
    print("wrote data/research/audit.json")
    print("hard failures:", HARD or "none")
    sys.exit(1 if HARD else 0)


if __name__ == "__main__":
    main()
