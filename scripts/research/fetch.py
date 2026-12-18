"""Download raw research data: python -m scripts.research.fetch <source> [...]

Sources: locations, om_era5_points, om_era5_cells, om_era5_land, om_ifs,
om_gfs_hist, nasa_power, imd_rf025, modis_snow, modis_lst, or all.

Every file is stored as the provider sent it (MODIS: the exact pixel window,
unchanged) under data/raw/research/, with an entry in
data/research/raw-manifest.json. Nothing inside January 2026 IST is requested.
Re-running skips files already recorded with a matching checksum.
"""

import io
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime, timedelta
from urllib.parse import urlencode

from scripts.common import fetch, now_utc, sha256
from scripts.research.common import (
    OUT, RAW, SOURCES, check_day, check_hours, daily_window_touches_holdout,
    iso, load_manifest, save_manifest, season_days, seasons,
)
from scripts.research import locations

BBOX = (77.12, 31.06, 77.50, 31.30)  # lon/lat box around the whole route, with a margin


def _record(manifest: dict, rel: str, body: bytes, source: str, **meta) -> None:
    path = RAW / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(body)
    manifest["files"][rel] = {
        "source": source,
        "class": SOURCES["sources"][source]["class"],
        "retrieved_utc": now_utc(),
        "sha256": sha256(body),
        "bytes": len(body),
        **meta,
    }
    save_manifest(manifest)
    print(f"stored {rel} ({len(body):,} bytes)")


def _have(manifest: dict, rel: str) -> bool:
    entry = manifest["files"].get(rel)
    path = RAW / rel
    return bool(entry) and path.exists() and sha256(path.read_bytes()) == entry["sha256"]


