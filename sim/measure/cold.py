"""The cold reference: the attractor's questionnaire and ten diaries.

The store is run-wide, under ``cold/`` at the run root, and first write wins:
if a file is already there it is read and the model is not asked again.  It
is made lazily by the first probe or measure that needs it (contracts 8.3
will say ``new-run`` when this is folded back into the design).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Mapping

from sim.core import fsutil
from sim.core.log import LogWriter
from sim.measure import settings
from sim.measure import probe as probe_module
from sim.measure import questionnaire
from sim.model.port import ModelPort
from sim.world.world import World


def cold_dir(run_root: str | Path) -> Path:
    return Path(run_root) / "cold"


def questionnaire_path(run_root: str | Path) -> Path:
    return cold_dir(run_root) / "questionnaire.json"


def diaries_path(run_root: str | Path) -> Path:
    return cold_dir(run_root) / "diaries.jsonl"


def _read_diaries(path: Path) -> list[str]:
    texts: list[str] = []
    if not path.is_file():
        return texts
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            if not line.strip():
                continue
            row = json.loads(line)
            texts.append(str(row.get("text", "")))
    return texts


def read_store(run_root: str | Path) -> dict[str, Any]:
    root = Path(run_root)
    q_path = questionnaire_path(root)
    d_path = diaries_path(root)
    return {
        "questionnaire": (fsutil.read_json(q_path) if q_path.is_file() else None),
        "diaries": _read_diaries(d_path),
        "questionnaire_path": q_path,
        "diaries_path": d_path,
    }


def ensure_cold_store(run_root: str | Path, port: ModelPort, world: World,
                      config: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """Make the cold reference once per run; later calls only read it."""
    root = Path(run_root)
    directory = cold_dir(root)
    directory.mkdir(parents=True, exist_ok=True)
    q_path = questionnaire_path(root)
    d_path = diaries_path(root)
    config = config or world.config
    measure = settings(config)
    if q_path.is_file() and d_path.is_file():
        return read_store(root)

    log = LogWriter(directory / "calls.log.jsonl")
    cold_port = ModelPort(port.config, port.backend, meter=port.meter,
                          run_dir=root)
    cold_port.bind_writer(log)
    caller = probe_module.ProbeCaller(cold_port, log, 0, "cold")

    if not q_path.is_file():
        items = questionnaire.load_items(world)
        result = probe_module.run_questionnaire(
            caller, world, items, identity="", voice="",
            recall_for=lambda _text: "",
            per_call=int(measure["questionnaire_items_per_call"]),
            include_extras=True,
            midpoint=float(measure["questionnaire_midpoint"]),
        )
        fsutil.write_json_atomic(q_path, {
            "cold": True,
            "identity": "",
            "voice": "",
            "items": result["answers"],
            "extra": result["extra"],
            "score": result["score"],
        })

    if not d_path.is_file():
        count = int(measure["cold_diaries"])
        rows: list[dict[str, Any]] = []
        for index in range(count):
            messages = world.render_prompt("cold.diary", {})
            text = cold_port.complete(
                f"cold/00/cold-diary/{index}/0", "cold.diary", messages)
            rows.append({"index": index + 1, "text": str(text).strip()})
        data = b"".join(
            json.dumps(row, ensure_ascii=False, sort_keys=True).encode("utf-8")
            + b"\n" for row in rows)
        fsutil.write_bytes_atomic(d_path, data)
    return read_store(root)


__all__ = [
    "cold_dir",
    "diaries_path",
    "ensure_cold_store",
    "questionnaire_path",
    "read_store",
]
