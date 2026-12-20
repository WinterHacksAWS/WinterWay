"""A stored live forecast: the provider's exact answer and when it was fetched (PRD 6.1, 10.1).

The snapshot is named by its weather content. The fetch time and the model runs
behind it are kept beside it, outside that name, because fetching identical data
again must not look like a newer forecast.
"""

import hashlib
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from backend.domain.timing import iso_utc

from .open_meteo import CONFIG, WeatherError, normalise, request_url, snapshot_id

FORMAT = "ww.snapshot-manifest.v1"
HOUR = timedelta(hours=1)
FORECAST_HOURS = (50, 98)  # What a stored forecast may have been asked for: 50 hours until 20 December 2026, then 98 (E9).


def build_manifest(
    payload: bytes,
    points: list[dict],
    fetched: datetime,
    model_runs: list[dict],
    source: dict = CONFIG["live"],
) -> tuple[dict, dict]:
    """Check a freshly fetched answer. Returns the manifest to store and the snapshot."""
    if fetched.utcoffset() != timedelta(0):
        raise WeatherError("BAD_TIMES", "the fetch time must be UTC")
    try:
        content = json.loads(payload)
    except ValueError as error:
        raise WeatherError("MALFORMED", "the answer is not JSON") from error
    snapshot = normalise(content, points, source)
    _check_hours(snapshot, fetched, source)
    started = oldest_run_start(model_runs, fetched, source)
    manifest = {
        "format": FORMAT,
        "mode": "LIVE",
        "snapshot_id": snapshot_id(snapshot),
        "provider": snapshot["provider"],
        "model_id": snapshot["model_id"],
        "request": request_url(source, points, past_hours=source["past_hours"], forecast_hours=source["forecast_hours"]),
        "points": points,
        "payload_sha256": hashlib.sha256(payload).hexdigest(),
        "fetched_utc": iso_utc(fetched),
        "model_runs": model_runs,
        "model_run_started_utc": iso_utc(started) if started else None,
    }
    return manifest, snapshot


def oldest_run_start(model_runs: list[dict], fetched: datetime, source: dict = CONFIG["live"]) -> datetime | None:
    """When the oldest run behind the forecast started, or None if that cannot be shown.

    The provider publishes run times apart from the forecast. They describe it
    only if every configured product is listed and each run was already
    available when the forecast was fetched. Anything else gives None, so the
    forecast cannot be called fresh.
    """
    try:
        if {run["source"] for run in model_runs} != set(source["run_metadata"]):
            return None
        times = [(_instant(run["run_started_utc"]), _instant(run["run_available_utc"])) for run in model_runs]
    except (KeyError, TypeError, ValueError, AttributeError):
        return None
    if any(not started <= available <= fetched for started, available in times):
        return None
    return min(started for started, _ in times)


def forecast_times(manifest: dict) -> tuple[datetime, datetime | None]:
    """The fetch time and oldest model-run start, for a LIVE context."""
    started = manifest["model_run_started_utc"]
    return _instant(manifest["fetched_utc"]), _instant(started) if started else None


def current_snapshot(root: Path) -> tuple[dict, dict]:
    """The snapshot that current.json pins: its manifest and validated content."""
    try:
        pointer = json.loads((root / "current.json").read_text(encoding="utf-8"))
        folder, pin = root / pointer["folder"], pointer["manifest_sha256"]
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise WeatherError("SNAPSHOT_UNAVAILABLE", "no pinned snapshot can be read") from error
    return load_snapshot(folder, pin)


def publish_snapshot(root: Path, payload: bytes, manifest: dict) -> Path:
    """Store a snapshot and point current.json at it, unless a newer one is there."""
    folder = write_snapshot(root, payload, manifest)
    try:
        newer = current_snapshot(root)[0]["fetched_utc"] >= manifest["fetched_utc"]
    except WeatherError:
        newer = False
    if not newer:
        pointer = {
            "folder": folder.relative_to(root).as_posix(),
            "manifest_sha256": hashlib.sha256((folder / "manifest.json").read_bytes()).hexdigest(),
        }
        (root / "current.json").write_text(json.dumps(pointer, indent=2) + "\n", encoding="utf-8", newline="\n")
    return folder


