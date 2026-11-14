"""Run one simulated day with a live or fake model."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from sim.core import config as config_module
from sim.core import run
from sim.day.runner import run_day
from sim.model.fake import FakeBackend
from sim.model.fake_day import day_registry
from sim.model.meter import BudgetExceeded, CostMeter
from sim.model.port import ModelPort
from sim.world.world import World


def add_arguments(parser: Any) -> None:
    parser.add_argument("--run", required=True, help="run directory")
    parser.add_argument("--fork", default="S", help="fork id (default S)")
    parser.add_argument("--day", required=True, type=int, help="day number")
    parser.add_argument("--fake", action="store_true",
                        help="use the deterministic day fake, no network")


def command(args: Any) -> int:
    run_dir = Path(args.run)
    try:
        world = World.load(run_dir)
        run_record = run.read_run(run_dir)
    except (OSError, ValueError, KeyError) as exc:
        print(f"run-day: {exc}")
        return 2
    config, _ = config_module.load_run_config(run_dir)
    if args.day < 1 or args.day > int(run_record.get("days", run.DAYS)):
        print(f"run-day: day {args.day} is outside this run")
        return 2
    meter = CostMeter(float(run_record["budget_usd"]),
                      spent_nusd=int(run_record.get("cost_nusd", 0)))
    if args.fake:
        backend = FakeBackend(config, day_registry())
    else:
        from sim.model.deepseek import LiveBackend

        backend = LiveBackend(config)
    port = ModelPort(config, backend, meter=meter, run_dir=run_dir)
    try:
        state = run_day(run_dir, args.fork, args.day, port, world)
    except BudgetExceeded as exc:
        print(f"run-day: budget stopped the day before its snapshot: {exc}")
        return 3
    except (OSError, ValueError, KeyError, RuntimeError) as exc:
        print(f"run-day: {type(exc).__name__}: {exc}")
        return 1
    path = run.snapshot_path(run.fork_dir(run_dir, args.fork), args.day)
    calls = getattr(backend, "call_count", None)
    suffix = f" ({calls} fake calls)" if calls is not None else ""
    print(f"day {args.day}: wrote {path}{suffix}")
    return 0


__all__ = ["add_arguments", "command"]
