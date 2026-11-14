"""Run consecutive days of one fork and probe its checkpoints."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from sim.core import config as config_module
from sim.core import run
from sim.model.meter import BudgetExceeded
from sim.world.world import World

from sim.cycle import days as days_module
from sim.cycle.model import build_backend, build_port


def add_arguments(parser: Any) -> None:
    parser.add_argument("--run", required=True, help="run directory")
    parser.add_argument("--fork", required=True, help="fork id")
    parser.add_argument("--from", required=True, type=int, dest="from_day",
                        help="first day (inclusive)")
    parser.add_argument("--to", required=True, type=int, dest="to_day",
                        help="last day (inclusive)")
    parser.add_argument("--fake", action="store_true",
                        help="use the deterministic fake, no network")
    parser.add_argument("--priced-fake", action="store_true",
                        dest="priced_fake", help="test-only: price the fake")


def command(args: Any) -> int:
    run_dir = Path(args.run)
    try:
        world = World.load(run_dir)
        record = run.read_run(run_dir)
    except (OSError, ValueError, KeyError) as exc:
        print(f"run-days: {exc}")
        return 2
    days = int(record.get("days", run.DAYS))
    if args.from_day < 1 or args.to_day > days or args.to_day < args.from_day:
        print(f"run-days: need 1 <= from <= to <= {days}")
        return 2
    try:
        run.check_later_world(run_dir)
    except (OSError, ValueError) as exc:
        print(f"run-days: {exc}")
        return 1
    if record.get("status") == "paused_for_letter":
        print("run-days: the run is paused for the day-20 letter")
        return 1
    config, _ = config_module.load_run_config(run_dir)
    backend = build_backend(config, bool(args.fake),
                            bool(getattr(args, "priced_fake", False)))
    port = build_port(run_dir, record, config, backend)
    try:
        written = days_module.run_sequence(
            run_dir, args.fork, args.from_day, args.to_day, port, world)
        checked = days_module.probe_checkpoints(
            run_dir, args.fork, args.to_day, port, emit=print)
    except BudgetExceeded as exc:
        print(f"run-days: budget stopped before the next complete day: {exc}")
        return 3
    except (OSError, ValueError, KeyError, RuntimeError) as exc:
        print(f"run-days: {type(exc).__name__}: {exc}")
        return 1
    calls = getattr(backend, "call_count", None)
    suffix = f", {calls} fake calls" if calls is not None else ""
    print(f"run-days {args.fork} {args.from_day}..{args.to_day}: "
          f"{len(written)} day(s), {len(checked)} probe(s){suffix}")
    return 0


__all__ = ["add_arguments", "command"]
