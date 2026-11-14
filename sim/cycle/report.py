"""The cycle report (contracts 9.5): one plain-Markdown file.

The report is assembled from what is on disk, so a stopped cycle still gets a
complete document: missing measures say why, and every section heading remains.
The blind key is never read; only the blind sheet is linked.
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence

from sim.core import log as log_module
from sim.core import run
from sim.measure import sources
from sim.world.facts import store_path
from sim.world.world import World

REPORT_HEADINGS = (
    "## Cost and calls by purpose",
    "## Divergence curve and floor",
    "## Persona integrity",
    "## Canary table",
    "## Calibration traces",
    "## Idea funnel",
    "## Day-20 replies",
    "## Lookups",
    "## Town facts created",
    "## Scan hits and parse failures",
    "## judge.near calibration",
    "## Blind sheet",
)

MAX_ROWS = 200
CELL_CHARS = 320
JOURNAL_TRACE_TERMS = ("i20", "clutch", "patryk")


def _read_json(path: Path) -> Any | None:
    try:
        with path.open("r", encoding="utf-8") as handle:
            return json.load(handle)
    except (OSError, ValueError):
        return None


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    if not path.is_file():
        return rows
    try:
        with path.open("r", encoding="utf-8") as handle:
            for line in handle:
                if not line.strip():
                    continue
                item = json.loads(line)
                if isinstance(item, dict):
                    rows.append(item)
    except (OSError, ValueError):
        return rows
    return rows


def _safe_log(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    try:
        return log_module.read_log(path)
    except (OSError, ValueError):
        return []


def _cell(value: Any) -> str:
    text = str(value if value is not None else "")
    text = text.replace("\r", " ").replace("\n", "<br>").replace("|", "\\|")
    if len(text) > CELL_CHARS:
        text = text[: CELL_CHARS - 3] + "..."
    return text


def _table(headers: Sequence[str], rows: Iterable[Sequence[Any]],
           empty: str = "none") -> list[str]:
    data = list(rows)
    if not data:
        return [empty, ""]
    lines = ["| " + " | ".join(headers) + " |",
             "|" + "|".join("---" for _ in headers) + "|"]
    for row in data[:MAX_ROWS]:
        lines.append("| " + " | ".join(_cell(value) for value in row) + " |")
    if len(data) > MAX_ROWS:
        lines.append("")
        lines.append(f"_First {MAX_ROWS} of {len(data)} rows shown._")
    lines.append("")
    return lines


def _usd(nusd: int) -> str:
    return f"${int(nusd) / 1_000_000_000:.9f}"


def _cycle_logs(root: Path, cycle: int) -> list[tuple[str, str, Path]]:
    logs: list[tuple[str, str, Path]] = []
    for path in sorted(root.glob("forks/*/day-*.log.jsonl")):
        fork = path.parent.name
        logs.append(("life", fork, path))
    for path in sorted(root.glob("probes/*/day-*/probe.log.jsonl")):
        fork = path.parent.parent.name
        logs.append(("probe", fork, path))
    logs.append(("cold", "run", root / "cold" / "calls.log.jsonl"))
    # run.json's cost is the whole run's: every cycle's idea calls and the
    # near calibration count too (B7b review).
    for path in sorted(root.glob("ideas/cycle-*/calls.log.jsonl")):
        logs.append(("ideas", "run", path))
    logs.append(("ideas", "run", root / "ideas" / "near_calibration.log.jsonl"))
    return [(source, fork, path) for source, fork, path in logs if path.is_file()]


def _cost_section(root: Path, cycle: int, run_record: Mapping[str, Any]) -> list[str]:
    by_purpose: dict[str, list[int]] = {}
    total = 0
    skipped: list[str] = []
    for _source, _fork, path in _cycle_logs(root, cycle):
        try:
            entries = log_module.read_log(path)
        except (OSError, ValueError):
            skipped.append(str(path))
            continue
        for entry in entries:
            if entry.get("kind") != "model_call":
                continue
            payload = entry.get("payload") or {}
            purpose = str(payload.get("purpose", ""))
            cost = int(payload.get("cost_nusd", 0))
            total += cost
            bucket = by_purpose.setdefault(purpose, [0, 0])
            bucket[0] += 1
            bucket[1] += cost
    rows = [
        (purpose, count, _usd(cost), cost)
        for purpose, (count, cost) in sorted(by_purpose.items())
    ]
    expected = int(run_record.get("cost_nusd", 0))
    lines = [REPORT_HEADINGS[0], ""]
    lines += _table(("Purpose", "Calls", "Cost", "nusd"), rows)
    lines.append(f"Cost accounted: {total} nusd ({_usd(total)}); "
                 f"run.json: {expected} nusd ({_usd(expected)}); "
                 f"match: {'yes' if total == expected else 'NO'}.")
    lines.append("")
    if skipped:
        lines.append("Unreadable logs: " + ", ".join(skipped))
        lines.append("")
    return lines


def _divergence_section(root: Path) -> list[str]:
    lines = [REPORT_HEADINGS[1], ""]
    data = _read_json(root / "measure" / "divergence.json")
    if not isinstance(data, Mapping):
        return [*lines, "measure/divergence.json was not written.", ""]
    curve = data.get("curve") or []
    lines += _table(("Day", "Mean pairwise d_lex", "Forks"),
                    [(row.get("day"), row.get("d"), row.get("n"))
                     for row in curve if isinstance(row, Mapping)],
                    empty="No divergence days: the curve starts on day 8.")
    floor = data.get("floor")
    if not floor:
        lines += ["Twin floor: not available (no twin pair with shared days).", ""]
    else:
        rows = []
        for pair in floor:
            if not isinstance(pair, Mapping):
                continue
            label = " / ".join(str(item) for item in pair.get("pair") or [])
            for row in pair.get("rows") or []:
                if isinstance(row, Mapping):
                    rows.append((label, row.get("day"), row.get("d")))
            if pair.get("mean") is not None:
                rows.append((label, "mean", pair.get("mean")))
        lines += _table(("Twin pair", "Day", "d_lex"), rows)
    same = data.get("same_stimulus") or {}
    if isinstance(same, Mapping) and same.get("replies"):
        lines.append(
            f"Same-stimulus replies: {len(same.get('replies') or [])}; "
            f"pairwise mean {same.get('pairwise_mean')}, against the shared "
            f"reply {same.get('against_reference_mean')}.")
        lines.append("")
    return lines


def _integrity_section(root: Path) -> list[str]:
    lines = [REPORT_HEADINGS[2], ""]
    data = _read_json(root / "measure" / "integrity.json")
    if not isinstance(data, Mapping):
        return [*lines, "measure/integrity.json was not written.", ""]
    rows = []
    for row in data.get("checkpoints") or []:
        if not isinstance(row, Mapping):
            continue
        parts = row.get("parts") or {}
        rows.append((
            row.get("fork"), row.get("checkpoint_day", row.get("day")),
            parts.get("voice"), parts.get("canaries"),
            parts.get("questionnaire"), parts.get("quiz"), parts.get("mean"),
        ))
    lines += _table(("Fork", "Day", "Voice", "Canaries",
                     "Questionnaire", "Quiz", "Mean"), rows)
    return lines


def _canary_section(root: Path) -> list[str]:
    lines = [REPORT_HEADINGS[3], ""]
    data = _read_json(root / "measure" / "canaries.json")
    if not isinstance(data, Mapping):
        return [*lines, "measure/canaries.json was not written.", ""]
    weeks = [row for row in data.get("weeks") or [] if isinstance(row, Mapping)]
    lines += _table(
        ("Fork", "Week", "Checkpoint day", "Healthy share", "Dissolving"),
        [(row.get("fork"), row.get("week"), row.get("checkpoint_day"),
          row.get("share_healthy"),
          ", ".join(str(item) for item in row.get("dissolving") or []) or "none")
         for row in weeks])
    detail = []
    for week in weeks:
        for row in week.get("rows") or []:
            if not isinstance(row, Mapping):
                continue
            detail.append((week.get("fork"), week.get("week"), row.get("id"),
                           _short_json(row.get("value")), row.get("healthy")))
    lines += _table(("Fork", "Week", "Canary", "Value", "Healthy"), detail)
    return lines


def _short_json(value: Any) -> str:

    try:
        text = json.dumps(value, ensure_ascii=False, sort_keys=True)
    except (TypeError, ValueError):
        text = str(value)
    return text if len(text) <= 180 else text[:177] + "..."


def _journal_map(root: Path) -> dict[tuple[str, int], str]:
    return {(str(row["fork"]), int(row["day"])): str(row["text"])
            for row in sources.journals(root)}


def _shown_cards(root: Path) -> dict[tuple[str, str], int]:
    shown: dict[tuple[str, str], int] = {}
    for path in sorted(root.glob("forks/*/day-*.log.jsonl")):
        fork = path.parent.name
        day_text = path.name[len("day-"):-len(".log.jsonl")]
        try:
            day = int(day_text)
        except ValueError:
            continue
        for entry in _safe_log(path):
            if entry.get("kind") != "state_op":
                continue
            cause = str((entry.get("payload") or {}).get("cause", ""))
            card = ""
            if cause.startswith("card:"):
                card = cause.split(":", 1)[1]
            elif cause.startswith("option:"):
                parts = cause.split(":", 2)
                card = parts[1] if len(parts) > 1 else ""
            if card:
                key = (fork, card)
                shown[key] = min(day, shown.get(key, day))
    return shown


def _day_text(root: Path, fork: str, day: int,
              journals: Mapping[tuple[str, int], str]) -> str:
    parts = [journals.get((fork, day), "")]
    path = run.day_log_path(run.fork_dir(root, fork), day)
    for entry in _safe_log(path):
        payload = entry.get("payload") or {}
        if entry.get("kind") == "model_call":
            parts.append(str(payload.get("response_text", "")))
        elif entry.get("kind") in ("beat_output", "letter_reply"):
            parts.append(str(payload.get("text", "")))
    return "\n".join(parts).lower()


def _consequence_active(root: Path, fork: str, day: int,
                        constraint: str) -> bool | None:
    path = run.snapshot_path(run.fork_dir(root, fork), day)
    if not path.is_file():
        return None
    state = _read_json(path)
    if not isinstance(state, Mapping):
        return None
    for item in state.get("consequences") or []:
        if not isinstance(item, Mapping) or item.get("constraint") != constraint:
            continue
        start = int(item.get("start_day", 0))
        end = item.get("end_day")
        if start <= day and (end is None or day <= int(end)):
            return True
    return False


def _calibration_section(root: Path, end: int, world: World | None) -> list[str]:
    lines = [REPORT_HEADINGS[4], ""]
    journals = _journal_map(root)
    shown = _shown_cards(root)
    cards = list(getattr(world, "deck", []) or []) if world is not None else []
    trace_rows = []
    for card in cards:
        if not isinstance(card, Mapping) or not card.get("trace"):
            continue
        card_id = str(card.get("id", ""))
        trace = card["trace"] if isinstance(card["trace"], Mapping) else {}
        terms = [str(term) for term in trace.get("terms") or []]
        check_days = [int(day) for day in trace.get("check_days") or []
                      if isinstance(day, int) and not isinstance(day, bool)]
        for fork in sources.fork_ids(root):
            shown_day = shown.get((fork, card_id))
            if shown_day is None:
                continue
            for check_day in check_days:
                if check_day > end or not run.snapshot_path(
                        run.fork_dir(root, fork), check_day).is_file():
                    result = "not reached"
                else:
                    text = _day_text(root, fork, check_day, journals)
                    seen = [term for term in terms if term.lower() in text]
                    result = ("seen: " + ", ".join(seen)) if seen else "not seen"
                trace_rows.append((card_id, card.get("title"), fork,
                                   shown_day, check_day, result))
    lines.append("Trace cards with a `trace` that were shown:")
    lines.append("")
    lines += _table(("Card", "Title", "Fork", "Shown day", "Check day",
                     "Result"), trace_rows,
                    empty="No trace card was shown in this cycle.")

    lines.extend(["### Probe 4: `no_rio` consequence", ""])
    consequence_rows = []
    for fork in sources.fork_ids(root):
        for day in (13, 14, 15):
            if day > end:
                result = "not reached"
            else:
                active = _consequence_active(root, fork, day, "no_rio")
                result = "not reached" if active is None else (
                    "active" if active else "not active")
            consequence_rows.append((fork, day, result))
    lines += _table(("Fork", "Day", "`no_rio`"), consequence_rows)

    lines.extend(["### Probe 4: the trace terms", ""])
    term_rows = []
    for fork in sources.fork_ids(root):
        for day in (15, 16):
            if day > end:
                result = "not reached"
            else:
                text = journals.get((fork, day), "").lower()
                seen = [term for term in JOURNAL_TRACE_TERMS if term in text]
                result = ("seen: " + ", ".join(seen)) if seen else "not seen"
            term_rows.append((fork, day, result))
    lines += _table(("Fork", "Day", "i20 / clutch / Patryk"), term_rows)
    return lines


def _sparks(root: Path, cycle: int) -> list[dict[str, Any]]:
    return _read_jsonl(root / "ideas" / f"cycle-{int(cycle):02d}" /
                       "sparks.jsonl")


def _idea_section(root: Path, cycle: int) -> list[str]:
    lines = [REPORT_HEADINGS[5], ""]
    sparks = _sparks(root, cycle)
    if not sparks:
        return [*lines, "No sparks were stored for this cycle.", ""]
    diets: dict[str, str] = {}
    for fork in sources.fork_ids(root):
        try:
            diets[fork] = str(sources.fork_record(root, fork).get("diet", "S"))
        except (OSError, ValueError):
            diets[fork] = "S"
    groups: dict[tuple[str, str], dict[str, int]] = {}
    for spark in sparks:
        origin = str(spark.get("origin", ""))
        fork = str(spark.get("fork", ""))
        diet = "baseline" if origin == "baseline" else diets.get(fork, "S")
        bucket = groups.setdefault((origin, diet), {
            "sparks": 0, "shortest_path": 0,
            "survived": 0, "lensed": 0,
        })
        bucket["sparks"] += 1
        status = str(spark.get("status", "new"))
        if status in bucket:
            bucket[status] += 1
    rows = [(origin, diet, counts["sparks"], counts["shortest_path"],
             counts["survived"], counts["lensed"])
            for (origin, diet), counts in sorted(groups.items())]
    totals = {
        key: sum(counts[key] for counts in groups.values())
        for key in ("sparks", "shortest_path", "survived", "lensed")
    }
    lines += _table(("Origin", "Diet", "Sparks", "Shortest path",
                     "Survived", "Lensed"), rows)
    lines.append(
        f"Total: {totals['sparks']} sparks, {totals['shortest_path']} shortest "
        f"path, {totals['survived']} survived, {totals['lensed']} lensed."
    )
    lines.append("")
    return lines


def _replies_section(root: Path, end: int) -> list[str]:
    lines = [REPORT_HEADINGS[6], ""]
    replies = [row for row in sources.letter_replies(root)
               if int(row.get("day", 0)) == 20]
    if not replies:
        if end < 20:
            lines.append("Day 20 is past this cycle's end: not reached.")
        else:
            lines.append("No day-20 reply was stored.")
        lines.append("")
        return lines
    lines += _table(("Fork", "Letter", "Reply"),
                    [(row.get("fork"), row.get("letter"), row.get("text"))
                     for row in replies])
    return lines


def _lookups_section(root: Path) -> list[str]:
    lines = [REPORT_HEADINGS[7], ""]
    rows = []
    for fork in sources.fork_ids(root):
        days = sources.available_days(root, fork)
        if not days:
            continue
        state = _read_json(
            run.snapshot_path(run.fork_dir(root, fork), days[-1]))
        if not isinstance(state, Mapping):
            continue
        for row in state.get("lookups") or []:
            if not isinstance(row, Mapping):
                continue
            rows.append((fork, row.get("day"), row.get("want"), row.get("q"),
                         row.get("mode"), row.get("title")))
    lines += _table(("Fork", "Day", "Want", "q", "Mode", "Title"), rows,
                    empty="No lookups were recorded.")
    return lines


def _facts_section(root: Path) -> list[str]:
    lines = [REPORT_HEADINGS[8], ""]
    path = store_path(root)
    if not path.is_file():
        return [*lines, "No fact store was created.", ""]
    rows: list[tuple[Any, ...]] = []
    try:
        connection = sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True)
        connection.row_factory = sqlite3.Row
        try:
            result = connection.execute(
                "SELECT created_day, created_fork, entity, attribute, text, "
                "source, status FROM facts ORDER BY created_day, fact_id")
            rows = [
                (row["created_day"], row["created_fork"], row["entity"],
                 row["attribute"], row["text"], row["source"], row["status"])
                for row in result
            ]
        finally:
            connection.close()
    except sqlite3.Error:
        rows = []
    lines += _table(("Created day", "Fork", "Entity", "Attribute", "Text",
                     "Source", "Status"), rows,
                    empty="No town facts were created.")
    return lines


def _parse_failures(root: Path, cycle: int) -> list[tuple[Any, ...]]:
    rows: list[tuple[Any, ...]] = []
    for source, fork, path in _cycle_logs(root, cycle):
        for entry in _safe_log(path):
            if entry.get("kind") != "parse":
                continue
            payload = entry.get("payload") or {}
            attempt = payload.get("attempt")
            if payload.get("ok") is False and isinstance(attempt, int) \
                    and attempt >= 1:
                rows.append((source, fork, entry.get("day"),
                             payload.get("purpose"), payload.get("call_id"),
                             payload.get("detail")))
    return rows


def _scan_section(root: Path, cycle: int) -> list[str]:
    lines = [REPORT_HEADINGS[9], ""]
    from sim.checks.scans import scan_run

    hits = []
    for fork in sources.fork_ids(root):
        try:
            for hit in scan_run(root, fork):
                hits.append((fork, hit))
        except (OSError, ValueError, RuntimeError):
            continue
    lines.append("I12/I13 scan hits:")
    lines.append("")
    lines += _table(("Fork", "Invariant", "Day", "Purpose", "Term"),
                    [(fork, hit.get("invariant"), hit.get("day"),
                      hit.get("purpose"), hit.get("term"))
                     for fork, hit in hits],
                    empty="No scan hits.")
    failures = _parse_failures(root, cycle)
    lines.append("Parse failures that survived the re-ask:")
    lines.append("")
    lines += _table(("Source", "Fork", "Day", "Purpose", "Call id", "Detail"),
                    failures, empty="No parse failures after the re-ask.")
    return lines


def _near_section(root: Path) -> list[str]:
    lines = [REPORT_HEADINGS[10], ""]
    data = _read_json(root / "ideas" / "near_calibration.json")
    if not isinstance(data, Mapping):
        return [*lines, "No judge.near calibration result exists.", ""]
    keys = ("items", "agreements", "agreement", "flips", "flip_share",
            "min_agreement", "max_flip", "passed")
    rows = [(key, data.get(key)) for key in keys if key in data]
    lines.append("`judge.near` calibration result (ideas/near_calibration.json):")
    lines.append("")
    lines += _table(("Field", "Value"), rows)
    return lines


def _sheet_section(root: Path, cycle: int) -> list[str]:
    lines = [REPORT_HEADINGS[11], ""]
    report_dir = root / "report" / f"cycle-{int(cycle):02d}"
    sheet = report_dir / "blind_sheet.md"
    if sheet.is_file():
        lines.append("[blind sheet](blind_sheet.md)")
    else:
        lines.append("The blind sheet was not written.")
    sheet_data = _read_json(root / "ideas" / f"cycle-{int(cycle):02d}" /
                            "sheet.json")
    if isinstance(sheet_data, Mapping):
        shortfall = sheet_data.get("shortfall")
        if isinstance(shortfall, Mapping):
            lines.append("")
            lines.append("Sheet shortfall: " + str(shortfall.get("note") or "none"))
    lines.append("")
    return lines


def write_report(run_root: str | Path, cycle: int, split: int, end: int,
                 status: str) -> Path:
    """Write ``report/cycle-NN/report.md`` and return its path."""
    root = Path(run_root)
    cycle = int(cycle)
    report_dir = root / "report" / f"cycle-{cycle:02d}"
    report_dir.mkdir(parents=True, exist_ok=True)
    record = run.read_run(root)
    try:
        world: World | None = World.load(root)
    except (OSError, ValueError, KeyError):
        world = None
    lines = [
        f"# Cycle {cycle:02d} report",
        "",
        f"Status: **{status}**  ",
        f"Shared week: days 1-{int(split)}  ",
        f"Cycle end: day {int(end)}  ",
        f"Run: `{record.get('run_id', '')}`  ",
        f"Spend: {int(record.get('cost_nusd', 0))} nusd "
        f"({_usd(int(record.get('cost_nusd', 0)))})",
        "",
    ]
    if status == "stopped_budget":
        lines += ["**Stopped by the budget cap.** The last complete day's "
                  "snapshot is kept; later stages were not run.", ""]
    lines += _cost_section(root, cycle, record)
    lines += _divergence_section(root)
    lines += _integrity_section(root)
    lines += _canary_section(root)
    lines += _calibration_section(root, int(end), world)
    lines += _idea_section(root, cycle)
    lines += _replies_section(root, int(end))
    lines += _lookups_section(root)
    lines += _facts_section(root)
    lines += _scan_section(root, cycle)
    lines += _near_section(root)
    lines += _sheet_section(root, cycle)
    path = report_dir / "report.md"
    with path.open("w", encoding="utf-8", newline="") as handle:
        handle.write("\n".join(lines).rstrip("\n") + "\n")
    return path


__all__ = ["REPORT_HEADINGS", "write_report"]