def write_snapshot(root: Path, payload: bytes, manifest: dict) -> Path:
    """Store both files. A snapshot already stored is never overwritten.

    The fetch time cannot be worked out from the data, so only the checksum in
    current.json shows that it was edited. Use current_snapshot to read.
    """
    folder = root / manifest["snapshot_id"] / manifest["fetched_utc"].replace(":", "")
    if folder.exists():
        load_snapshot(folder)
        return folder
    folder.mkdir(parents=True)
    (folder / "payload.json").write_bytes(payload)
    text = json.dumps(manifest, indent=2, ensure_ascii=False, allow_nan=False) + "\n"
    (folder / "manifest.json").write_text(text, encoding="utf-8", newline="\n")
    return folder


def load_snapshot(folder: Path, manifest_sha256: str | None = None) -> tuple[dict, dict]:
    """Returns the manifest and the validated snapshot. Never calls the provider."""
    try:
        raw = (folder / "manifest.json").read_bytes()
        payload = (folder / "payload.json").read_bytes()
    except OSError as error:
        raise WeatherError("SNAPSHOT_UNAVAILABLE", f"{folder.name} cannot be read") from error
    if manifest_sha256 is not None and hashlib.sha256(raw).hexdigest() != manifest_sha256:
        raise WeatherError("SNAPSHOT_CORRUPT", f"{folder.name} manifest is not the published one")
    try:
        stored = json.loads(raw)
        if hashlib.sha256(payload).hexdigest() != stored["payload_sha256"]:
            raise WeatherError("SNAPSHOT_CORRUPT", f"{folder.name} does not match its checksum")
        manifest, snapshot = build_manifest(
            payload, stored["points"], _instant(stored["fetched_utc"]), stored["model_runs"],
            stored_source(stored["request"]),
        )
    except WeatherError:
        raise
    except (AttributeError, KeyError, TypeError, ValueError) as error:
        raise WeatherError("SNAPSHOT_CORRUPT", f"{folder.name} cannot be checked") from error
    if manifest != stored:
        raise WeatherError("SNAPSHOT_CORRUPT", f"{folder.name} does not describe its data")
    return stored, snapshot


def stored_source(request: str, source: dict = CONFIG["live"]) -> dict:
    """The settings a stored forecast was asked for with: its own number of hours, so one from before a change still loads."""
    hours = parse_qs(urlsplit(request).query).get("forecast_hours", [""])[0]
    if hours not in {str(n) for n in FORECAST_HOURS}:
        raise WeatherError("WRONG_PERIOD", "the stored forecast was not asked for a known number of hours")
    return {**source, "forecast_hours": int(hours)}


def _check_hours(snapshot: dict, fetched: datetime, source: dict) -> None:
    """The hours must be the unbroken run that was asked for, around the fetch time.

    One hour of slack covers a fetch that straddles the turn of an hour.
    """
    times = [datetime.fromtimestamp(t, UTC) for t in snapshot["times_unix"]]
    first = fetched.replace(minute=0, second=0, microsecond=0) - source["past_hours"] * HOUR
    expected = source["past_hours"] + source["forecast_hours"]
    unbroken = all(b - a == HOUR for a, b in zip(times, times[1:]))
    if len(times) != expected or not unbroken or abs(times[0] - first) > HOUR:
        raise WeatherError("WRONG_PERIOD", "the hours returned are not the hours requested")


def _instant(text: str) -> datetime:
    instant = datetime.fromisoformat(text.replace("Z", "+00:00"))
    if instant.utcoffset() != timedelta(0):
        raise ValueError("times are UTC")
    return instant
