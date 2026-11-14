"""The lens: one ``lens.games`` call per surviving spark (contracts 9.3).

The lens sees the spark's restatement, its quotes and the domain brief from
the config.  It never sees the life, and it has no web.  A parse failure after
the single re-ask keeps the spark ``survived`` and is logged.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Mapping

from sim.ideas import store
from sim.model.port import ModelPort
from sim.world.world import World

TITLE_RE = re.compile(r"(?m)^TITLE:\s*(.+)$")
PITCH_RE = re.compile(r"(?ms)^PITCH:\s*(.+?)^LOOP:\s*$")
LOOP_RE = re.compile(r"(?m)^\s*([123])[.)]\s+(.+)$")


def _cut_words(text: str, limit: int) -> str:
    words = str(text or "").split()
    if limit <= 0 or len(words) <= limit:
        return " ".join(words)
    return " ".join(words[:limit])


def parse_lens(answer: str) -> dict[str, Any]:
    """Parse TITLE / PITCH / LOOP; cut each part to its word limit."""
    text = str(answer or "")
    title_match = TITLE_RE.search(text)
    pitch_match = PITCH_RE.search(text)
    if not title_match or not pitch_match:
        return {"ok": False, "title": "", "pitch": "", "loop": [],
                "detail": "missing TITLE, PITCH or LOOP"}
    title = _cut_words(title_match.group(1).strip(), 6)
    pitch = _cut_words(pitch_match.group(1).strip(), 120)
    tail = text[pitch_match.end():]
    loop: list[str] = []
    seen: set[int] = set()
    for match in LOOP_RE.finditer(tail):
        number = int(match.group(1))
        if number in seen:
            continue
        seen.add(number)
        loop.append(_cut_words(match.group(2).strip(), 25))
    if not title or not pitch or len(loop) != 3 or seen != {1, 2, 3}:
        return {"ok": False, "title": title, "pitch": pitch, "loop": loop,
                "detail": "loop must have three numbered lines"}
    return {"ok": True, "title": title, "pitch": pitch, "loop": loop,
            "detail": ""}


def _domain_brief(config: Mapping[str, Any]) -> str:
    ideas = (config or {}).get("ideas") or {}
    return str(ideas.get("domain_brief", "")).strip()


def run_lens(run_root: str | Path, cycle: int, spark: Mapping[str, Any],
             port: ModelPort, world: World | None = None,
             config: Mapping[str, Any] | None = None,
             log: Any = None) -> dict[str, Any]:
    """One lens call for one survived spark; an existing file is read."""
    path = store.lens_path(run_root, cycle, str(spark.get("id", "")))
    if path.is_file():
        return store.read_json(path)
    world = world or World.load(run_root)
    config = config or world.config
    if log is None:
        log = store.open_log(run_root, cycle)
    port = store.bind_port(port, log)
    spark_id = str(spark.get("id", ""))
    quotes = "\n\n".join(str(quote) for quote in (spark.get("quotes") or [])
                         if str(quote))
    messages = world.render_prompt("lens.games", {
        "domain_brief": _domain_brief(config),
        "restatement": str(spark.get("restatement", "")),
        "quotes": quotes,
    })
    caller = store.make_caller(port, log, 0, f"lens-{spark_id}")
    result = caller.ask("lens.games", messages,
                        lambda text: parse_lens(text))
    if not result.get("ok"):
        store.note(log, 0, caller.beat, 0, {
            "what": "lens_parse_failed", "detail": str(result.get("detail", "")),
            "spark": spark_id,
        })
    verdict = {
        "spark_id": spark_id,
        "ok": bool(result.get("ok")),
        "title": str(result.get("title", "")),
        "pitch": str(result.get("pitch", "")),
        "loop": [str(line) for line in (result.get("loop") or [])],
        "detail": str(result.get("detail", "")),
    }
    store.write_json(path, verdict)
    return verdict


__all__ = ["parse_lens", "run_lens"]
