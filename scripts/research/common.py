"""Shared rules for the historical winter research dataset.

Standard library only, so the January 2026 guard can be tested anywhere.
Nothing here is used by the backend or by exposure evaluation.
"""

import json
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SOURCES = json.loads((Path(__file__).with_name("sources.json")).read_text(encoding="utf-8"))
RAW = ROOT / "data" / "raw" / "research"  # Not committed (see .gitignore).
OUT = ROOT / "data" / "research"
MANIFEST = OUT / "raw-manifest.json"
IST = timedelta(hours=5, minutes=30)
CLASSES = ("OBSERVED", "MODELLED", "SYNTHETIC")


def _utc(text: str) -> datetime:
    return datetime.fromisoformat(text.replace("Z", "+00:00")).astimezone(UTC)


HOLDOUT_START = _utc(SOURCES["holdout"]["start_utc"])
HOLDOUT_END = _utc(SOURCES["holdout"]["end_utc"])


class HoldoutError(ValueError):
    """A request or record would touch the January 2026 final test."""


def overlaps_holdout(start: datetime, end: datetime) -> bool:
    """True if the closed interval [start, end] touches January 2026 IST."""
    return start < HOLDOUT_END and end >= HOLDOUT_START


def check_hours(start: datetime, end: datetime) -> None:
    if overlaps_holdout(start, end):
        raise HoldoutError(f"{start.isoformat()} to {end.isoformat()} touches the January 2026 final test")


def daily_window_touches_holdout(day: date, window_start_offset: timedelta, length: timedelta = timedelta(days=1)) -> bool:
    """A daily value accumulated from local midnight + offset, in UTC terms."""
    start = datetime.combine(day, datetime.min.time(), UTC) + window_start_offset
    return overlaps_holdout(start, start + length - timedelta(microseconds=1))


def check_day(day: date) -> None:
    """Daily products labelled by calendar date: January 2026 is refused outright."""
    if (day.year, day.month) == (2026, 1):
        raise HoldoutError(f"{day.isoformat()} is in the January 2026 final test")


def seasons() -> list[dict]:
    """Winters (December to February) with hour ranges in UTC that avoid the holdout.

    Each range is closed: [first_hour, last_hour]. The season ending in 2026 is split
    around January 2026 IST, so its first hours of 1 February IST are not fetched.
    """
    cfg = SOURCES["seasons"]
    out = []
    for year in range(cfg["first_winter_ending"], cfg["last_winter_ending"] + 1):
        first = datetime(year - 1, 12, 1, tzinfo=UTC)
        end_feb = date(year, 3, 1) - timedelta(days=1)
        last = datetime.combine(end_feb, datetime.min.time(), UTC) + timedelta(hours=23)
        if overlaps_holdout(first, last):
            ranges = [
                (first, HOLDOUT_START - timedelta(minutes=30)),  # 18:00 UTC = 23:30 IST, 31 December
                (HOLDOUT_END + timedelta(minutes=30), last),     # 19:00 UTC = 00:30 IST, 1 February
            ]
        else:
            ranges = [(first, last)]
        for a, b in ranges:
            check_hours(a, b)
        out.append({"season": f"{year - 1}-{str(year)[2:]}", "ranges": ranges})
    return out


def season_days(season: dict) -> list[date]:
    """Calendar days fully inside the season's ranges, by UTC date, outside January 2026."""
    days = []
    for a, b in season["ranges"]:
        d = a.date()
        while d <= b.date():
            if (d.year, d.month) != (2026, 1):
                days.append(d)
            d += timedelta(days=1)
    return sorted(set(days))


def season_of(day: date) -> str:
    year = day.year + 1 if day.month == 12 else day.year
    return f"{year - 1}-{str(year)[2:]}"


def iso(t: datetime) -> str:
    return t.astimezone(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")


def load_manifest() -> dict:
    if MANIFEST.exists():
        return json.loads(MANIFEST.read_text(encoding="utf-8"))
    return {"format": "ww.research-raw-manifest.v1", "files": {}}


GRID_KEYS = ("crs_wkt", "transform", "sample_pixels")


def compact_manifest(manifest: dict) -> dict:
    """Store each MODIS pixel grid once per file; arrays refer to it by a content hash.

    The grid (CRS, pixel transform, and the pixel under every road sample) is
    identical for all arrays of one product, so repeating it added about 90 MB.
    Idempotent: entries already compacted are left as they are.
    """
    import hashlib

    for entry in manifest["files"].values():
        index = entry.get("array_index")
        if not index:
            continue
        grids = entry.setdefault("grids", {})
        for meta in index:
            if "grid" in meta:
                continue
            grid = {k: meta.pop(k) for k in GRID_KEYS}
            gid = hashlib.sha256(json.dumps(grid, sort_keys=True).encode()).hexdigest()[:16]
            if grids.setdefault(gid, grid) != grid:
                raise ValueError("grid hash collision")
            meta["grid"] = gid
    return manifest


def array_meta(entry: dict, meta: dict) -> dict:
    """An array's full description, with its grid restored."""
    return {**meta, **entry["grids"][meta["grid"]]} if "grid" in meta else meta


def save_manifest(manifest: dict) -> None:
    compact_manifest(manifest)
    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(manifest, indent=1, sort_keys=True, ensure_ascii=False) + "\n"
    tmp = MANIFEST.with_suffix(".tmp")
    tmp.write_text(text, encoding="utf-8", newline="\n")
    tmp.replace(MANIFEST)
