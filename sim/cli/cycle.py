"""The ``cycle`` command: shared week, forks, probes, measures, report."""

from __future__ import annotations

from typing import Any

from sim.cycle.runner import cycle_from_cli


def add_arguments(parser: Any) -> None:
    parser.add_argument("--run", required=True, help="run directory")
    parser.add_argument("--cycle", required=True, type=int, help="cycle number")
    parser.add_argument("--split", required=True, type=int,
                        help="last day of S's shared week")
    parser.add_argument("--end", required=True, type=int,
                        help="last day of the cycle")
    parser.add_argument("--jobs", type=int, default=None,
                        help="parallel fork processes (default config cycle.jobs)")
    parser.add_argument("--fake", action="store_true",
                        help="use the deterministic fake, no network")
    parser.add_argument("--priced-fake", action="store_true",
                        dest="priced_fake", help="test-only: price the fake")


def command(args: Any) -> int:
    return cycle_from_cli(args)


__all__ = ["add_arguments", "command"]
