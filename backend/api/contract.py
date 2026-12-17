"""Validation against the one committed wire schema (PRD 11.1)."""

import re

from jsonschema import Draft202012Validator, FormatChecker, ValidationError
from jsonschema.validators import extend

from backend.resources import load_json

SCHEMA = load_json("contracts", "ww.v1.schema.json")


def _pattern(_validator, pattern, instance, _schema):
    """Read patterns as JSON Schema and our TypeScript validator do.

    Python alone lets `$` match before a final line break and `\\d` match digits
    from any script, so it would accept text the rest of the system refuses.
    """
    strict = pattern[:-1] + r"\Z" if pattern.endswith("$") else pattern
    if isinstance(instance, str) and not re.search(strict, instance, re.ASCII):
        yield ValidationError(f"{instance!r} does not match {pattern!r}")


_Validator = extend(Draft202012Validator, {"pattern": _pattern})


def validator(definition: str, schema: dict = SCHEMA) -> Draft202012Validator:
    """A validator for one named type in the contract."""
    return _Validator(
        {"$defs": schema["$defs"], "$ref": f"#/$defs/{definition}"},
        format_checker=FormatChecker(),
    )
