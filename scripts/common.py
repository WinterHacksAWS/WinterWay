"""Shared helpers for the offline data scripts."""

import hashlib
import json
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"  # Not committed.
ROUTES = ROOT / "data" / "route"
EVIDENCE = ROOT / "docs" / "evidence"
CORRIDOR = json.loads((ROOT / "config" / "corridor.json").read_text(encoding="utf-8"))

_HEADERS = {"User-Agent": "winterway-data-prep/0.1"}


def fetch(url: str, form: dict | None = None, attempts: int = 5) -> bytes:
    """Download with bounded retries. Raises after the last failure."""
    data = urllib.parse.urlencode(form).encode() if form else None
    for attempt in range(1, attempts + 1):
        try:
            request = urllib.request.Request(url, data=data, headers=_HEADERS)
            with urllib.request.urlopen(request, timeout=200) as response:
                return response.read()
        except (urllib.error.URLError, TimeoutError) as error:
            status = getattr(error, "code", None)
            if attempt == attempts or (status and status < 500 and status != 429):
                raise
            print(f"attempt {attempt} failed ({error}); retrying")
            time.sleep(15 * attempt)
    raise AssertionError("unreachable")


def now_utc() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def settings_digest(settings: dict) -> str:
    """Names build settings by content, whatever the file's layout or line endings."""
    return sha256(json.dumps(settings, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode())


def write_json(path: Path, content: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(content, indent=2, ensure_ascii=False, allow_nan=False) + "\n"
    path.write_text(text, encoding="utf-8", newline="\n")
    print(f"wrote {path.relative_to(ROOT).as_posix()}")
