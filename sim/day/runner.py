"""The day runner and its replay (contracts 2.4, 4.2, I1, I2, I6)."""

from __future__ import annotations

import copy
from pathlib import Path
from typing import Any

from sim.core import canon, config as config_module, log as log_module, run, schema
from sim.core.ops import StateRecorder
from sim.day import beats
from sim.model.meter import CostMeter
from sim.model.port import ModelPort
from sim.model.replay import ReplayBackend
from sim.night.night import run_night
from sim.world.plan import plan_day


class DrawMismatch(ValueError):
    """A replayed harness draw differs from the one recorded in the day log."""

    def __init__(self, index: int, replayed: Any, recorded: Any):
        self.index = index
        self.replayed = replayed
        self.recorded = recorded
        super().__init__(
            f"draw #{index} differs from the day log: "
            f"replayed {replayed!r}, recorded {recorded!r}"
        )


def _abort_partial_log(path: Path) -> Path | None:
    """Rename a non-empty day log to day-NN.aborted-K.jsonl (core review B1).

    A day that stopped part-way leaves a log that cannot be replayed; the
    re-run starts a fresh log and replay never reads the aborted one.
    """
    if not path.exists() or not path.stat().st_size:
        return None
    day_part = path.name.split(".", 1)[0]  # "day-02"
    number = 0
    while True:
        candidate = path.with_name(f"{day_part}.aborted-{number}.jsonl")
        if not candidate.exists():
            break
        number += 1
    path.rename(candidate)
    return candidate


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


def _check_prev(run_dir: Path, fork_id: str, day: int, world: Any = None
                ) -> tuple[dict[str, Any], Any, dict[str, Any]]:
    if day < 1:
        raise ValueError("day must be at least 1")
    fork_path = run.fork_dir(run_dir, fork_id)
    prev = run.read_snapshot(fork_path, day - 1)
    if int(prev.get("day", -1)) != day - 1:
        raise ValueError(
            f"snapshot day-{day - 1:02d} holds day {prev.get('day')!r}, "
            f"not {day - 1}"
        )
    # The static identity bundle may never change inside a run (I10, core
    # review m1).  Recompute it from the frozen world and compare.
    if world is None:
        from sim.world.world import World

        world = World.load(run_dir)
    from sim.world.world import identity_bundle_hash

    expected_identity = identity_bundle_hash(world)
    stored_identity = (prev.get("person") or {}).get("identity_hash")
    if stored_identity != expected_identity:
        raise ValueError(
            f"fork {fork_id} day {day - 1}: person.identity_hash does not "
            "match the identity bundle"
        )
    fork_record = run.read_fork(fork_path)
    # Recompute the versions from the current code and the frozen world; the
    # record's own copy is not evidence that nothing changed (core review M1).
    current = run.Versions(
        harness_version=run.harness_version(),
        prompts_hash=run.prompts_hash(run_dir / "world"),
        world_hash=run.world_hash(run_dir / "world"),
        config_hash=config_module.load_run_config(run_dir)[1],
    )
    record = run.read_run(run_dir)
    run.check_versions(record["versions"], prev["versions"])
    run.check_versions(current, prev["versions"])

    # fork.json is outside the version hashes; after the fork's first snapshot
    # the stored settings are the record of what this fork is (core review m4).
    stored = prev.get("fork_settings") or {}
    if prev.get("fork_id") == fork_id and stored:
        changed = [
            field for field in ("diet", "salt", "twin_of")
            if stored.get(field) != fork_record.get(field)
        ]
        if changed:
            raise ValueError(
                f"fork {fork_id}: {', '.join(changed)} differ from the "
                "fork's first snapshot"
            )
    return prev, fork_path, fork_record


def _web_cache(root: Path, world: Any, port: Any, replay: bool) -> Any:
    """The run mode's web cache (B5b): fake shelf, live web, or NoNetwork."""
    from sim.room.cache import WebCache
    from sim.room.fetch import LiveFetcher, NoNetwork
    from sim.room.search import ShelfFetcher, ShelfSearch, WikipediaSearch

    config = world.config
    mode = getattr(getattr(port, "backend", None), "mode", "")
    if replay or mode == "replay":
        return WebCache(root, NoNetwork(), NoNetwork(), live=False,
                        config=config)
    if mode == "fake":
        return WebCache(
            root,
            ShelfSearch(getattr(world, "shelf", []) or [], config),
            ShelfFetcher(getattr(world, "shelf", []) or [], config),
            live=True, config=config)
    fetcher = LiveFetcher(config=config)
    return WebCache(root, WikipediaSearch(fetcher, config), fetcher,
                    live=True, config=config)


