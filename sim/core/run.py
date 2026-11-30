"""Run-directory layout, versions, atomic snapshots and the 3.11 records."""

from __future__ import annotations

import hashlib
import json
import os
import time
from pathlib import Path
from typing import Any, Callable

from sim.core import canon, fsutil

DAY1 = "2026-11-11"
DAYS = 28

EXPECTED_WORLD_FILES = (
    "cards.json",
    "deck.jsonl",
    "feelings.txt",
    "forbidden.txt",
    "index.json",
    "letters/day-06.md",
    "letters/day-20.md",
    "noise.txt",
    "projects.json",
    "prompts.json",
    "pupils.json",
    "radio.jsonl",
    "shelf.jsonl",
)

VERSION_FIELDS = (
    "harness_version",
    "prompts_hash",
    "world_hash",
    "config_hash",
)
ALL_VERSION_FIELDS = VERSION_FIELDS

# decisions-5 P9: the day-20 letter may be added after a run has started.  It
# is excluded from world_hash and recorded (with its sha256) in run.json.
ALLOWED_LATER_WORLD_ADDITIONS: frozenset[str] = frozenset({"letters/day-20.md"})

# The run.json lock (core review M4).  A single file is both the mutex and the
# visible diagnostic: a stale lock is never stolen.
LOCK_NAME = "run.lock"
LOCK_TIMEOUT_SECONDS = 30.0
LOCK_RETRY_SECONDS = 0.015


class RunLockTimeout(RuntimeError):
    """The run.json lock could not be taken before the deadline."""


class SnapshotHashMismatch(RuntimeError):
    """The stored snapshot's bytes do not match its .sha256 file."""


class VersionMismatch(RuntimeError):
    """Two records disagree on one of the four replay-relevant versions."""

    def __init__(self, fields: list[str], first: dict[str, Any] | None = None,
                 second: dict[str, Any] | None = None):
        self.fields = fields
        super().__init__(f"version mismatch in: {', '.join(fields)}")


class Versions(dict):
    """The four replay-relevant version fields; measure_version lives on Run."""

    def __init__(self, harness_version: str = "", prompts_hash: str = "",
                 world_hash: str = "", config_hash: str = ""):
        super().__init__(
            harness_version=harness_version,
            prompts_hash=prompts_hash,
            world_hash=world_hash,
            config_hash=config_hash,
        )


def check_versions(first: dict[str, Any], second: dict[str, Any]) -> None:
    """Raise VersionMismatch if the replay-relevant four versions differ."""
    mismatched = [
        field
        for field in VERSION_FIELDS
        if first.get(field) != second.get(field)
    ]
    if mismatched:
        raise VersionMismatch(mismatched)


# ---------------------------------------------------------------------------
# Paths.
# ---------------------------------------------------------------------------

def _run(run_dir: str | Path) -> Path:
    return Path(run_dir)


def fork_dir(run_dir: str | Path, fork_id: str) -> Path:
    return _run(run_dir) / "forks" / fork_id


def day_log_path(fork_dir_path: str | Path, day: int) -> Path:
    return Path(fork_dir_path) / f"day-{day:02d}.log.jsonl"


def day_plan_path(fork_dir_path: str | Path, day: int) -> Path:
    return Path(fork_dir_path) / f"day-{day:02d}.plan.json"


def snapshot_path(fork_dir_path: str | Path, day: int) -> Path:
    return Path(fork_dir_path) / f"day-{day:02d}.state.json"


def snapshot_hash_path(fork_dir_path: str | Path, day: int) -> Path:
    return Path(fork_dir_path) / f"day-{day:02d}.state.sha256"


