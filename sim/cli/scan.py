"""The ``scan`` command: report I12 and I13 hits in a fork's request logs."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from sim.checks.scans import scan_run


def add_arguments(parser: Any) -> None:
    parser.add_argument("--run", required=True, help="run directory")
    parser.add_argument("--fork", default="S", help="fork id (default S)")


def command(args: Any) -> int:
    try:
        hits = scan_run(Path(args.run), args.fork)
    except (OSError, ValueError, KeyError) as exc:
        print(f"scan: {type(exc).__name__}: {exc}")
        return 2
    for hit in hits:
        print(f"{hit['invariant']} {hit['day']} {hit['call_id']} "
              f"{hit['purpose']}: {hit['term']}")
    print(f"scan: {len(hits)} hit(s)")
    return 1 if hits else 0


__all__ = ["add_arguments", "command"]
