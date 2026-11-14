"""The ``ideas`` command: run the cycle's idea pipeline."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from sim.core import config as config_module
from sim.core import run
from sim.ideas.runner import run_cycle
from sim.model.fake import FakeBackend
from sim.model.fake_day import day_registry
from sim.model.meter import BudgetExceeded, CostMeter
from sim.model.port import ModelPort
from sim.world.world import World


def add_arguments(parser: Any) -> None:
    parser.add_argument("--run", required=True, help="run directory")
    parser.add_argument("--cycle", required=True, type=int, help="cycle number")
    parser.add_argument("--split", required=True, type=int,
                        help="last day of S's week; forks start at split+1")
    parser.add_argument("--fake", action="store_true",
                        help="use the deterministic fake, no network")


def command(args: Any) -> int:
    run_dir = Path(args.run)
    try:
        world = World.load(run_dir)
        record = run.read_run(run_dir)
    except (OSError, ValueError, KeyError) as exc:
        print(f"ideas: {exc}")
        return 2
    if args.cycle < 1:
        print("ideas: cycle must be 1 or more")
        return 2
    if args.split < 1 or args.split > int(record.get("days", run.DAYS)):
        print(f"ideas: split {args.split} is outside this run")
        return 2
    config, _ = config_module.load_run_config(run_dir)
    meter = CostMeter(float(record["budget_usd"]),
                      spent_nusd=int(record.get("cost_nusd", 0)))
    if args.fake:
        backend = FakeBackend(config, day_registry())
    else:
        from sim.model.deepseek import LiveBackend

        backend = LiveBackend(config)
    port = ModelPort(config, backend, meter=meter, run_dir=run_dir)
    try:
        summary = run_cycle(run_dir, args.cycle, args.split, port, world=world,
                            config=config)
    except BudgetExceeded as exc:
        print(f"ideas: budget stopped the cycle: {exc}")
        return 3
    except (OSError, ValueError, KeyError, RuntimeError) as exc:
        print(f"ideas: {type(exc).__name__}: {exc}")
        return 1
    print(
        f"ideas cycle {args.cycle}: {summary['sparks']} sparks "
        f"(shortest_path {summary['statuses'].get('shortest_path', 0)}, "
        f"survived {summary['statuses'].get('survived', 0)}, "
        f"lensed {summary['statuses'].get('lensed', 0)}), "
        f"baseline {summary['baseline_made']}/{summary['baseline_count']}, "
        f"sheet {summary['sheet_rows']} rows, "
        f"{meter.calls} new model calls"
    )
    return 0


__all__ = ["add_arguments", "command"]