def ensure_run_layout(run_dir: str | Path, forks: tuple[str, ...] = ("S",)) -> Path:
    """Create the section 1 folders (files are created when first written)."""
    root = _run(run_dir)
    root.mkdir(parents=True, exist_ok=True)
    for relative in (
        "world",
        "web/search",
        "web/pages",
        "blobs",
        "forks",
        "probes",
        "measure",
        "ideas",
        "report",
    ):
        (root / relative).mkdir(parents=True, exist_ok=True)
    for fork_id in forks:
        (root / "forks" / fork_id).mkdir(parents=True, exist_ok=True)
        (root / "probes" / fork_id).mkdir(parents=True, exist_ok=True)
    return root


# ---------------------------------------------------------------------------
# Hashing and versions.
# ---------------------------------------------------------------------------

def prompts_hash(world_dir: str | Path) -> str:
    """Hash prompts.json, or the compiled stub registry when it is absent.

    The stub templates are the prompts the harness actually renders from until
    B4 writes world/prompts.json, so hashing the empty string would not guard
    them (core review n6).
    """
    path = Path(world_dir) / "prompts.json"
    if not path.exists():
        from sim.day import stub_templates

        return canon.sha256_hex(canon.dumps(stub_templates.STUB_PROMPTS))
    return canon.sha256_hex(path.read_bytes())


def world_hash(world_dir: str | Path) -> str:
    """Hash the sorted (relative_path, file_sha256) list, excluding config.json."""
    world = Path(world_dir)
    entries: list[list[str]] = []
    if world.exists():
        for path in sorted(world.rglob("*"), key=lambda item: item.as_posix()):
            if not path.is_file():
                continue
            relative = path.relative_to(world).as_posix()
            if relative == "config.json":
                continue
            if relative in ALLOWED_LATER_WORLD_ADDITIONS:
                continue
            entries.append([relative, canon.sha256_hex(path.read_bytes())])
    return canon.canonical_hash(entries)


def world_missing(world_dir: str | Path) -> list[str]:
    """Return expected 7.2/section-1 world files that are absent, sorted."""
    world = Path(world_dir)
    missing = [name for name in EXPECTED_WORLD_FILES if not (world / name).is_file()]
    people = world / "people"
    if not people.is_dir() or not any(people.glob("*.json")):
        missing.append("people/*.json")
    return sorted(missing)


HARNESS_PREFIX = "src-sha256:"


def harness_version(repo_root: str | Path | None = None) -> str:
    """A hash of the harness code: every ``sim/**/*.py`` file (T32).

    It was git HEAD (plus ``+dirty``), so any commit, even one that touched
    only a letter or a design note, changed it and made replay of every
    older run fail with VersionMismatch (run c1, session 9).  Now it hashes
    the relative path and bytes of each Python file under ``sim/``, sorted
    by path, with CRLF read as LF so a Windows checkout hashes the same.
    ``__pycache__`` is skipped.  ``config/`` is not part of it: a run
    reads its frozen ``world/config.json``, which ``config_hash`` covers,
    as ``prompts_hash`` and ``world_hash`` cover the rest of ``world/``.
    """
    if repo_root is None:
        repo_root = Path(__file__).resolve().parents[2]
    source = Path(repo_root) / "sim"
    files = sorted(
        (path.relative_to(source).as_posix(), path)
        for path in source.rglob("*.py")
        if "__pycache__" not in path.relative_to(source).parts
    )
    if not files:
        return "unknown"
    digest = hashlib.sha256()
    for name, path in files:
        relative = name.encode("utf-8")
        data = path.read_bytes().replace(b"\r\n", b"\n")
        digest.update(len(relative).to_bytes(4, "big") + relative)
        digest.update(len(data).to_bytes(8, "big") + data)
    return HARNESS_PREFIX + digest.hexdigest()


# ---------------------------------------------------------------------------
# Snapshots.
# ---------------------------------------------------------------------------

def write_snapshot(fork_dir_path: str | Path, day: int, state: Any) -> str:
    """Write canonical state and its sha sidecar, each via temp-file rename."""
    data = canon.dumps(state)
    digest = canon.sha256_hex(data)
    state_path = snapshot_path(fork_dir_path, day)
    hash_path = snapshot_hash_path(fork_dir_path, day)
    fsutil.write_bytes_atomic(state_path, data)
    fsutil.write_bytes_atomic(hash_path, (digest + "\n").encode("ascii"))
    return digest