def write_locations() -> dict:
    locs = locations.build()
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "locations.json").write_text(json.dumps(locs, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print("wrote data/research/locations.json")
    return locs


def open_meteo(source: str, locs: dict, manifest: dict) -> None:
    cfg = SOURCES["sources"][source]
    places = locs["era5_land_cells"] if source == "om_era5_land" else locs["weather_points"]
    for season in seasons():
        for n, (first, last) in enumerate(season["ranges"]):
            check_hours(first, last)
            rel = f"{source}/{season['season']}_{n}.json"
            if _have(manifest, rel):
                continue
            query = {
                "latitude": ",".join(f"{p['lat']:.6f}" for p in places),
                "longitude": ",".join(f"{p['lon']:.6f}" for p in places),
                "models": cfg["model"],
                "hourly": ",".join(cfg["hourly"]),
                "start_hour": first.strftime("%Y-%m-%dT%H:%M"),
                "end_hour": last.strftime("%Y-%m-%dT%H:%M"),
                "timezone": "GMT",
                "timeformat": "iso8601",
                "temperature_unit": "celsius",
                "precipitation_unit": "mm",
                "wind_speed_unit": "kmh",
            }
            if cfg["elevation"] == "nan":
                query["elevation"] = ",".join("nan" for _ in places)
            url = f"{cfg['endpoint']}?{urlencode(query, safe=',:')}"
            try:
                body = fetch(url)
            except Exception as error:  # a season the model does not cover is recorded, not invented
                print(f"{rel}: not available ({error})")
                manifest.setdefault("unavailable", {})[rel] = {"source": source, "request": url, "error": str(error)[:300], "checked_utc": now_utc()}
                save_manifest(manifest)
                continue
            _record(manifest, rel, body, source, request=url, period_utc=[iso(first), iso(last)],
                    locations=[p["location_id"] for p in places])
            time.sleep(3)


def nasa_power(locs: dict, manifest: dict) -> None:
    cfg = SOURCES["sources"]["nasa_power"]
    for p in locs["weather_points"]:
        lst = timedelta(hours=-p["lon"] / 15)  # local solar midnight in UTC terms
        for season in seasons():
            days = [d for d in season_days(season) if not daily_window_touches_holdout(d, lst)]
            for n, block in enumerate(_runs(days)):
                rel = f"nasa_power/{p['location_id']}_{season['season']}_{n}.json"
                if _have(manifest, rel):
                    continue
                for d in block:
                    check_day(d)
                query = {
                    "parameters": ",".join(cfg["parameters"]),
                    "community": "AG",
                    "longitude": f"{p['lon']:.5f}",
                    "latitude": f"{p['lat']:.5f}",
                    "start": block[0].strftime("%Y%m%d"),
                    "end": block[-1].strftime("%Y%m%d"),
                    "format": "JSON",
                    "time-standard": "LST",
                }
                url = f"{cfg['endpoint']}?{urlencode(query, safe=',')}"
                body = fetch(url)
                _record(manifest, rel, body, "nasa_power", request=url, period_local_solar=[block[0].isoformat(), block[-1].isoformat()],
                        locations=[p["location_id"]])
                time.sleep(2)


def _runs(days: list[date]) -> list[list[date]]:
    runs: list[list[date]] = []
    for d in days:
        if runs and (d - runs[-1][-1]).days == 1:
            runs[-1].append(d)
        else:
            runs.append([d])
    return runs


def imd(manifest: dict) -> None:
    cfg = SOURCES["sources"]["imd_rf025"]
    first = SOURCES["seasons"]["first_winter_ending"] - 1
    for year in range(first, 2026):  # 2025 is the latest year IMD publishes; it holds no January 2026
        rel = f"imd_rf025/ind{year}_rfp25.grd"
        if _have(manifest, rel):
            continue
        body = fetch(cfg["endpoint"], form={"rain": str(year)})
        days = 366 if (year % 4 == 0 and (year % 100 != 0 or year % 400 == 0)) else 365
        if len(body) != days * 135 * 129 * 4:
            raise SystemExit(f"IMD {year}: unexpected size {len(body)}")
        _record(manifest, rel, body, "imd_rf025", request=f"POST {cfg['endpoint']} rain={year}", year=year,
                layout="float32 little-endian, [day][lat 129 from 6.5N][lon 135 from 66.5E], step 0.25, missing -999")


# --- MODIS through Microsoft Planetary Computer ------------------------------------------

_STAC = "https://planetarycomputer.microsoft.com/api/stac/v1/search"
_TOKENS: dict[str, tuple[str, float]] = {}


def _token(href: str) -> str:
    """Read-only SAS token for the blob container holding `href` (anonymous Planetary Computer endpoint)."""
    account = href.split("//", 1)[1].split(".", 1)[0]
    container = href.split(".net/", 1)[1].split("/", 1)[0]
    key = f"{account}/{container}"
    tok, expires = _TOKENS.get(key, ("", 0.0))
    if time.time() > expires:
        body = json.loads(fetch(f"https://planetarycomputer.microsoft.com/api/sas/v1/token/{key}"))
        tok = body["token"]
        expiry = datetime.fromisoformat(body["msft:expiry"].replace("Z", "+00:00")).timestamp()
        _TOKENS[key] = (tok, min(expiry - 300, time.time() + 1800))
    return tok


def _search(collection: str, first: date, last: date) -> list[dict]:
    items, url = [], None
    body = {"collections": [collection], "bbox": list(BBOX), "datetime": f"{first.isoformat()}T00:00:00Z/{last.isoformat()}T23:59:59Z", "limit": 200}
    while True:
        request = url or _STAC
        data = json.loads(_post_json(request, body))
        items.extend(data["features"])
        nxt = [link for link in data.get("links", []) if link.get("rel") == "next"]
        if not nxt:
            return items
        url, body = nxt[0]["href"], nxt[0].get("body", body)


def _post_json(url: str, body: dict) -> bytes:
    import urllib.request
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={"Content-Type": "application/json", "User-Agent": "winterway-data-prep/0.1"})
    for attempt in range(5):
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                return r.read()
        except Exception:
            if attempt == 4:
                raise
            time.sleep(10 * (attempt + 1))
    raise AssertionError


def _window(href: str, collection: str, samples: list[dict]):
    """Read the smallest window holding every sample; returns (array, transform, crs, pixel indices)."""
    import rasterio
    from pyproj import Transformer
    from rasterio.windows import Window

    signed = f"{href}?{_token(href)}"
    with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", CPL_VSIL_CURL_ALLOWED_EXTENSIONS=".tif", GDAL_HTTP_MAX_RETRY="5", GDAL_HTTP_RETRY_DELAY="5"):
        for attempt in range(4):
            try:
                with rasterio.open(signed) as ds:
                    tr = Transformer.from_crs("EPSG:4326", ds.crs, always_xy=True)
                    xs, ys = tr.transform([s["lon"] for s in samples], [s["lat"] for s in samples])
                    rc = [ds.index(x, y) for x, y in zip(xs, ys)]
                    r0, r1 = min(r for r, _ in rc), max(r for r, _ in rc)
                    c0, c1 = min(c for _, c in rc), max(c for _, c in rc)
                    win = Window(c0, r0, c1 - c0 + 1, r1 - r0 + 1)
                    arr = ds.read(1, window=win)
                    return arr, ds.window_transform(win), ds.crs.to_wkt(), [(r - r0, c - c0) for r, c in rc], ds.nodata, ds.dtypes[0]
            except Exception:
                if attempt == 3:
                    raise
                _TOKENS.clear()
                time.sleep(10 * (attempt + 1))
    raise AssertionError


def modis(source: str, locs: dict, manifest: dict) -> None:
    import numpy as np

    cfg = SOURCES["sources"][source]
    collection, assets = cfg["collection"], cfg["assets"]
    samples = locs["samples"]
    for season in seasons():
        days = season_days(season)
        rel = f"{source}/{season['season']}.npz"
        if _have(manifest, rel):
            continue
        items = []
        for block in _runs(days):
            items.extend(_search(collection, block[0], block[-1]))
        prefixes = {"terra": ("MOD",), "aqua": ("MYD",)}.get(cfg.get("platform", ""), ("MOD", "MYD"))
        # The catalogue's platform label is missing on items from late 2024, so the product name decides.
        items = [i for i in items if i["id"][:3] in prefixes]
        latest: dict[tuple, dict] = {}
        dropped = []
        for item in items:
            day = datetime.fromisoformat(item["properties"]["start_datetime"].replace("Z", "+00:00")).date()
            if day not in days:
                continue
            check_day(day)
            key = (item["id"][:3], day)
            old = latest.get(key)
            if old is None or item["id"].rsplit(".", 1)[1] > old["id"].rsplit(".", 1)[1]:
                if old is not None:
                    dropped.append(old["id"])
                latest[key] = item
            else:
                dropped.append(item["id"])
        keep = sorted(((day, item) for (_, day), item in latest.items()), key=lambda x: (x[0], x[1]["id"]))
        if not keep:
            raise SystemExit(f"{rel}: the catalogue returned no usable item; nothing stored")
        missing = {p: [d.isoformat() for d in days if (p, d) not in latest] for p in prefixes}
        jobs = [(day, item, a) for day, item in keep for a in assets if a in item["assets"]]
        missing_assets = sorted(f"{item['id']}|{a}" for _, item in keep for a in assets if a not in item["assets"])

        def work(job):
            day, item, a = job
            return job, _window(item["assets"][a]["href"], collection, samples)

        with ThreadPoolExecutor(max_workers=8) as pool:
            results = list(pool.map(work, jobs))
        arrays, meta = {}, []
        for (day, item, a), (arr, transform, crs, pix, nodata, dtype) in results:
            key = f"{item['id']}|{a}"
            arrays[key] = arr
            meta.append({"key": key, "item_id": item["id"], "date": day.isoformat(), "platform": item["properties"].get("platform"),
                         "asset": a, "href": item["assets"][a]["href"], "transform": list(transform)[:6], "crs_wkt": crs,
                         "nodata": nodata, "dtype": dtype, "sample_pixels": pix})
        buf = io.BytesIO()
        np.savez_compressed(buf, **{f"a{i}": arrays[m["key"]] for i, m in enumerate(meta)})
        body = buf.getvalue()
        again = np.load(io.BytesIO(body))
        if len(again.files) != len(meta) or any(again[f"a{i}"].shape != arrays[m["key"]].shape for i, m in enumerate(meta)):
            raise SystemExit(f"{rel}: stored arrays do not read back")
        _record(manifest, rel, body, source, stac_collection=collection, items=len(keep), arrays=len(meta),
                array_index=meta, sample_order="locations.json samples, in order", days_requested=len(days),
                products=list(prefixes), missing_dates=missing, missing_assets=missing_assets, older_duplicates_dropped=sorted(dropped))


def main(names: list[str]) -> None:
    locs = write_locations()
    manifest = load_manifest()
    order = ["om_era5_points", "om_era5_cells", "om_era5_land", "om_ifs", "om_gfs_hist", "nasa_power", "imd_rf025", "modis_snow", "modis_lst"]
    names = order if names == ["all"] else names
    for name in names:
        if name == "locations":
            continue
        print(f"== {name}")
        if name.startswith("om_"):
            open_meteo(name, locs, manifest)
        elif name == "nasa_power":
            nasa_power(locs, manifest)
        elif name == "imd_rf025":
            imd(manifest)
        elif name in ("modis_snow", "modis_lst"):
            modis(name, locs, manifest)
        else:
            raise SystemExit(f"unknown source {name}")


if __name__ == "__main__":
    main(sys.argv[1:] or ["locations"])
