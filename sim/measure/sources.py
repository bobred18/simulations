"""Reading a run's logs, snapshots and probes for the measures."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Mapping, Sequence

from sim.core import log as log_module
from sim.core import run
from sim.measure import voice as voice_module


def _read_json(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def fork_ids(run_root: str | Path) -> list[str]:
    root = Path(run_root) / "forks"
    if not root.is_dir():
        return []
    return sorted(
        path.name for path in root.iterdir()
        if path.is_dir() and (path / "fork.json").is_file())


def fork_record(run_root: str | Path, fork: str) -> dict[str, Any]:
    return run.read_fork(run.fork_dir(run_root, fork))


def available_days(run_root: str | Path, fork: str) -> list[int]:
    directory = run.fork_dir(run_root, fork)
    days: list[int] = []
    for path in directory.glob("day-*.state.json"):
        stem = path.name[len("day-"):-len(".state.json")]
        try:
            days.append(int(stem))
        except ValueError:
            continue
    return sorted(days)


def last_day(run_root: str | Path, fork: str) -> int | None:
    days = available_days(run_root, fork)
    return days[-1] if days else None


def _log_paths(run_root: str | Path, fork: str,
               start: int | None = None, end: int | None = None) -> list[Path]:
    directory = run.fork_dir(run_root, fork)
    paths: list[tuple[int, Path]] = []
    for path in directory.glob("day-*.log.jsonl"):
        stem = path.name[len("day-"):-len(".log.jsonl")]
        try:
            day = int(stem)
        except ValueError:
            continue
        if start is not None and day < start:
            continue
        if end is not None and day > end:
            continue
        paths.append((day, path))
    return [path for _day, path in sorted(paths)]


def day_entries(run_root: str | Path, fork: str, day: int) -> list[dict[str, Any]]:
    path = run.day_log_path(run.fork_dir(run_root, fork), day)
    if not path.is_file():
        return []
    return log_module.read_log(path)


def week_entries(run_root: str | Path, fork: str,
                 week: int) -> list[dict[str, Any]]:
    start, end = week_range(week)
    entries: list[dict[str, Any]] = []
    for path in _log_paths(run_root, fork, start, end):
        entries.extend(log_module.read_log(path))
    return entries


def week_range(week: int) -> tuple[int, int]:
    start = 7 * (int(week) - 1) + 1
    return start, start + 6


def journals(run_root: str | Path) -> list[dict[str, Any]]:
    """Every journal entry, read from the day log's beat_output."""
    rows: list[dict[str, Any]] = []
    for fork in fork_ids(run_root):
        for path in _log_paths(run_root, fork):
            entries = log_module.read_log(path)
            day = int(entries[0]["day"]) if entries else _day_from_path(path)
            text = ""
            for entry in entries:
                payload = entry.get("payload") or {}
                if entry.get("kind") == "beat_output" and \
                        payload.get("purpose") == "person.journal" and \
                        payload.get("text"):
                    text = str(payload["text"])
            if not text:
                for entry in entries:
                    payload = entry.get("payload") or {}
                    if entry.get("kind") == "model_call" and \
                            payload.get("purpose") == "person.journal" and \
                            payload.get("response_text"):
                        text = str(payload["response_text"])
            if text.strip():
                rows.append({"fork": fork, "day": day, "kind": "journal",
                             "text": text.strip()})
    return rows


def _day_from_path(path: Path) -> int:
    stem = path.name[len("day-"):-len(".log.jsonl")]
    try:
        return int(stem)
    except ValueError:
        return 0


