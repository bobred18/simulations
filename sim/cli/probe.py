"""Run one probe against a fork's deep-copied snapshot."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from sim.core import config as config_module
from sim.core import run
from sim.measure.probe import ProbeError, run_probe
from sim.model.fake import FakeBackend
from sim.model.fake_day import day_registry
from sim.model.meter import CostMeter
from sim.model.port import ModelPort
from sim.world.world import World


def add_arguments(parser: Any) -> None:
    parser.add_argument("--run", required=True, help="run directory")
    parser.add_argument("--fork", default="S", help="fork id (default S)")
    parser.add_argument("--day", required=True, type=int,
                        help="checkpoint day, 0 for the seed state")
    parser.add_argument("--fake", action="store_true",
                        help="use the deterministic fake, no network")


def command(args: Any) -> int:
    run_dir = Path(args.run)
    try:
        World.load(run_dir)
        record = run.read_run(run_dir)
    except (OSError, ValueError, KeyError) as exc:
        print(f"probe: {exc}")
        return 2
    if args.day < 0 or args.day > int(record.get("days", run.DAYS)):
        print(f"probe: day {args.day} is outside this run")
        return 2
    config, _ = config_module.load_run_config(run_dir)
    meter = CostMeter(float(record["budget_usd"]),
                      spent_nusd=int(record.get("cost_nusd", 0)))
    try:
        if args.fake:
            backend = FakeBackend(config, day_registry())
        else:
            from sim.model.deepseek import LiveBackend

            backend = LiveBackend(config)
        port = ModelPort(config, backend, meter=meter, run_dir=run_dir)
        result = run_probe(run_dir, args.fork, args.day, port)
    except ProbeError as exc:
        print(f"probe: {exc}")
        return 1
    except (OSError, ValueError, KeyError, RuntimeError) as exc:
        print(f"probe: {type(exc).__name__}: {exc}")
        return 1
    quiz = result["quiz"]
    question = result["questionnaire"]["score"]
    share = question.get("expected_side_share")
    share_text = f"{share:.3f}" if share is not None else "missing"
    print(
        f"probe {args.fork} day {args.day}: "
        f"{len(result['answers'])} answers, "
        f"expected-side {share_text}, "
        f"quiz kept {quiz.get('kept_share'):.3f} "
        f"({quiz['total']} items) -> {result['probe_dir']}"
    )
    return 0


__all__ = ["add_arguments", "command"]
