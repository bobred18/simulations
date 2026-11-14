"""The run-wide town-fact store (contracts 2.1, 3.12, 7.6; invariants I3, I5).

``facts.sqlite`` lives at the root of a run, beside ``run.json``, so every
fork reads one store.  A fact is keyed by ``(entity, attribute)``: the key is
the whole concurrency control.  :func:`town_fact` first reads the row; on a
miss it calls ``world.fact``, then writes the row with

    BEGIN IMMEDIATE
    INSERT OR IGNORE INTO facts ...
    SELECT ...
    COMMIT

inside a single 10-second busy timeout.  That is the "O_EXCL" of the core
review: the unique key plus ``INSERT OR IGNORE`` inside one immediate
transaction means exactly one fork can win the first write, a loser uses the
stored row, and two forks always return the same text.  The returned text is
always the stored row's, never the losing model answer.

Replay is read-only.  A logged ``fact`` entry must name a row that exists; no
row is inserted and a missing row raises.  The ``world.fact`` model call itself
is answered from the day log by the replay backend like every other call.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
from pathlib import Path
from typing import Any, Iterable, Mapping

DB_NAME = "facts.sqlite"
BUSY_TIMEOUT_MS = 10_000
MAX_WORDS = 40

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS facts (
    fact_id TEXT PRIMARY KEY,
    entity TEXT NOT NULL,
    attribute TEXT NOT NULL,
    text TEXT NOT NULL,
    source TEXT NOT NULL,
    created_fork TEXT NOT NULL,
    created_day INTEGER NOT NULL,
    status TEXT NOT NULL,
    UNIQUE(entity, attribute)
)
"""


class FactError(ValueError):
    """The fact store or a fact call is unusable."""


class FactMissing(FactError):
    """A fact row is missing where the log says it must exist."""


def fact_id(entity: str, attribute: str) -> str:
    """The same id in every fork (contracts 7.6)."""
    digest = hashlib.sha256(f"{entity}|{attribute}".encode("utf-8")).hexdigest()
    return "f_" + digest[:12]


def store_path(run_dir: str | Path) -> Path:
    return Path(run_dir) / DB_NAME


def _connect(path: Path) -> sqlite3.Connection:
    connection = sqlite3.connect(str(path), timeout=BUSY_TIMEOUT_MS / 1000.0,
                                 isolation_level=None)
    connection.row_factory = sqlite3.Row
    connection.execute(f"PRAGMA busy_timeout = {BUSY_TIMEOUT_MS}")
    return connection


def _open_read_only(path: Path) -> sqlite3.Connection:
    connection = sqlite3.connect(
        f"file:{path.as_posix()}?mode=ro", uri=True,
        timeout=BUSY_TIMEOUT_MS / 1000.0, isolation_level=None)
    connection.row_factory = sqlite3.Row
    connection.execute(f"PRAGMA busy_timeout = {BUSY_TIMEOUT_MS}")
    return connection


def create_store(path: str | Path) -> Path:
    """Create ``facts.sqlite`` with its table if it is not there yet."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    connection = _connect(target)
    try:
        connection.execute(SCHEMA_SQL)
    finally:
        connection.close()
    return target


def _as_row(row: sqlite3.Row | None) -> dict[str, Any] | None:
    if row is None:
        return None
    return {
        "fact_id": row["fact_id"],
        "entity": row["entity"],
        "attribute": row["attribute"],
        "text": row["text"],
        "source": row["source"],
        "created_fork": row["created_fork"],
        "created_day": int(row["created_day"]),
        "status": row["status"],
    }


class FactStore:
    """One connection to the run's fact store."""

    def __init__(self, path: str | Path, *, read_only: bool = False,
                 create: bool = True):
        self.path = Path(path)
        self.read_only = bool(read_only)
        if self.read_only:
            if not self.path.is_file():
                raise FactMissing(f"no fact store at {self.path}")
            self.connection = _open_read_only(self.path)
        else:
            if create:
                create_store(self.path)
            self.connection = _connect(self.path)

    def close(self) -> None:
        self.connection.close()

    def __enter__(self) -> "FactStore":
        return self

    def __exit__(self, *_exc: Any) -> None:
        self.close()

    def get(self, entity: str, attribute: str) -> dict[str, Any] | None:
        row = self.connection.execute(
            "SELECT * FROM facts WHERE entity = ? AND attribute = ?",
            (entity, attribute)).fetchone()
        return _as_row(row)

    def facts_for(self, entity: str) -> list[dict[str, Any]]:
        """Every stored fact on one entity, oldest first, deterministic."""
        rows = self.connection.execute(
            "SELECT * FROM facts WHERE entity = ? "
            "ORDER BY created_day, fact_id", (entity,)).fetchall()
        return [_as_row(row) for row in rows if row is not None]

    def insert_if_absent(self, *, entity: str, attribute: str, text: str,
                         source: str, fork: str, day: int) -> tuple[dict[str, Any], bool]:
        """The atomic first write; return the stored row and whether we won."""
        new_id = fact_id(entity, attribute)
        self.connection.execute("BEGIN IMMEDIATE")
        try:
            cursor = self.connection.execute(
                "INSERT OR IGNORE INTO facts "
                "(fact_id, entity, attribute, text, source, created_fork, "
                " created_day, status) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (new_id, entity, attribute, text, source, fork, int(day),
                 "kept"))
            created = cursor.rowcount == 1
            row = self.connection.execute(
                "SELECT * FROM facts WHERE entity = ? AND attribute = ?",
                (entity, attribute)).fetchone()
            self.connection.execute("COMMIT")
        except Exception:
            self.connection.execute("ROLLBACK")
            raise
        stored = _as_row(row)
        if stored is None:
            raise FactError(
                f"fact write lost but no row for ({entity!r}, {attribute!r})")
        return stored, created


