"""CLI entry point: py -3.11 -m sim <command>."""

from __future__ import annotations

import argparse
import sys
from typing import Sequence

from sim.cli import new_run, ping


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="sim")
    subparsers = parser.add_subparsers(dest="command", required=True)
    new_parser = subparsers.add_parser("new-run", help="create and freeze a run")
    new_run.add_arguments(new_parser)
    ping_parser = subparsers.add_parser("ping", help="one live DeepSeek call")
    ping.add_arguments(ping_parser)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "new-run":
        return new_run.command(args)
    if args.command == "ping":
        return ping.command(args)
    parser.error(f"unknown command: {args.command}")
    return 2


if __name__ == "__main__":
    sys.exit(main())
