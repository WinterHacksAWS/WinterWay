"""A stored forecast for every point of an area (E6, AR-13, AP-14).

Fetched by the area schedule in batches of at most 50 points, and published whole or not at all. Each
batch keeps the provider's exact answer. The batches are checked one by one with the same rules as the
five-point forecast and then joined into one snapshot with the same hours.

Stored apart from today's forecast: locally in `data/area-forecasts/<area>/`, on AWS under `areas/` with the
items `AREA#<area>#POINTER` and `AREA#<area>#ATTEMPT`. Nothing here calls the provider.
"""

import hashlib
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

from backend.domain.timing import iso_utc

from .open_meteo import CONFIG, WeatherError, coverage, normalise, request_url, snapshot_id
from .snapshot import _check_hours, oldest_run_start, stored_source

FORMAT = "ww.area-snapshot-manifest.v1"
FOLDER = "area-forecasts"  # data/<FOLDER>/<area id>/, never a folder called live
BATCH = 50


def batches(points: list[dict], size: int = BATCH) -> list[list[dict]]:
    """Points in request order, cut into batches. Never a batch of one: the provider answers a single
    location without the list it gives for several (plan, section 7)."""
    groups = [points[i:i + size] for i in range(0, len(points), size)]
    if len(groups) > 1 and len(groups[-1]) == 1:
        groups[-2], groups[-1] = groups[-2][:-1], [groups[-2][-1], groups[-1][0]]
    if len(groups) == 1 and len(groups[0]) == 1:
        raise WeatherError("BATCH_OF_ONE", "an area needs at least two forecast points")
    return groups


def join(payloads: list[bytes], points: list[dict], fetched: datetime, source: dict = CONFIG["live"]) -> dict:
    """Check every batch and join them into one snapshot with all points, in order."""
    if fetched.utcoffset() != timedelta(0):
        raise WeatherError("BAD_TIMES", "the fetch time must be UTC")
    groups = batches(points)
    if len(payloads) != len(groups):
        raise WeatherError("WRONG_BATCHES", f"expected {len(groups)} batches")
    parts = []
    for payload, group in zip(payloads, groups):
        try:
            content = json.loads(payload)
        except ValueError as error:
            raise WeatherError("MALFORMED", "a batch is not JSON") from error
        part = normalise(content, group, source)
        _check_hours(part, fetched, source)
        parts.append(part)
    first = parts[0]
    for part in parts[1:]:
        for name in ("times_unix", "units", "absent_optional", "model_id", "provider"):
            if part[name] != first[name]:
                raise WeatherError("BATCHES_DIFFER", f"the batches have different {name}")
    joined = {**first, "points": [row for part in parts for row in part["points"]]}
    coverage(joined)
    return joined


def build_manifest(
    area_id: str, area_version: str, points: list[dict], payloads: list[bytes], fetched: datetime,
    model_runs: list[dict], source: dict = CONFIG["live"],
) -> tuple[dict, dict]:
    snapshot = join(payloads, points, fetched, source)
    started = oldest_run_start(model_runs, fetched, source)
    groups = batches(points)
    manifest = {
        "format": FORMAT,
        "mode": "LIVE",
        "area_id": area_id,
        "area_version": area_version,
        "snapshot_id": snapshot_id(snapshot),
        "provider": snapshot["provider"],
        "model_id": snapshot["model_id"],
        "points": points,
        "batches": [
            {
                "file": f"batch-{i:03d}.json",
                "points": len(group),
                "request": request_url(source, group, past_hours=source["past_hours"], forecast_hours=source["forecast_hours"]),
                "payload_sha256": hashlib.sha256(payload).hexdigest(),
            }
            for i, (group, payload) in enumerate(zip(groups, payloads))
        ],
        "fetched_utc": iso_utc(fetched),
        "model_runs": model_runs,
        "model_run_started_utc": iso_utc(started) if started else None,
    }
    return manifest, snapshot


