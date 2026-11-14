"""Small filesystem helpers used by the content-addressed stores and snapshots."""

from __future__ import annotations

import os
import tempfile
from pathlib import Path
from typing import Any

from sim.core import canon


def write_bytes_atomic(path: Path, data: bytes) -> None:
    """Write bytes to a sibling temporary file, then rename it into place."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent)
    temporary_path = Path(temporary)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
        os.replace(temporary_path, path)
    except BaseException:
        try:
            temporary_path.unlink()
        except FileNotFoundError:
            pass
        raise


def write_json_atomic(path: Path, obj: Any) -> bytes:
    """Write an object's canonical bytes atomically and return those bytes."""
    data = canon.dumps(obj)
    write_bytes_atomic(path, data)
    return data


def read_json(path: Path) -> Any:
    """Read a UTF-8 JSON file."""
    import json

    with Path(path).open("r", encoding="utf-8") as handle:
        return json.load(handle)
