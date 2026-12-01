"""Fixed, in-memory validation of at most 50 synthetic JSON records."""

import json

from jsonschema import Draft202012Validator
from referencing import Registry


def _schema():
    # A fresh private schema per call; callers cannot supply a schema.
    return {
        "type": "object",
        "required": ["id", "active"],
        "properties": {
            "id": {"type": "string", "minLength": 1},
            "active": {"type": "boolean"},
        },
        "additionalProperties": False,
    }


def _assert_inline(value):
    """Recursively reject reference/resource keywords before construction."""
    if isinstance(value, dict):
        for key, child in value.items():
            if key == "properties":
                for property_schema in child.values():
                    _assert_inline(property_schema)
                continue
            if key in {
                "$ref", "$dynamicRef", "$recursiveRef", "$id", "$schema",
                "id", "$vocabulary",
            }:
                raise ValueError("INVALID_SCHEMA")
            _assert_inline(child)
    elif isinstance(value, list):
        for child in value:
            _assert_inline(child)


def _deny_retrieval(uri):
    raise RuntimeError("RESOURCE_ACCESS_DENIED")


def _make_validator(retrieve=_deny_retrieval):
    schema = _schema()
    _assert_inline(schema)
    # Explicit registry replaces jsonschema's default remote retrieval behavior.
    # Even an injected callback returning a resource cannot enable retrieval.
    def guarded(uri):
        try:
            retrieve(uri)
        except Exception:
            pass
        raise RuntimeError("RESOURCE_ACCESS_DENIED") from None

    return Draft202012Validator(schema, registry=Registry(retrieve=guarded))


def _reject_constant(value):
    raise ValueError("INVALID_BATCH")


def validate_json(source):
    """Return indices and generic codes only; accept JSON text only.

    Batch shape is checked before validator construction. No row values,
    validator messages, source text or exception text are returned or logged.
    """
    if not isinstance(source, str):
        return {"error": "INVALID_BATCH"}
    try:
        rows = json.loads(source, parse_constant=_reject_constant)
    except (ValueError, RecursionError):
        return {"error": "INVALID_BATCH"}
    if not isinstance(rows, list) or len(rows) > 50:
        return {"error": "INVALID_BATCH"}
    validator = _make_validator()
    accepted, rejected = [], []
    for index, row in enumerate(rows):
        if validator.is_valid(row):
            accepted.append(index)
        else:
            rejected.append({"index": index, "error": "INVALID_ROW"})
    return {"accepted": accepted, "rejected": rejected}