def write(root: Path, payloads: list[bytes], manifest: dict) -> Path:
    """Store every batch and the manifest. A stored snapshot is never overwritten."""
    folder = root / manifest["snapshot_id"] / manifest["fetched_utc"].replace(":", "")
    if folder.exists():
        load(folder)
        return folder
    folder.mkdir(parents=True)
    for entry, payload in zip(manifest["batches"], payloads):
        (folder / entry["file"]).write_bytes(payload)
    text = json.dumps(manifest, indent=2, ensure_ascii=False, allow_nan=False) + "\n"
    (folder / "manifest.json").write_text(text, encoding="utf-8", newline="\n")
    return folder


def publish(root: Path, payloads: list[bytes], manifest: dict) -> Path:
    """Store a snapshot and point current.json at it, unless a newer one is already there."""
    folder = write(root, payloads, manifest)
    try:
        newer = current(root)[0]["fetched_utc"] >= manifest["fetched_utc"]
    except WeatherError:
        newer = False
    if not newer:
        pointer = {
            "folder": folder.relative_to(root).as_posix(),
            "manifest_sha256": hashlib.sha256((folder / "manifest.json").read_bytes()).hexdigest(),
        }
        (root / "current.json").write_text(json.dumps(pointer, indent=2) + "\n", encoding="utf-8", newline="\n")
    return folder


def current(root: Path) -> tuple[dict, dict]:
    """The snapshot that `root/current.json` pins: its manifest and the joined, checked content."""
    try:
        pointer = json.loads((root / "current.json").read_text(encoding="utf-8"))
        folder, pin = root / pointer["folder"], pointer["manifest_sha256"]
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise WeatherError("SNAPSHOT_UNAVAILABLE", "no pinned area snapshot can be read") from error
    return load(folder, pin)


def load(folder: Path, manifest_sha256: str | None = None) -> tuple[dict, dict]:
    try:
        raw = (folder / "manifest.json").read_bytes()
    except OSError as error:
        raise WeatherError("SNAPSHOT_UNAVAILABLE", f"{folder.name} cannot be read") from error
    if manifest_sha256 is not None and hashlib.sha256(raw).hexdigest() != manifest_sha256:
        raise WeatherError("SNAPSHOT_CORRUPT", f"{folder.name} manifest is not the published one")
    try:
        stored = json.loads(raw)
        if stored.get("format") != FORMAT:
            raise WeatherError("SNAPSHOT_CORRUPT", f"{folder.name} is not an area snapshot")
        payloads = [(folder / entry["file"]).read_bytes() for entry in stored["batches"]]
        if any(hashlib.sha256(p).hexdigest() != e["payload_sha256"] for p, e in zip(payloads, stored["batches"])):
            raise WeatherError("SNAPSHOT_CORRUPT", f"{folder.name} does not match its checksums")
        manifest, snapshot = build_manifest(
            stored["area_id"], stored["area_version"], stored["points"], payloads,
            datetime.fromisoformat(stored["fetched_utc"].replace("Z", "+00:00")).astimezone(UTC), stored["model_runs"],
            stored_source(stored["batches"][0]["request"]),
        )
    except WeatherError:
        raise
    except (AttributeError, KeyError, TypeError, ValueError, OSError) as error:
        raise WeatherError("SNAPSHOT_CORRUPT", f"{folder.name} cannot be checked") from error
    if manifest != stored:
        raise WeatherError("SNAPSHOT_CORRUPT", f"{folder.name} does not describe its data")
    return stored, snapshot


def subset(snapshot: dict, ids: list[str]) -> dict:
    """The same snapshot with only these points, in this order."""
    rows = {row["weather_point_id"]: row for row in snapshot["points"]}
    missing = [i for i in ids if i not in rows]
    if missing:
        raise WeatherError("POINT_MISSING", f"{len(missing)} point(s) of this road have no forecast")
    return {**snapshot, "points": [rows[i] for i in ids]}