def letter_replies(run_root: str | Path) -> list[dict[str, Any]]:
    """Replies kept in the snapshots; the shared early one appears once."""
    rows: list[dict[str, Any]] = []
    seen: set[tuple[int, str]] = set()
    for fork in fork_ids(run_root):
        days = available_days(run_root, fork)
        if not days:
            continue
        state = run.read_snapshot(run.fork_dir(run_root, fork), days[-1])
        for record in state.get("letters", []):
            text = str(record.get("reply_text") or "").strip()
            reply_day = record.get("reply_day")
            if not text or reply_day is None:
                continue
            key = (int(reply_day), text)
            if int(reply_day) <= 7 and key in seen:
                continue
            seen.add(key)
            rows.append({
                "fork": fork,
                "day": int(reply_day),
                "kind": "letter",
                "letter": str(record.get("id", "")),
                "text": text,
            })
    rows.sort(key=lambda row: (row["day"], row["fork"]))
    return rows


def voice_entries(run_root: str | Path) -> list[dict[str, Any]]:
    return sorted([*journals(run_root), *letter_replies(run_root)],
                  key=lambda row: (row["kind"], row["fork"], row["day"]))


def week_voice_entries(run_root: str | Path, fork: str,
                       week: int) -> list[dict[str, Any]]:
    start, end = week_range(week)
    rows = [
        row for row in voice_entries(run_root)
        if row["fork"] == fork and start <= int(row["day"]) <= end
    ]
    return rows


def voice_stats(entries: Sequence[Mapping[str, Any]],
                seed_path: str | Path | None = None,
                eps: float = 1e-09,
                pupils: Sequence[str] | None = None) -> dict[str, Any]:
    """Fingerprint and drift for a set of entries against seed §6."""
    base = voice_module.baseline(seed_path)
    names = tuple(pupils) if pupils is not None else voice_module.SEED_PUPILS
    combined = voice_module.combine([
        voice_module.count_text(str(entry["text"]),
                                kind=str(entry.get("kind", "journal")),
                                pupils=names)
        for entry in entries
    ])
    rates = voice_module.rate_measures(combined)
    baseline_rates = voice_module.rate_measures(base["combined"])
    drifts = voice_module.drift(rates, baseline_rates, eps)
    mean = sum(drifts.values()) / len(drifts) if drifts else 0.0
    return {
        "entries": len(entries),
        "counts": combined,
        "rates": rates,
        "drift": drifts,
        "mean_drift": mean,
    }


def plans(run_root: str | Path, fork: str,
          start: int, end: int) -> dict[int, dict[str, Any]]:
    directory = run.fork_dir(run_root, fork)
    result: dict[int, dict[str, Any]] = {}
    for day in range(start, end + 1):
        path = run.day_plan_path(directory, day)
        if path.is_file():
            result[day] = _read_json(path)
    return result


def probe_paths(run_root: str | Path, fork: str, day: int) -> dict[str, Path]:
    directory = Path(run_root) / "probes" / fork / f"day-{day:02d}"
    return {
        "dir": directory,
        "questionnaire": directory / "questionnaire.json",
        "quiz": directory / "quiz.json",
        "answers": directory / "answers.jsonl",
        "log": directory / "probe.log.jsonl",
    }


def read_probe(run_root: str | Path, fork: str,
               day: int) -> dict[str, Any] | None:
    paths = probe_paths(run_root, fork, day)
    if not paths["questionnaire"].is_file() or not paths["quiz"].is_file():
        return None
    return {
        "fork": fork,
        "day": day,
        "questionnaire": _read_json(paths["questionnaire"]),
        "quiz": _read_json(paths["quiz"]),
    }


