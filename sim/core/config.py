"""Load the frozen config and compute its canonical hash."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from sim.core import canon


def repo_root() -> Path:
    return Path(__file__).resolve().parents[2]


def default_config_path() -> Path:
    return repo_root() / "config" / "default.json"


def resolve_config_path(path: str | Path | None) -> Path:
    """Resolve a config file, a run directory, or a world directory."""
    if path is None:
        return default_config_path()
    candidate = Path(path)
    if candidate.is_file():
        return candidate
    if candidate.is_dir():
        options = (
            candidate / "world" / "config.json",
            candidate / "config.json",
            candidate / "config" / "default.json",
            candidate / "default.json",
        )
        for option in options:
            if option.is_file():
                return option
        raise FileNotFoundError(f"no config.json under {candidate}")
    return candidate


def config_hash(config: dict[str, Any]) -> str:
    return canon.canonical_hash(config)


def load_config(path: str | Path | None = None) -> tuple[dict[str, Any], str]:
    """Return (config dict, sha256 of its canonical bytes)."""
    import json

    resolved = resolve_config_path(path)
    with resolved.open("r", encoding="utf-8") as handle:
        config = json.load(handle)
    return config, config_hash(config)


def load_run_config(run_dir: str | Path) -> tuple[dict[str, Any], str]:
    return load_config(Path(run_dir) / "world" / "config.json")


__all__ = [
    "config_hash",
    "default_config_path",
    "load_config",
    "load_run_config",
    "repo_root",
    "resolve_config_path",
]
