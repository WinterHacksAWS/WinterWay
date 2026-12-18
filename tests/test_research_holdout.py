"""The historical research dataset: January 2026 isolation and provenance classes.

All data here is SYNTHETIC and exists only to test the code. It is never written
to data/research/.
"""

import json
from datetime import UTC, date, datetime, timedelta

import pytest

from scripts.research import common
from scripts.research.common import HoldoutError


def test_seasons_never_touch_january_2026():
    for season in common.seasons():
        for first, last in season["ranges"]:
            assert not common.overlaps_holdout(first, last)


def test_the_2025_26_winter_is_split_at_the_ist_month_boundary():
    season = common.seasons()[-1]
    assert season["season"] == "2025-26"
    (a, b), (c, d) = season["ranges"]
    assert b == datetime(2025, 12, 31, 18, tzinfo=UTC)   # 23:30 IST, 31 December
    assert c == datetime(2026, 1, 31, 19, tzinfo=UTC)    # 00:30 IST, 1 February
    assert d == datetime(2026, 2, 28, 23, tzinfo=UTC)


@pytest.mark.parametrize("start,end", [
    (datetime(2025, 12, 31, 18, 30, tzinfo=UTC), datetime(2025, 12, 31, 18, 30, tzinfo=UTC)),
    (datetime(2026, 1, 15, tzinfo=UTC), datetime(2026, 1, 16, tzinfo=UTC)),
    (datetime(2025, 12, 1, tzinfo=UTC), datetime(2026, 2, 28, tzinfo=UTC)),
    (datetime(2026, 1, 31, 18, tzinfo=UTC), datetime(2026, 2, 2, tzinfo=UTC)),
])
def test_requests_touching_january_2026_are_refused(start, end):
    with pytest.raises(HoldoutError):
        common.check_hours(start, end)


def test_hours_just_outside_january_2026_are_allowed():
    common.check_hours(datetime(2025, 12, 31, 18, 0, tzinfo=UTC), datetime(2025, 12, 31, 18, 29, tzinfo=UTC))
    common.check_hours(datetime(2026, 1, 31, 18, 30, tzinfo=UTC), datetime(2026, 2, 1, tzinfo=UTC))


def test_daily_products_dated_january_2026_are_refused():
    with pytest.raises(HoldoutError):
        common.check_day(date(2026, 1, 1))
    common.check_day(date(2025, 12, 31))
    common.check_day(date(2026, 2, 1))


def test_local_solar_day_of_31_december_2025_touches_the_holdout():
    lst = timedelta(hours=-77.2 / 15)  # local solar midnight near Shimla, in UTC terms
    assert common.daily_window_touches_holdout(date(2025, 12, 31), lst)
    assert not common.daily_window_touches_holdout(date(2025, 12, 30), lst)


def test_season_days_exclude_january_2026():
    days = common.season_days(common.seasons()[-1])
    assert not [d for d in days if (d.year, d.month) == (2026, 1)]
    assert date(2025, 12, 31) in days and date(2026, 2, 1) in days


def test_sources_are_observed_or_modelled_never_synthetic():
    for name, source in common.SOURCES["sources"].items():
        assert source["class"] in ("OBSERVED", "MODELLED"), name


def _captured_requests(monkeypatch, run):
    """Run a fetch step with the network replaced; return every URL it would have requested."""
    from scripts.research import fetch as F

    urls = []
    monkeypatch.setattr(F, "fetch", lambda url, form=None: urls.append(url) or b"{}")
    monkeypatch.setattr(F, "_record", lambda *a, **k: None)
    monkeypatch.setattr(F, "_have", lambda *a, **k: False)
    monkeypatch.setattr(F.time, "sleep", lambda s: None)
    run(F)
    return urls


def test_open_meteo_requests_never_reach_january_2026(monkeypatch):
    from urllib.parse import parse_qs, urlparse

    locs = {"weather_points": [{"location_id": "WP.X", "lat": 31.1, "lon": 77.2}], "era5_land_cells": []}
    urls = _captured_requests(monkeypatch, lambda F: F.open_meteo("om_era5_points", locs, {"files": {}}))
    assert len(urls) == 11
    for url in urls:
        q = parse_qs(urlparse(url).query)
        start = datetime.fromisoformat(q["start_hour"][0]).replace(tzinfo=UTC)
        end = datetime.fromisoformat(q["end_hour"][0]).replace(tzinfo=UTC)
        assert not common.overlaps_holdout(start, end), url


def test_power_requests_never_reach_january_2026(monkeypatch):
    from urllib.parse import parse_qs, urlparse

    locs = {"weather_points": [{"location_id": "WP.X", "lat": 31.1, "lon": 77.2}]}
    urls = _captured_requests(monkeypatch, lambda F: F.nasa_power(locs, {"files": {}}))
    for url in urls:
        q = parse_qs(urlparse(url).query)
        first = datetime.strptime(q["start"][0], "%Y%m%d").date()
        last = datetime.strptime(q["end"][0], "%Y%m%d").date()
        assert not (first <= date(2026, 1, 31) and last >= date(2025, 12, 31)), url


def test_manifest_grids_are_stored_once_and_restored_exactly():
    import copy

    grid = {"crs_wkt": "PROJCS[...]", "transform": [463.3, 0.0, 1.0, 0.0, -463.3, 2.0], "sample_pixels": [[0, 1], [2, 3]]}
    arrays = [{"key": f"k{i}", "item_id": f"MOD.{i}", "asset": "a", **copy.deepcopy(grid)} for i in range(3)]
    manifest = {"files": {"x.npz": {"array_index": copy.deepcopy(arrays)}}}
    common.compact_manifest(manifest)
    entry = manifest["files"]["x.npz"]
    assert len(entry["grids"]) == 1
    assert all("sample_pixels" not in m for m in entry["array_index"])
    restored = [{k: v for k, v in common.array_meta(entry, m).items() if k != "grid"} for m in entry["array_index"]]
    assert restored == arrays
    again = copy.deepcopy(manifest)
    assert common.compact_manifest(again) == manifest  # idempotent
