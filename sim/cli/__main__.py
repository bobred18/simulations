"""CLI entry point: py -3.11 -m sim <command>."""

from __future__ import annotations

import argparse
import sys
from typing import Sequence

from sim.cli import (
    add_letter,
    calibrate_near,
    cycle,
    fork,
    ideas,
    measure,
    new_run,
    ping,
    probe,
    replay_day,
    run_day,
    run_days,
    scan,
)
from sim.world import build_src


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="sim")
    subparsers = parser.add_subparsers(dest="command", required=True)
    new_parser = subparsers.add_parser("new-run", help="create and freeze a run")
    new_run.add_arguments(new_parser)
    ping_parser = subparsers.add_parser("ping", help="one live DeepSeek call")
    ping.add_arguments(ping_parser)
    run_parser = subparsers.add_parser("run-day", help="run one simulated day")
    run_day.add_arguments(run_parser)
    replay_parser = subparsers.add_parser(
        "replay-day", help="replay a day from its log and compare bytes")
    replay_day.add_arguments(replay_parser)
    run_days_parser = subparsers.add_parser(
        "run-days", help="run consecutive days and probe checkpoints")
    run_days.add_arguments(run_days_parser)
    fork_parser = subparsers.add_parser(
        "fork", help="start a fork from a parent's saved day")
    fork.add_arguments(fork_parser)
    add_letter_parser = subparsers.add_parser(
        "add-letter", help="freeze the day-20 letter into a paused run")
    add_letter.add_arguments(add_letter_parser)
    cycle_parser = subparsers.add_parser(
        "cycle", help="run one shared week, fork split, measures and report")
    cycle.add_arguments(cycle_parser)
    scan_parser = subparsers.add_parser(
        "scan", help="scan a fork's requests for I12 and I13 hits")
    scan.add_arguments(scan_parser)
    probe_parser = subparsers.add_parser(
        "probe", help="ask a deep copy of a fork one probe")
    probe.add_arguments(probe_parser)
    measure_parser = subparsers.add_parser(
        "measure", help="write the run's measure/ folder")
    measure.add_arguments(measure_parser)
    ideas_parser = subparsers.add_parser(
        "ideas", help="harvest, filter, lens, baseline and blind sheet")
    ideas.add_arguments(ideas_parser)
    calibrate_parser = subparsers.add_parser(
        "calibrate-near", help="score judge.near on the calibration fixture")
    calibrate_near.add_arguments(calibrate_parser)
    build_parser = subparsers.add_parser(
        "build-src", help="rebuild world_src from the design files")
    build_src.add_arguments(build_parser)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "new-run":
        return new_run.command(args)
    if args.command == "ping":
        return ping.command(args)
    if args.command == "run-day":
        return run_day.command(args)
    if args.command == "replay-day":
        return replay_day.command(args)
    if args.command == "run-days":
        return run_days.command(args)
    if args.command == "fork":
        return fork.command(args)
    if args.command == "add-letter":
        return add_letter.command(args)
    if args.command == "cycle":
        return cycle.command(args)
    if args.command == "scan":
        return scan.command(args)
    if args.command == "probe":
        return probe.command(args)
    if args.command == "measure":
        return measure.command(args)
    if args.command == "ideas":
        return ideas.command(args)
    if args.command == "calibrate-near":
        return calibrate_near.command(args)
    if args.command == "build-src":
        return build_src.command(args)
    parser.error(f"unknown command: {args.command}")
    return 2


if __name__ == "__main__":
    sys.exit(main())
