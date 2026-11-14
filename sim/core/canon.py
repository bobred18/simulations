"""Canonical JSON: sorted keys, compact separators, four-decimal floats, one LF."""

from __future__ import annotations

import hashlib
import json
import math
from typing import Any

FLOAT_DIGITS = 4


class CanonicalJSONError(ValueError):
    """An object cannot be represented in the harness's canonical form."""


def _round_floats(value: Any, path: str = "$") -> Any:
    """Round every float recursively, rejecting NaN and infinity first."""
    if isinstance(value, float):
        if not math.isfinite(value):
            raise CanonicalJSONError(f"non-finite float at {path}")
        return round(value, FLOAT_DIGITS)
    if isinstance(value, dict):
        out = {}
        for key, item in value.items():
            if not isinstance(key, str):
                raise CanonicalJSONError(f"non-string key at {path}: {key!r}")
            out[key] = _round_floats(item, f"{path}.{key}")
        return out
    if isinstance(value, (list, tuple)):
        return [_round_floats(item, f"{path}[{i}]") for i, item in enumerate(value)]
    return value


def dumps(obj: Any) -> bytes:
    """Return canonical UTF-8 bytes, ending in exactly one LF.

    Floats are rounded recursively to four decimal places.  NaN and infinity
    are refused rather than serialised as non-standard JSON.
    """
    try:
        normalized = _round_floats(obj)
        text = json.dumps(
            normalized,
            sort_keys=True,
            ensure_ascii=False,
            separators=(",", ":"),
            allow_nan=False,
        )
    except (TypeError, ValueError) as exc:
        if isinstance(exc, CanonicalJSONError):
            raise
        raise CanonicalJSONError(str(exc)) from exc
    return text.encode("utf-8") + b"\n"


def loads(data: bytes | str) -> Any:
    """Parse JSON.  Present for symmetry; no canonicality check is imposed."""
    if isinstance(data, bytes):
        data = data.decode("utf-8")
    return json.loads(data)


def sha256_hex(data: bytes | bytearray | memoryview) -> str:
    """Lowercase hex SHA-256 of bytes."""
    return hashlib.sha256(bytes(data)).hexdigest()


def canonical_hash(obj: Any) -> str:
    """SHA-256 of an object's canonical bytes."""
    return sha256_hex(dumps(obj))
