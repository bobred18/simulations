"""Run-directory layout, versions, atomic snapshots and the 3.11 records."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any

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

# decisions-5 P9 (not yet in force): world files that may be added after a
# fork has started without changing the frozen world hash.  Empty until the
# letters rule lands.
ALLOWED_LATER_WORLD_ADDITIONS: frozenset[str] = frozenset()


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


def harness_version(repo_root: str | Path | None = None) -> str:
    """git HEAD, plus '+dirty' when sim/ or config/ has uncommitted changes."""
    if repo_root is None:
        repo_root = Path(__file__).resolve().parents[2]
    root = Path(repo_root)
    try:
        head = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=root,
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
        commit = head.stdout.strip() if head.returncode == 0 else "unknown"
        status = subprocess.run(
            ["git", "status", "--porcelain", "--", "sim", "config"],
            cwd=root,
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
        dirty = bool(status.stdout.strip())
    except (OSError, subprocess.SubprocessError):
        return "unknown"
    return commit + ("+dirty" if dirty else "")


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
    return fsutil.write_json_atomic(_run(run_dir) / "run.json", record)


def read_run(run_dir: str | Path) -> dict[str, Any]:
    return fsutil.read_json(_run(run_dir) / "run.json")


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
    "SnapshotHashMismatch",
    "VERSION_FIELDS",
    "VersionMismatch",
    "Versions",
    "check_versions",
    "day_log_path",
    "day_plan_path",
    "ensure_run_layout",
    "fork_dir",
    "harness_version",
    "prompts_hash",
    "read_fork",
    "read_run",
    "read_snapshot",
    "snapshot_hash_path",
    "snapshot_path",
    "world_hash",
    "world_missing",
    "write_fork",
    "write_record",
    "write_run",
    "write_snapshot",
]
