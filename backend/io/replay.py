"""Loading a stored historical reanalysis period (PRD 6.4).

A replay is read from disk or S3 and never from the weather provider. Both the
provider's original answer and the validated content are checked, so a corrupt
file gives an error instead of slightly different weather. current.json pins the
manifest itself, so its status, dates and limitations cannot change unnoticed.
"""

import hashlib
import json
from datetime import date, datetime, time, timedelta
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from backend.domain.timing import iso_utc, local_to_utc
from backend.domain.weather import hours_in_local_day

from .open_meteo import CONFIG, WeatherError, coverage, date_period, normalise, series, snapshot_id

FORMAT = "ww.replay-manifest.v1"
STATUSES = ("CANDIDATE", "ACCEPTED")


def current_replay(root: Path) -> tuple[dict, dict]:
    """The replay that current.json pins: its manifest and validated snapshot."""
    try:
        pointer = json.loads((root / "current.json").read_text(encoding="utf-8"))
        replay_id, pin = pointer["replay_id"], pointer["manifest_sha256"]
        folder = root / replay_id
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise WeatherError("REPLAY_UNAVAILABLE", "no pinned replay can be read") from error
    return load_replay(folder, pin)


def load_replay(folder: Path, manifest_sha256: str | None = None) -> tuple[dict, dict]:
    """Returns the manifest and the validated weather snapshot.

    Pass `manifest_sha256` to require exactly the pinned manifest. Without it
    the manifest is only checked against the data it describes, which is what
    an importer needs before it pins one.
    """
    try:
        raw = (folder / "manifest.json").read_bytes()
        payload = (folder / "payload.json").read_bytes()
    except OSError as error:
        raise WeatherError("REPLAY_UNAVAILABLE", f"{folder.name} cannot be read") from error
    if manifest_sha256 is not None and hashlib.sha256(raw).hexdigest() != manifest_sha256:
        raise WeatherError("REPLAY_CORRUPT", f"{folder.name} manifest is not the pinned one")
    try:
        return _checked(folder.name, json.loads(raw), payload)
    except WeatherError:
        raise
    except (AttributeError, IndexError, KeyError, OverflowError, TypeError, ValueError) as error:
        detail = type(error).__name__
        raise WeatherError("REPLAY_CORRUPT", f"{folder.name} cannot be checked ({detail})") from error


def _checked(name: str, manifest: object, payload: bytes) -> tuple[dict, dict]:
    def corrupt(why: str) -> WeatherError:
        return WeatherError("REPLAY_CORRUPT", f"{name} {why}")

    required = {"format", "mode", "status", "payload_sha256", "points", "model_id", "replay_id", "request"}
    if not isinstance(manifest, dict) or not required <= manifest.keys():
        raise corrupt("has an incomplete manifest")
    if manifest["format"] != FORMAT or manifest["mode"] != "HISTORICAL_REPLAY":
        raise corrupt("is not a replay manifest")
    if hashlib.sha256(payload).hexdigest() != manifest["payload_sha256"]:
        raise corrupt("does not match its checksum")

    query = parse_qs(urlsplit(manifest["request"]).query)
    period = date_period(query["start_date"][0], query["end_date"][0])
    snapshot = normalise(json.loads(payload), manifest["points"], CONFIG["replay"], period)
    if snapshot["model_id"] != manifest["model_id"] or snapshot_id(snapshot) != manifest["replay_id"]:
        raise corrupt("does not match its identity")
    if query["models"][0] != snapshot["model_id"]:
        raise corrupt("records a request for another model")

    described = describe(snapshot, manifest["local_dates"])
    for key, value in described.items():
        if manifest.get(key) != value:
            raise corrupt(f"states a {key} that its data does not have")
    if not period[0] <= _instant(described["analysis_start_utc"]) <= _instant(described["analysis_end_utc"]):
        raise corrupt("analyses days outside its data")

    _check_status(manifest, corrupt)
    return manifest, snapshot


def describe(snapshot: dict, local_dates: list[str]) -> dict:
    """The manifest entries that follow from the data itself. Shared with the importer."""
    bounds, times = coverage(snapshot), next(iter(series(snapshot).values())).times
    days = [date.fromisoformat(d) for d in local_dates]
    start = local_to_utc(days[0], time.min)
    end = local_to_utc(days[-1], time.min) + timedelta(days=1)
    cells = {str(row["returned_lon_lat"]) for row in snapshot["points"]}
    return {
        "local_dates": local_dates,
        "analysis_start_utc": iso_utc(start),
        "analysis_end_utc": iso_utc(end),
        "coverage_start_utc": iso_utc(bounds["start"]),
        "coverage_end_utc": iso_utc(bounds["end"]),
        "holes": [iso_utc(h) for h in bounds["holes"]],
        "hours_per_local_date": {d.isoformat(): len(hours_in_local_day(times, d)) for d in days},
        "units": snapshot["units"],
        "absent_optional": snapshot["absent_optional"],
        "grid": [{k: v for k, v in row.items() if k != "values"} for row in snapshot["points"]],
        "distinct_grid_cells": len(cells),
    }


def _instant(text: str) -> datetime:
    return datetime.fromisoformat(text.replace("Z", "+00:00"))


def _check_status(manifest: dict, corrupt) -> None:
    if not manifest.get("limitations"):
        raise corrupt("lists no limitations")
    _instant(manifest["retrieved_utc"])  # Must be a real time.
    if manifest["status"] not in STATUSES:
        raise corrupt("has an unknown status")
    reasons = manifest.get("not_accepted_because")
    if manifest["status"] == "CANDIDATE" and not reasons:
        raise corrupt("is a candidate without a reason")
    if manifest["status"] == "ACCEPTED":
        accepted = manifest.get("accepted")
        if reasons or not isinstance(accepted, dict) or not {"by", "on"} <= accepted.keys():
            raise corrupt("claims acceptance without saying who accepted it and when")
