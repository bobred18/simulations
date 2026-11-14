"""One live DeepSeek ping, logged to forks/S/day-00.log.jsonl."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from sim.core import config as config_module
from sim.core import log as log_module
from sim.core import run
from sim.model.deepseek import LiveBackend
from sim.model.meter import CostMeter
from sim.model.port import ModelPort

PING_CALL_ID = "S/00/ping/0/0"
PING_MESSAGES = [{"role": "user", "content": "Reply with the single word: ready"}]


def add_arguments(parser: Any) -> None:
    parser.add_argument("--run", required=True, help="run directory created by new-run")


def command(args: Any) -> int:
    run_dir = Path(args.run)
    run_record = run.read_run(run_dir)
    config, _ = config_module.load_run_config(run_dir)
    meter = CostMeter(float(run_record["budget_usd"]),
                      spent_nusd=int(run_record.get("cost_nusd", 0)))
    port = ModelPort(
        config=config,
        backend=LiveBackend(config),
        meter=meter,
        run_dir=run_dir,
    )
    try:
        reply = port.complete(PING_CALL_ID, "ping", PING_MESSAGES)
    except Exception as exc:  # no key is ever included in this message
        print(f"ping failed: {type(exc).__name__}: {exc}")
        return 1

    log_path = run.day_log_path(run.fork_dir(run_dir, "S"), 0)
    entries = log_module.read_log(log_path)
    call = next(
        (
            entry for entry in entries
            if entry["kind"] == "model_call"
            and entry["payload"].get("call_id") == PING_CALL_ID
        ),
        None,
    )
    if call is None:
        print("ping failed: no model_call entry was recorded")
        return 1
    payload = call["payload"]
    usage = payload["usage"]
    print(reply)
    print(
        f"tokens: in={usage['in']} out={usage['out']} "
        f"cache_hit={usage['cache_hit']}"
    )
    print(f"cost_usd: {payload['cost_nusd'] / 1e9:.9f} ({payload['cost_nusd']} nano-USD)")
    return 0


__all__ = ["PING_CALL_ID", "PING_MESSAGES", "add_arguments", "command"]