# ---------------------------------------------------------------------------
# The world.fact call.
# ---------------------------------------------------------------------------

class FactContext:
    """Everything :func:`town_fact` reads; the caller supplies the log sink."""

    def __init__(self, *, run_dir: str | Path, world: Any, port: Any,
                 log: Any, fork_id: str, day: int, beat: str = "world",
                 step: int = 0, call_step: int | None = None):
        self.run_dir = Path(run_dir)
        self.world = world
        self.port = port
        self.log = log
        self.fork_id = fork_id
        self.day = int(day)
        self.beat = beat
        self.step = int(step)
        self.call_step = 1000 + self.step if call_step is None else int(call_step)

    @property
    def replay(self) -> bool:
        backend = getattr(self.port, "backend", None)
        return getattr(backend, "mode", "") == "replay"


def _index_card(world: Any, entity: str) -> str:
    entry = (getattr(world, "index", {}) or {}).get(entity)
    if isinstance(entry, dict):
        return str(entry.get("card", ""))
    return ""


def _first_line_40(text: str) -> str:
    first = str(text or "").splitlines()[0] if str(text or "").splitlines() else ""
    return " ".join(first.split()[:MAX_WORDS])


def _stored_text(rows: Iterable[Mapping[str, Any]]) -> str:
    return "\n".join(str(row["text"]) for row in rows)


def _log_fact(ctx: FactContext, entity: str, attribute: str, row_id: str,
              created: bool) -> None:
    ctx.log.write(ctx.day, ctx.beat, ctx.step, "fact", {
        "entity": entity,
        "attribute": attribute,
        "fact_id": row_id,
        "created": bool(created),
    })


def town_fact(ctx: FactContext, entity: str, attribute: str,
              question: str) -> dict[str, Any]:
    """Read or make one town fact and log the entry (contracts 7.6)."""
    if not isinstance(entity, str) or not entity:
        raise FactError("entity must be a non-empty string")
    if not isinstance(attribute, str) or not attribute:
        raise FactError("attribute must be a non-empty string")
    if not entity.startswith("new:") and entity not in (
            getattr(ctx.world, "index", {}) or {}):
        raise FactError(f"unknown town-index entity: {entity!r}")
    path = store_path(ctx.run_dir)
    replay = ctx.replay
    call_id = (f"{ctx.fork_id}/{ctx.day:02d}/{ctx.beat}/"
               f"{ctx.call_step}/0")
    with FactStore(path, read_only=replay, create=not replay) as store:
        row = store.get(entity, attribute)
        if row is not None:
            if replay:
                # The original run may have made the world.fact call (it
                # created the row, or lost the first-write race). Its prompt
                # read the store, which may hold more rows now, so the request
                # cannot be rebuilt: mark the recorded call as used instead,
                # which keeps replay-day's request-hash list equal.
                consume = getattr(getattr(ctx.port, "backend", None),
                                  "consume_recorded", None)
                if callable(consume):
                    consume(call_id)
            _log_fact(ctx, entity, attribute, row["fact_id"], False)
            return row
        if replay:
            raise FactMissing(
                f"no stored fact for ({entity!r}, {attribute!r}) during replay")
        stored = store.facts_for(entity)
        messages = ctx.world.render_prompt("world.fact", {
            "question": str(question),
            "index_card": _index_card(ctx.world, entity),
            "stored_facts": _stored_text(stored),
        })
        answer = ctx.port.complete(call_id, "world.fact", messages)
        text = _first_line_40(answer)
        if not text:
            raise FactError("world.fact returned no text")
        row, created = store.insert_if_absent(
            entity=entity, attribute=attribute, text=text, source="invented",
            fork=ctx.fork_id, day=ctx.day)
        _log_fact(ctx, entity, attribute, row["fact_id"], created)
        return row


def verify_entries(run_dir: str | Path,
                   entries: Iterable[Mapping[str, Any]]) -> None:
    """Check every logged ``fact`` entry against the store (replay, 7.6)."""
    path = store_path(run_dir)
    wanted = [
        entry for entry in entries
        if entry.get("kind") == "fact"
    ]
    if not wanted:
        return
    if not path.is_file():
        raise FactMissing(f"no fact store at {path}")
    with FactStore(path, read_only=True) as store:
        for entry in wanted:
            payload = entry.get("payload") or {}
            entity = payload.get("entity")
            attribute = payload.get("attribute")
            row = store.get(entity, attribute) if isinstance(
                entity, str) and isinstance(attribute, str) else None
            if row is None:
                raise FactMissing(
                    f"logged fact ({entity!r}, {attribute!r}) has no row")
            if row["fact_id"] != payload.get("fact_id"):
                raise FactMissing(
                    f"logged fact {payload.get('fact_id')!r} but the store "
                    f"holds {row['fact_id']!r}")


def read_entries(path: str | Path) -> list[dict[str, Any]]:
    """Read a JSONL log; a small helper for callers and tests."""
    entries: list[dict[str, Any]] = []
    with Path(path).open("r", encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                entries.append(json.loads(line))
    return entries


__all__ = [
    "BUSY_TIMEOUT_MS",
    "DB_NAME",
    "FactContext",
    "FactError",
    "FactMissing",
    "FactStore",
    "MAX_WORDS",
    "SCHEMA_SQL",
    "create_store",
    "fact_id",
    "read_entries",
    "store_path",
    "town_fact",
    "verify_entries",
]