def run_day(run_dir: str | Path, fork_id: str, day: int, port: Any, world: Any,
            log: Any = None, *, replay: bool = False, cache: Any = None) -> Any:
    """Run one day from the day-1 snapshot and write the day snapshot."""
    root = Path(run_dir)
    prev, fork_path, fork_record = _check_prev(root, fork_id, day, world)
    state = copy.deepcopy(prev)
    if log is None:
        path = run.day_log_path(fork_path, day)
        _abort_partial_log(path)
        log = log_module.LogWriter(path)
    bind = getattr(port, "bind_writer", None)
    if bind is not None and not replay:
        bind(log)
    recorder = StateRecorder(state, log, day=day, beat="day", step=0)
    if state.get("fork_id") != fork_id:
        recorder.set("/fork_id", fork_id, "dated:fork_start")
    recorder.set_if_changed("/fork_settings", {
        "diet": fork_record.get("diet", "S"),
        "salt": str(fork_record.get("salt", "")),
        "twin_of": fork_record.get("twin_of"),
    }, "dated:fork_start")
    recorder.set("/day", day, "dated:day_start")
    recorder.set("/date", world.date(day), "dated:day_start")
    recorder.set("/person/body/hours_driven", 0.0, "dated:day_start")
    flags = (state.get("person") or {}).get("flags") or {}
    due_day = flags.get("looper_due_day")
    if (isinstance(due_day, int) and not isinstance(due_day, bool)
            and due_day == day and not flags.get("looper_bought")):
        # The ordered looper reaches the post on its day (P13).
        recorder.set("/person/flags/looper_bought", True,
                     "formula:post_arrival")
    valence_start = float(state["person"]["mood"]["valence"])

    plan = plan_day(state, day, world, log, write_plan=not replay)
    for item in plan.get("dated", []):
        if item.get("source") == "money":
            recorder.add("/person/money/deposit", int(item["amount"]),
                         "dated:money", lo=0)

    if cache is None:
        cache = _web_cache(root, world, port, replay)
    day_run = beats.run_beats(state, world, plan, log, port, day, fork_id,
                              valence_start, cache=cache)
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

    def consume_recorded(self, call_id: str) -> bool:
        if not super().consume_recorded(call_id):
            return False
        recorded = self.by_call_id[call_id]["payload"].get("request_hash")
        self.hashes.append([call_id, recorded])
        return True


def _draw_signatures(entries: Any) -> list[tuple[Any, Any, Any]]:
    """The (scope, key, u) triples; u is compared as written (4 decimals)."""
    result: list[tuple[Any, Any, Any]] = []
    for entry in entries:
        if entry.get("kind") != "draw":
            continue
        payload = entry["payload"]
        u = payload.get("u")
        if isinstance(u, float):
            u = round(u, canon.FLOAT_DIGITS)
        result.append((payload.get("scope"), payload.get("key"), u))
    return result


def _check_draws(replayed: list[tuple[Any, Any, Any]],
                 recorded: list[tuple[Any, Any, Any]]) -> None:
    """Raise on the first draw that replay did not reproduce (core review m8)."""
    for index in range(max(len(replayed), len(recorded))):
        first = replayed[index] if index < len(replayed) else None
        second = recorded[index] if index < len(recorded) else None
        if first != second:
            raise DrawMismatch(index, first, second)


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
    stored_entries = log_module.read_log(log_path)
    _check_draws(_draw_signatures(sink.entries),
                 _draw_signatures(stored_entries))
    # Every recorded fact entry must name a row in the run-wide store; replay
    # writes no row (contracts 7.6, I3).
    from sim.world import facts as facts_module

    facts_module.verify_entries(root, stored_entries)
    return canon.dumps(state), backend.hashes


__all__ = ["DrawMismatch", "MemoryLogWriter", "replay_day", "run_day"]