def read_snapshot(fork_dir_path: str | Path, day: int) -> Any:
    """Read a snapshot, refusing a digest mismatch."""
    state_path = snapshot_path(fork_dir_path, day)
    hash_path = snapshot_hash_path(fork_dir_path, day)
    if not hash_path.exists():
        raise SnapshotHashMismatch(f"missing hash file for {state_path}")
    data = state_path.read_bytes()
    expected = hash_path.read_text(encoding="ascii").strip().lower()
    actual = canon.sha256_hex(data)
    if expected != actual:
        raise SnapshotHashMismatch(
            f"snapshot hash mismatch for {state_path}: expected {expected}, got {actual}"
        )
    try:
        return json.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise SnapshotHashMismatch(f"snapshot {state_path} is not valid JSON: {exc}") from exc


# ---------------------------------------------------------------------------
# Run and Fork records.
# ---------------------------------------------------------------------------

def write_run(run_dir: str | Path, record: dict[str, Any]) -> bytes:
    """Write run.json atomically.  Writers must normally use update_run."""
    return fsutil.write_json_atomic(_run(run_dir) / "run.json", record)


def read_run(run_dir: str | Path) -> dict[str, Any]:
    """Read run.json; Windows can briefly deny or miss the open during replacement."""
    path = _run(run_dir) / "run.json"
    for attempt in range(20):
        try:
            return fsutil.read_json(path)
        except (PermissionError, FileNotFoundError):
            if attempt == 19:
                raise
            time.sleep(0.005)
    raise AssertionError("unreachable")


def _lock_path(run_dir: str | Path) -> Path:
    return _run(run_dir) / LOCK_NAME


