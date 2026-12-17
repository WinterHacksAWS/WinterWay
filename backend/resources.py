"""Finds the contract and settings, both in the repository and in the installed package.

The files live in contracts/ and config/ at the repository root. pyproject.toml
copies them into the package as backend/contracts/ and backend/config/.
"""

import json
from pathlib import Path

_PACKAGE = Path(__file__).resolve().parent


def load_json(folder: str, name: str) -> dict:
    for base in (_PACKAGE, _PACKAGE.parent):
        path = base / folder / name
        if path.is_file():
            return json.loads(path.read_text(encoding="utf-8"))
    raise FileNotFoundError(f"{folder}/{name} is missing from the backend package")
