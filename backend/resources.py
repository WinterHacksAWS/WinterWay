"""Finds the contract and settings, both in the repository and in the installed package.

The files live in contracts/ and config/ at the repository root. pyproject.toml
copies them into the package as backend/contracts/ and backend/config/.
"""

import json
from pathlib import Path

_PACKAGE = Path(__file__).resolve().parent


def read_bytes(folder: str, name: str) -> bytes:
    for base in (_PACKAGE, _PACKAGE.parent):
        path = base / folder / name
        if path.is_file():
            return path.read_bytes()
    raise FileNotFoundError(f"{folder}/{name} is missing from the backend package")


def load_json(folder: str, name: str) -> dict:
    return json.loads(read_bytes(folder, name).decode("utf-8"))
