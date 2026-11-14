"""The ``calibrate-near`` command: score the judge.near fixture twice."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from sim.core import config as config_module
from sim.core import run
from sim.ideas.calibrate import run_calibration
from sim.model.fake import FakeBackend
from sim.model.fake_day import day_registry
from sim.model.meter import BudgetExceeded, CostMeter
from sim.model.port import ModelPort
from sim.world.world import World


def add_arguments(parser: Any) -> None:
    parser.add_argument("--run", required=True, help="run directory")
    parser.add_argument("--fake", action="store_true",
                        help="use the deterministic fake, no network")


def command(args: Any) -> int:
    run_dir = Path(args.run)
    try:
        world = World.load(run_dir)
        record = run.read_run(run_dir)
    except (OSError, ValueError, KeyError) as exc:
        print(f"calibrate-near: {exc}")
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
        result = run_calibration(run_dir, port, world=world, config=config)
    except BudgetExceeded as exc:
        print(f"calibrate-near: budget stopped the calibration: {exc}")
        return 3
    except (OSError, ValueError, KeyError, RuntimeError) as exc:
        print(f"calibrate-near: {type(exc).__name__}: {exc}")
        return 1
    verdict = "PASS" if result.get("passed") else "FAIL"
    print(
        f"calibrate-near: agreement {result['agreement']:.3f} "
        f"({result['agreements']}/{result['items']}), "
        f"flip {result['flip_share']:.3f} ({result['flips']}), {verdict} "
        f"-> {run_dir / 'ideas' / 'near_calibration.json'}"
    )
    return 0


__all__ = ["add_arguments", "command"]