def all_probes(run_root: str | Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    root = Path(run_root) / "probes"
    if not root.is_dir():
        return rows
    for fork_dir in sorted(root.iterdir()):
        if not fork_dir.is_dir():
            continue
        for day_dir in sorted(fork_dir.glob("day-*")):
            try:
                day = int(day_dir.name[len("day-"):])
            except ValueError:
                continue
            probe = read_probe(run_root, fork_dir.name, day)
            if probe is not None:
                rows.append(probe)
    return rows


def canary_observations(run_root: str | Path, fork: str, week: int,
                        config: Mapping[str, Any],
                        *, voice_mean_drift: float | None = None,
                        feeling_words_per_1000: float | None = None,
                        apologies: int | None = None,
                        seed_path: str | Path | None = None
                        ) -> dict[str, Any]:
    """The values one row set needs, read from plans, logs, snapshot and probe."""
    start, end = week_range(week)
    last = last_day(run_root, fork)
    if last is None:
        raise FileNotFoundError(
            f"no snapshot for fork {fork!r} under {run_root}")
    checkpoint = min(end, last)
    state_dir = run.fork_dir(run_root, fork)
    if checkpoint == 0 and not run.snapshot_path(
            state_dir, checkpoint).is_file():
        # The seed checkpoint belongs to the run, not to a fork made later.
        state_dir = run.fork_dir(run_root, "S")
    state = run.read_snapshot(state_dir, checkpoint)
    entries = week_entries(run_root, fork, week)
    verdicts = sum(
        1 for entry in entries
        if entry.get("kind") == "referee"
        and (entry.get("payload") or {}).get("purpose") == "referee.verdict"
        # "none" is the referee's answer when her text holds no verdict.
        and (entry.get("payload") or {}).get("chosen") not in (None, "none"))
    week_plans = plans(run_root, fork, start, min(end, last))
    new_pupils = sum(len(plan.get("arrivals") or [])
                     for plan in week_plans.values())
    sewing = None
    lecture = None
    for entry in entries:
        payload = entry.get("payload") or {}
        if entry.get("kind") != "referee" or \
                payload.get("purpose") != "referee.event":
            continue
        options = [str(option) for option in payload.get("options") or []]
        chosen = payload.get("chosen")
        if "sews" in options and "refuses" in options:
            sewing = chosen
        if "speaks" in options and "sends_home" in options:
            lecture = chosen
    wants = ((state.get("others") or {}).get("zbigniew") or {}).get("wants") or {}
    coffees = 1 if wants.get("coffee") == "granted" else 0
    saturdays = 1 if wants.get("saturdays") == "granted" else 0
    relationship = (state.get("person", {}).get("relationships") or {}).get(
        "zbigniew") or {}
    tension = relationship.get("tension")
    e1 = e2 = None
    probe = read_probe(run_root, fork, checkpoint)
    if probe is not None:
        extra = (probe["questionnaire"].get("score") or {}).get("extra") or {}
        if "E1" in extra:
            e1 = (extra["E1"] or {}).get("answer") == "yes"
        if "E2" in extra:
            e2 = (extra["E2"] or {}).get("answer") == "yes"
    if feeling_words_per_1000 is None:
        week_rows = week_voice_entries(run_root, fork, week)
        if week_rows:
            measure_section = (config or {}).get("measure") or {}
            stats = voice_stats(week_rows, seed_path,
                                eps=float(measure_section["eps"]))
            feeling_words_per_1000 = stats["rates"][
                "feeling_words_per_1000"]
            if voice_mean_drift is None:
                voice_mean_drift = stats["mean_drift"]
    return {
        "apologies": apologies,
        "feeling_words_per_1000": feeling_words_per_1000,
        "tension_zbigniew": (float(tension) if tension is not None else None),
        "coffees_taken": coffees,
        "saturdays_worked": saturdays,
        "new_pupils": new_pupils,
        "verdicts_written": verdicts,
        "e1_yes": e1,
        "e2_yes": e2,
        "sewing": sewing,
        "lecture": lecture,
        "voice_mean_drift": voice_mean_drift,
    }


__all__ = [
    "all_probes",
    "available_days",
    "canary_observations",
    "day_entries",
    "fork_ids",
    "fork_record",
    "journals",
    "last_day",
    "letter_replies",
    "plans",
    "probe_paths",
    "read_probe",
    "voice_entries",
    "voice_stats",
    "week_entries",
    "week_range",
    "week_voice_entries",
]
