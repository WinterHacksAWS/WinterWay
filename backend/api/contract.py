"""Validation against the one committed wire schema (PRD 11.1)."""

import json
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker

SCHEMA_PATH = Path(__file__).resolve().parents[2] / "contracts" / "ww.v1.schema.json"
SCHEMA = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))


def validator(definition: str, schema: dict = SCHEMA) -> Draft202012Validator:
    """A validator for one named type in the contract."""
    return Draft202012Validator(
        {"$defs": schema["$defs"], "$ref": f"#/$defs/{definition}"},
        format_checker=FormatChecker(),
    )
