"""Storage, resume and the ideas-side model caller (decision 9, decision 2).

Every stage unit has one file under ``ideas/cycle-NN/``.  A unit whose file is
there is read and never redone, so a run stopped by the budget resumes where it
stopped.  Model calls use a second ``ModelPort`` on the same backend and meter,
bound to a log outside the fork's day logs, with call ids that start
``ideas/``.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Iterable, Mapping, Sequence

from sim.core import canon, fsutil
from sim.core.log import LogWriter
from sim.day.parse import REASK_HARNESS, append_reask
from sim.model.port import ModelPort


class IdeasError(RuntimeError):
    """The idea pipeline cannot run with the files a run has."""


def sanitise(value: str) -> str:
    """A file-name-safe form of a fork or spark id."""
    return re.sub(r"[^A-Za-z0-9_.:-]", "-", str(value))


def cycle_dir(run_root: str | Path, cycle: int) -> Path:
    return Path(run_root) / "ideas" / f"cycle-{int(cycle):02d}"


def harvest_path(run_root: str | Path, cycle: int, fork: str, week: int) -> Path:
    return cycle_dir(run_root, cycle) / "harvest" / f"{sanitise(fork)}-w{int(week):02d}.jsonl"


def filter_path(run_root: str | Path, cycle: int, spark_id: str) -> Path:
    return cycle_dir(run_root, cycle) / "filter" / f"{sanitise(spark_id)}.json"


def lens_path(run_root: str | Path, cycle: int, spark_id: str) -> Path:
    return cycle_dir(run_root, cycle) / "lens" / f"{sanitise(spark_id)}.json"


def baseline_path(run_root: str | Path, cycle: int) -> Path:
    return cycle_dir(run_root, cycle) / "baseline.jsonl"


def sparks_path(run_root: str | Path, cycle: int) -> Path:
    return cycle_dir(run_root, cycle) / "sparks.jsonl"


def calls_path(run_root: str | Path, cycle: int) -> Path:
    return cycle_dir(run_root, cycle) / "calls.log.jsonl"


def sheet_path(run_root: str | Path, cycle: int) -> Path:
    return cycle_dir(run_root, cycle) / "sheet.json"


def report_dir(run_root: str | Path, cycle: int) -> Path:
    return Path(run_root) / "report" / f"cycle-{int(cycle):02d}"


# ---------------------------------------------------------------------------
# JSON / JSONL units.
# ---------------------------------------------------------------------------

def read_json(path: Path) -> Any:
    return fsutil.read_json(path)


def write_json(path: Path, obj: Any) -> None:
    fsutil.write_json_atomic(path, obj)


def read_unit(path: Path) -> dict[str, Any] | None:
    """Read a JSONL unit: a meta line first, then the rows.

    A missing file is ``None``; an existing empty file is a unit with no meta
    and no rows (a zero-spark harvest).  Lines without ``_unit`` are rows.
    """
    if not path.is_file():
        return None
    meta: dict[str, Any] = {}
    rows: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            if not line.strip():
                continue
            item = json.loads(line)
            if isinstance(item, dict) and item.get("_unit"):
                meta = dict(item)
            else:
                rows.append(item)
    return {"meta": meta, "rows": rows}


def write_unit(path: Path, meta: Mapping[str, Any], rows: Iterable[Mapping[str, Any]]) -> None:
    prefix = dict(meta)
    prefix["_unit"] = True
    data = b"".join(
        canon.dumps(row)
        for row in [prefix, *[dict(row) for row in rows]]
    )
    fsutil.write_bytes_atomic(path, data)


def read_sparks(run_root: str | Path, cycle: int) -> list[dict[str, Any]]:
    path = sparks_path(run_root, cycle)
    if not path.is_file():
        return []
    rows = read_unit(path)
    return list(rows["rows"]) if rows else []


def write_sparks(run_root: str | Path, cycle: int,
                 sparks: Sequence[Mapping[str, Any]]) -> None:
    data = b"".join(canon.dumps(dict(spark)) for spark in sparks)
    fsutil.write_bytes_atomic(sparks_path(run_root, cycle), data)


def spark_index(sparks: Sequence[Mapping[str, Any]]) -> dict[str, dict[str, Any]]:
    return {str(spark.get("id", "")): dict(spark) for spark in sparks}


def merge_sparks(existing: Sequence[Mapping[str, Any]],
                 incoming: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Merge rows by id, keeping the row already known (the further stage)."""
    merged = {str(spark.get("id", "")): dict(spark) for spark in existing}
    order: list[str] = [str(spark.get("id", "")) for spark in existing]
    for spark in incoming:
        spark_id = str(spark.get("id", ""))
        if spark_id in merged:
            continue
        merged[spark_id] = dict(spark)
        order.append(spark_id)
    return [merged[spark_id] for spark_id in order]


