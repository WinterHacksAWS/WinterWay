"""Loading a stored historical reanalysis period (PRD 6.4).

A replay is read from disk or S3 and never from the weather provider. Both the
provider's original answer and the validated content are checked, so a corrupt
file gives an error instead of slightly different weather.
"""

import hashlib
import json
from pathlib import Path

from .open_meteo import CONFIG, WeatherError, normalise, snapshot_id

FORMAT = "ww.replay-manifest.v1"


def load_replay(folder: Path) -> tuple[dict, dict]:
    """Returns the manifest and the validated weather snapshot."""
    try:
        manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
        payload = (folder / "payload.json").read_bytes()
    except (OSError, json.JSONDecodeError) as error:
        raise WeatherError("REPLAY_UNAVAILABLE", f"{folder.name} cannot be read") from error

    required = {"format", "mode", "payload_sha256", "points", "model_id", "replay_id"}
    if not isinstance(manifest, dict) or not required <= manifest.keys():
        raise WeatherError("REPLAY_CORRUPT", f"{folder.name} has an incomplete manifest")
    if manifest.get("format") != FORMAT or manifest.get("mode") != "HISTORICAL_REPLAY":
        raise WeatherError("REPLAY_CORRUPT", f"{folder.name} is not a replay manifest")
    if hashlib.sha256(payload).hexdigest() != manifest["payload_sha256"]:
        raise WeatherError("REPLAY_CORRUPT", f"{folder.name} does not match its checksum")

    snapshot = normalise(json.loads(payload), manifest["points"], CONFIG["replay"])
    if snapshot["model_id"] != manifest["model_id"] or snapshot_id(snapshot) != manifest["replay_id"]:
        raise WeatherError("REPLAY_CORRUPT", f"{folder.name} does not match its identity")
    return manifest, snapshot
