"""Content-addressed JSON blobs (request bodies and other frozen objects)."""

from __future__ import annotations

import json
import re
import time
from pathlib import Path
from typing import Any

from sim.core import canon
from sim.core.fsutil import write_bytes_atomic

_SHA_RE = re.compile(r"^[0-9a-f]{64}$")


def _blob_path(run_dir: str | Path, sha: str) -> Path:
    if not _SHA_RE.match(sha):
        raise ValueError(f"invalid blob sha: {sha!r}")
    return Path(run_dir) / "blobs" / f"{sha}.json"


def _same_bytes(path: Path, data: bytes) -> bool:
    try:
        return path.read_bytes() == data
    except PermissionError:
        return False


def put(run_dir: str | Path, obj: Any) -> str:
    """Write canonical JSON under blobs/<sha>.json and return the sha.

    Parallel forks can race to create the same content-addressed file.  Windows
    may deny the rename while the other writer owns the target; an existing
    target with the same bytes is that writer's success, not an error.
    """
    data = canon.dumps(obj)
    sha = canon.sha256_hex(data)
    path = _blob_path(run_dir, sha)
    for attempt in range(10):
        if path.exists():
            if _same_bytes(path, data):
                return sha
            raise ValueError(
                f"blob {sha} exists with different bytes than its content")
        try:
            write_bytes_atomic(path, data)
            return sha
        except PermissionError:
            if path.exists() and _same_bytes(path, data):
                return sha
            if attempt == 9:
                raise
            time.sleep(0.005 * (attempt + 1))
    raise AssertionError("unreachable")


def get(run_dir: str | Path, sha: str) -> Any:
    """Read a blob and verify that its bytes still hash to its name."""
    path = _blob_path(run_dir, sha)
    with path.open("rb") as handle:
        data = handle.read()
    actual = canon.sha256_hex(data)
    if actual != sha:
        raise ValueError(f"blob {sha} is corrupt: bytes hash to {actual}")
    return json.loads(data.decode("utf-8"))


__all__ = ["get", "put"]
