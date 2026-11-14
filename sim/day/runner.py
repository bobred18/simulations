"""The day runner and its replay (contracts 2.4, 4.2, I1, I2, I6)."""

from __future__ import annotations

import copy
from pathlib import Path
from typing import Any

from sim.core import canon, log as log_module, run, schema
from sim.core.ops import StateRecorder
from sim.day import beats
from sim.model.meter import CostMeter
from sim.model.port import ModelPort
from sim.model.replay import ReplayBackend
from sim.night.night import run_night
from sim.world.plan import plan_day


class MemoryLogWriter:
    """A LogWriter-shaped sink that keeps entries in memory only."""

    def __init__(self) -> None:
        self.entries: list[dict[str, Any]] = []
        self.path = None

    def write(self, day: int, beat: str, step: int, kind: str,
              payload: dict[str, Any]) -> dict[str, Any]:
        entry = {
            "seq": len(self.entries),
            "day": day,
            "beat": beat,
            "step": step,
            "kind": kind,
            "payload": copy.deepcopy(payload),
            "wall_time": "",
        }
        self.entries.append(entry)
        return entry


def _check_prev(run_dir: Path, fork_id: str, day: int) -> tuple[dict[str, Any], Any]:
    if day < 1:
        raise ValueError("day must be at least 1")
    fork_path = run.fork_dir(run_dir, fork_id)
    prev = run.read_snapshot(fork_path, day - 1)
    if int(prev.get("day", -1)) != day - 1:
        raise ValueError(
            f"snapshot day-{day - 1:02d} holds day {prev.get('day')!r}, "
            f"not {day - 1}"
        )
    record = run.read_run(run_dir)
    run.check_versions(record["versions"], prev["versions"])
    return prev, fork_path


def run_day(run_dir: str | Path, fork_id: str, day: int, port: Any, world: Any,
            log: Any = None, *, replay: bool = False) -> Any:
    """Run one day from the day-1 snapshot and write the day snapshot."""
    root = Path(run_dir)
    prev, fork_path = _check_prev(root, fork_id, day)
    state = copy.deepcopy(prev)
    if log is None:
        log = log_module.LogWriter(run.day_log_path(fork_path, day))
    bind = getattr(port, "bind_writer", None)
    if bind is not None and not replay:
        bind(log)
    recorder = StateRecorder(state, log, day=day, beat="day", step=0)
    if state.get("fork_id") != fork_id:
        recorder.set("/fork_id", fork_id, "dated:fork_start")
    recorder.set("/day", day, "dated:day_start")
    recorder.set("/date", world.date(day), "dated:day_start")
    recorder.set("/person/body/hours_driven", 0.0, "dated:day_start")
    valence_start = float(state["person"]["mood"]["valence"])

    plan = plan_day(state, day, world, log, write_plan=not replay)
    for item in plan.get("dated", []):
        if item.get("source") == "money":
            recorder.add("/person/money/deposit", int(item["amount"]),
                         "dated:money", lo=0)

    day_run = beats.run_beats(state, world, plan, log, port, day, fork_id,
                              valence_start)
    run_night(state, day, world, port, log, fork_id, day_run.texts,
              valence_start)

    errors = schema.validate("ForkState", state)
    if errors:
        raise ValueError("invalid ForkState after day: " + "; ".join(errors))
    if not replay:
        run.write_snapshot(fork_path, day, state)
    return state


class _RecordingReplay(ReplayBackend):
    def __init__(self, source: str | Path) -> None:
        super().__init__(source)
        self.hashes: list[list[str]] = []

    def complete(self, *, call_id: str, purpose: str, request: dict[str, Any],
                 request_hash: str, on_error: Any = None, **kwargs: Any) -> Any:
        self.hashes.append([call_id, request_hash])
        return super().complete(call_id=call_id, purpose=purpose,
                                request=request, request_hash=request_hash,
                                on_error=on_error, **kwargs)


def replay_day(run_dir: str | Path, fork_id: str, day: int,
               world: Any) -> tuple[bytes, list[list[str]]]:
    """Re-run a day from its log; return canonical bytes and request hashes."""
    root = Path(run_dir)
    log_path = run.day_log_path(run.fork_dir(root, fork_id), day)
    backend = _RecordingReplay(log_path)
    config = world.config
    port = ModelPort(config, backend, meter=CostMeter(float("inf")),
                     run_dir=root)
    sink = MemoryLogWriter()
    state = run_day(root, fork_id, day, port, world, log=sink, replay=True)
    return canon.dumps(state), backend.hashes


__all__ = ["MemoryLogWriter", "replay_day", "run_day"]
