"""The historical research dataset build: derivations, missing values and refusals.

All data here is SYNTHETIC and exists only to test the code. It is never written
to data/research/.
"""

import pytest

from scripts.research import common


np = pytest.importorskip("numpy")
pd = pytest.importorskip("pandas")
from scripts.research import build  # noqa: E402


def test_wet_bulb_matches_stull_2011_example():
    # Stull (2011): T = 20 C, RH = 50% gives Tw = 13.7 C.
    assert build.wet_bulb_stull(np.array([20.0]), np.array([50.0]))[0] == pytest.approx(13.7, abs=0.05)


def test_wet_bulb_outside_its_valid_range_is_missing():
    assert np.isnan(build.wet_bulb_stull(np.array([-25.0]), np.array([80.0]))[0])
    assert np.isnan(build.wet_bulb_stull(np.array([0.0]), np.array([100.0]))[0])


def test_saturated_air_has_full_relative_humidity():
    assert build.relative_humidity(np.array([3.0]), np.array([3.0]))[0] == pytest.approx(100.0)


def test_imd_grid_point_for_shimla():
    j, i, lat, lon = build.imd_cell(31.1037, 77.1702)
    assert (lat, lon) == (31.0, 77.25) and (j, i) == (98, 43)


def test_holdout_records_stop_the_build():
    with pytest.raises(build.BuildError):
        build._guard(pd.Series([pd.Timestamp("2026-01-10T00:00Z")]), "test")
    build._guard(pd.Series([pd.Timestamp("2026-01-31T18:30Z")]), "test")


def test_synthetic_raw_files_are_refused(tmp_path, monkeypatch):
    raw = tmp_path / "raw"
    (raw / "x").mkdir(parents=True)
    (raw / "x" / "f.json").write_bytes(b"{}")
    manifest = {"files": {"x/f.json": {"source": "om_era5_points", "class": "SYNTHETIC", "sha256": build.sha256(b"{}")}}}
    monkeypatch.setattr(build, "RAW", raw)
    monkeypatch.setattr(build, "load_manifest", lambda: manifest)
    with pytest.raises(build.BuildError, match="SYNTHETIC"):
        build._verified_files()


def _synthetic_hours(temps, precip, day="2024-12-10"):
    start = pd.Timestamp(f"{day}T00:00Z") - pd.Timedelta(hours=5)  # 19:00 UTC the day before = 00:30 IST
    rows = []
    for n, (t, p) in enumerate(zip(temps, precip)):
        time = start + pd.Timedelta(hours=n)
        for var, val in (("temperature_2m", t), ("dew_point_2m", None if t is None else t - 2), ("precipitation", p), ("snowfall", 0.0 if p else 0.0)):
            rows.append({"time_utc": time, "location_id": "SYN", "source": "SYNTHETIC_TEST", "variable": var, "value": val,
                         "date_ist": (time - pd.Timedelta(minutes=30) + common.IST).date()})
    df = pd.DataFrame(rows)
    df["value"] = df["value"].astype("Float64")
    return df


def test_a_day_with_a_missing_hour_has_no_daily_statistics():
    temps = [1.0] * 12 + [-1.0] * 12
    temps[5] = None
    feats = build.daily_features(_synthetic_hours(temps, [0.0] * 24), 0.7)
    row = feats.iloc[0]
    assert row["hours_present"] == 24
    assert pd.isna(row["t2m_min_c"]) and pd.isna(row["air_crossed_0c"])


def test_freeze_thaw_and_cold_precipitation_hours_are_counted():
    temps = [2.0] * 12 + [-1.0] * 12
    precip = [0.0] * 20 + [0.5] * 4
    feats = build.daily_features(_synthetic_hours(temps, precip), 0.7)
    row = feats.iloc[0]
    assert bool(row["air_crossed_0c"]) is True
    assert row["hours_t2m_at_or_below_0c"] == 12
    assert row["hours_precip_with_t2m_at_or_below_0c"] == 4
    assert row["precip_sum_mm"] == pytest.approx(2.0)