def _acquire_lock(run_dir: str | Path, *, timeout: float = LOCK_TIMEOUT_SECONDS) -> Path:
    """Take run.lock with O_CREAT|O_EXCL; never steal a stale lock."""
    path = _lock_path(run_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    deadline = time.monotonic() + max(0.0, float(timeout))
    while True:
        try:
            fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except (FileExistsError, PermissionError):
            # Windows sometimes reports EACCES rather than EEXIST when a
            # competing O_EXCL create wins.  Both mean the lock is held.
            if time.monotonic() >= deadline:
                raise RunLockTimeout(
                    f"timed out after {timeout:.1f}s waiting for the run.json "
                    f"lock {path}; remove that file only after checking that "
                    "no simulation process is still running"
                ) from None
            time.sleep(LOCK_RETRY_SECONDS)
            continue
        try:
            os.write(fd, f"pid={os.getpid()}\n".encode("ascii"))
        finally:
            os.close(fd)
        return path


def _release_lock(path: Path) -> None:
    try:
        path.unlink()
    except FileNotFoundError:
        pass


def update_run(run_dir: str | Path,
               fn: Callable[[dict[str, Any]], dict[str, Any] | None],
               *, timeout: float = LOCK_TIMEOUT_SECONDS) -> dict[str, Any]:
    """Read, mutate and atomically write run.json under run.lock.

    ``fn`` may mutate the record in place or return a replacement.  The rename
    is retried a few times because Windows can deny it while a reader has the
    old file open.
    """
    path = _run(run_dir)
    lock = _acquire_lock(path, timeout=timeout)
    try:
        record = read_run(path)
        replacement = fn(record)
        if replacement is not None:
            record = replacement
        last_error: PermissionError | None = None
        for attempt in range(8):
            try:
                write_run(path, record)
                last_error = None
                break
            except PermissionError as exc:
                last_error = exc
                if attempt == 7:
                    break
                time.sleep(0.01 * (attempt + 1))
        if last_error is not None:
            raise last_error
        return record
    finally:
        _release_lock(lock)


def read_cost(run_dir: str | Path) -> int:
    """The run's spend in nano-dollars; 0 while run.json does not exist."""
    try:
        record = read_run(run_dir)
    except FileNotFoundError:
        return 0
    return int(record.get("cost_nusd", 0))


def add_cost(run_dir: str | Path, nusd: int, *,
             timeout: float = LOCK_TIMEOUT_SECONDS) -> int:
    """Atomically add spend to run.json and return the new total."""
    amount = int(nusd)
    if amount < 0:
        raise ValueError("cost_nusd must be non-negative")

    def apply(record: dict[str, Any]) -> None:
        total = int(record.get("cost_nusd", 0)) + amount
        record["cost_nusd"] = total
        record["cost_usd"] = round(total / 1_000_000_000, 4)

    return int(update_run(run_dir, apply, timeout=timeout)["cost_nusd"])


def later_world_hashes(world_dir: str | Path) -> dict[str, str]:
    """sha256 of every allowed later addition that is present."""
    world = Path(world_dir)
    return {
        relative: canon.sha256_hex((world / relative).read_bytes())
        for relative in sorted(ALLOWED_LATER_WORLD_ADDITIONS)
        if (world / relative).is_file()
    }


def check_later_world(run_dir: str | Path) -> dict[str, str]:
    """Verify the P9 later world additions against run.json.

    A recorded file must exist with the recorded bytes.  A file of an allowed
    later name must not exist unless run.json records it.
    """
    root = _run(run_dir)
    world = root / "world"
    record = read_run(root)
    recorded = record.get("later_world") or {}
    if not isinstance(recorded, dict):
        raise ValueError("run.json later_world must be an object")
    for relative in sorted(ALLOWED_LATER_WORLD_ADDITIONS):
        target = world / relative
        if target.is_file() and relative not in recorded:
            raise ValueError(
                f"{target} exists but run.json does not record it as a later "
                "world addition"
            )
        if relative in recorded:
            if not target.is_file():
                raise FileNotFoundError(
                    f"run.json records {relative}, but {target} is missing")
            actual = canon.sha256_hex(target.read_bytes())
            if actual != recorded[relative]:
                raise ValueError(
                    f"{target} changed after it was added: run.json records "
                    f"{recorded[relative]}, the file hashes to {actual}")
    return {str(key): str(value) for key, value in recorded.items()}


def write_fork(fork_dir_path: str | Path, record: dict[str, Any]) -> bytes:
    return fsutil.write_json_atomic(Path(fork_dir_path) / "fork.json", record)


def read_fork(fork_dir_path: str | Path) -> dict[str, Any]:
    return fsutil.read_json(Path(fork_dir_path) / "fork.json")


def write_record(run_dir: str | Path, record: dict[str, Any], fork_id: str | None = None) -> bytes:
    """Write a Run record, or with fork_id a Fork record."""
    if fork_id is None:
        return write_run(run_dir, record)
    return write_fork(fork_dir(run_dir, fork_id), record)


__all__ = [
    "ALLOWED_LATER_WORLD_ADDITIONS",
    "ALL_VERSION_FIELDS",
    "DAY1",
    "DAYS",
    "EXPECTED_WORLD_FILES",
    "LOCK_NAME",
    "LOCK_RETRY_SECONDS",
    "LOCK_TIMEOUT_SECONDS",
    "RunLockTimeout",
    "SnapshotHashMismatch",
    "VERSION_FIELDS",
    "VersionMismatch",
    "Versions",
    "add_cost",
    "check_later_world",
    "check_versions",
    "day_log_path",
    "day_plan_path",
    "ensure_run_layout",
    "fork_dir",
    "harness_version",
    "later_world_hashes",
    "prompts_hash",
    "read_cost",
    "read_fork",
    "read_run",
    "read_snapshot",
    "snapshot_hash_path",
    "snapshot_path",
    "update_run",
    "world_hash",
    "world_missing",
    "write_fork",
    "write_record",
    "write_run",
    "write_snapshot",
]