def update_spark(sparks: list[dict[str, Any]], spark_id: str,
                 **fields: Any) -> dict[str, Any]:
    for spark in sparks:
        if str(spark.get("id", "")) == spark_id:
            spark.update(fields)
            return spark
    raise IdeasError(f"no spark {spark_id!r} in the cycle store")


# ---------------------------------------------------------------------------
# The model caller.
# ---------------------------------------------------------------------------

@dataclass
class IdeasCaller:
    """Ask one ideas-side purpose, with the life's single re-ask, into one log."""

    port: ModelPort
    log: LogWriter
    day: int
    beat: str
    step: int = 0

    def ask(self, purpose: str, messages: list[dict[str, str]],
            parser: Callable[[str], dict[str, Any]],
            reask: str = REASK_HARNESS) -> dict[str, Any]:
        last: dict[str, Any] = {"ok": False, "text": ""}
        step = self.step
        self.step += 1
        for attempt in (0, 1):
            call_id = f"ideas/{self.day:02d}/{self.beat}/{step}/{attempt}"
            text = self.port.complete(call_id, purpose, messages)
            try:
                parsed = parser(text)
            except Exception as exc:  # a parser must never kill the stage
                parsed = {"ok": False, "detail": f"{type(exc).__name__}: {exc}"}
            last = dict(parsed)
            last["text"] = text
            last["call_id"] = call_id
            self.log.write(self.day, self.beat, step, "parse", {
                "call_id": call_id,
                "purpose": purpose,
                "attempt": attempt,
                "ok": bool(last.get("ok")),
                "detail": str(last.get("detail", "")),
            })
            if last.get("ok"):
                return last
            if attempt == 0:
                messages = append_reask(messages, reask)
        return last


def make_caller(port: ModelPort, log: LogWriter, day: int,
                beat: str) -> IdeasCaller:
    return IdeasCaller(port=port, log=log, day=int(day), beat=sanitise(beat))


def bind_port(port: ModelPort, log: LogWriter) -> ModelPort:
    """A second port on the same backend and meter, bound to the ideas log."""
    bound = ModelPort(port.config, port.backend, meter=port.meter,
                      run_dir=port.run_dir)
    bound.bind_writer(log)
    return bound


def ask_plain(caller: IdeasCaller, purpose: str,
              messages: list[dict[str, str]]) -> str:
    """One call with no parser; the caller's re-ask is not used."""
    call_id = f"ideas/{caller.day:02d}/{caller.beat}/{caller.step}/0"
    caller.step += 1
    return caller.port.complete(call_id, purpose, messages)


def note(log: LogWriter | None, day: int, beat: str, step: int,
         payload: Mapping[str, Any]) -> None:
    if log is not None:
        log.write(int(day), sanitise(beat), int(step), "note", dict(payload))


def open_log(run_root: str | Path, cycle: int) -> LogWriter:
    directory = cycle_dir(run_root, cycle)
    directory.mkdir(parents=True, exist_ok=True)
    return LogWriter(calls_path(run_root, cycle))


def write_jsonl_rows(path: Path, rows: Sequence[Mapping[str, Any]]) -> None:
    data = b"".join(canon.dumps(dict(row)) for row in rows)
    fsutil.write_bytes_atomic(path, data)


__all__ = [
    "IdeasCaller",
    "IdeasError",
    "ask_plain",
    "baseline_path",
    "bind_port",
    "calls_path",
    "cycle_dir",
    "filter_path",
    "harvest_path",
    "lens_path",
    "make_caller",
    "merge_sparks",
    "note",
    "open_log",
    "read_json",
    "read_sparks",
    "read_unit",
    "report_dir",
    "sanitise",
    "sheet_path",
    "spark_index",
    "sparks_path",
    "update_spark",
    "write_json",
    "write_jsonl_rows",
    "write_sparks",
    "write_unit",
]
