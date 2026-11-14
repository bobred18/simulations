"""The ``fork`` command: copy a parent snapshot into a new fork."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from sim.core.forks import fork as create_fork

# The command module carries the same function name as the core module, so a
# test can import it from either place.
fork = create_fork


def add_arguments(parser: Any) -> None:
    parser.add_argument("--run", required=True, help="run directory")
    parser.add_argument("--parent", required=True, help="parent fork id")
    parser.add_argument("--at-day", required=True, type=int, dest="at_day",
                        help="the parent's last completed day")
    parser.add_argument("--child", required=True, help="new fork id")
    parser.add_argument("--diet", required=True, help="S, A, B, C, D or E")
    parser.add_argument("--salt", default="", help="life-draw salt (default empty)")
    parser.add_argument("--twin-of", default=None, dest="twin_of",
                        help="the fork this is a twin of")


def command(args: Any) -> int:
    run_dir = Path(args.run)
    try:
        record = create_fork(run_dir, args.parent, args.at_day, args.child,
                             args.diet, args.salt, args.twin_of)
    except (OSError, ValueError) as exc:
        print(f"fork: {exc}")
        return 2
    print(f"forked {record['parent']} -> {record['fork_id']} "
          f"at day {record['at_day']}, diet {record['diet']}")
    return 0


__all__ = ["add_arguments", "command", "fork"]
