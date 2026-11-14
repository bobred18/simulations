"""Replay one day from its recorded log and compare the snapshot bytes."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from sim.core import log as log_module, run
from sim.day.runner import replay_day
from sim.model.replay import ReplayMismatch, ReplayMissing
from sim.world.world import World


def add_arguments(parser: Any) -> None:
    parser.add_argument("--run", required=True, help="run directory")
    parser.add_argument("--fork", default="S", help="fork id (default S)")
    parser.add_argument("--day", required=True, type=int, help="day number")


def _first_difference(first: bytes, second: bytes) -> str:
    limit = min(len(first), len(second))
    for index in range(limit):
        if first[index] != second[index]:
            start = max(0, index - 40)
            end = min(limit, index + 40)
            return (
                f"first difference at byte {index}\n"
                f"  replayed: {first[start:end]!r}\n"
                f"  stored:   {second[start:end]!r}"
            )
    if len(first) != len(second):
        return f"lengths differ: replayed {len(first)} bytes, stored {len(second)}"
    return "no difference"


def command(args: Any) -> int:
    run_dir = Path(args.run)
    try:
        world = World.load(run_dir)
        expected_bytes, hashes = replay_day(run_dir, args.fork, args.day, world)
    except (ReplayMismatch, ReplayMissing) as exc:
        print(f"replay-day: {exc}")
        return 1
    except (OSError, ValueError, KeyError, RuntimeError) as exc:
        print(f"replay-day: {type(exc).__name__}: {exc}")
        return 1
    path = run.snapshot_path(run.fork_dir(run_dir, args.fork), args.day)
    stored = path.read_bytes()
    log_path = run.day_log_path(run.fork_dir(run_dir, args.fork), args.day)
    recorded = [
        [entry["payload"]["call_id"], entry["payload"]["request_hash"]]
        for entry in log_module.read_log(log_path)
        if entry["kind"] == "model_call"
    ]
    if hashes != recorded:
        print("request hashes differ from the stored day log")
        return 1
    if expected_bytes != stored:
        print(_first_difference(expected_bytes, stored))
        return 1
    print("OK")
    return 0


__all__ = ["add_arguments", "command"]
