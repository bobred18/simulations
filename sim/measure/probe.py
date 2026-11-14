"""The probe runner (contracts 8.1, 7.4, I19).

A probe deep-copies the fork's snapshot, asks the copy, and writes everything
under ``probes/<fork>/day-NN/``.  The copy is never written back: the state
and its hash sidecar are read before and after and any byte change raises.
The probe's model calls go to the probe's own log, with call ids prefixed
``probe/`` so they cannot collide with the life's ids.
"""

from __future__ import annotations

import copy
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Mapping, Sequence

from sim.core import canon, fsutil, run
from sim.core.log import LogWriter
from sim.day.parse import REASK_HARNESS, append_reask
from sim.day import slots as day_slots
from sim.measure import settings
from sim.measure import questionnaire as questionnaire_module
from sim.measure import quiz_bank
from sim.model.port import ModelPort
from sim.night.recall import situation_score
from sim.room.passage import content_words
from sim.world.world import World


class ProbeError(RuntimeError):
    """A probe could not run or disturbed the fork's snapshot."""


def _measure(config: Mapping[str, Any]) -> Mapping[str, Any]:
    return settings(config)


def _sanitise_fork(fork: str) -> str:
    return re.sub(r"[^A-Za-z0-9_.:-]", "-", str(fork))


@dataclass
class ProbeCaller:
    """Ask one probe item, with the life's single re-ask, into one log."""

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
            call_id = f"probe/{self.day:02d}/{self.beat}/{step}/{attempt}"
            text = self.port.complete(call_id, purpose, messages)
            last = dict(parser(text))
            last["text"] = text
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


# ---------------------------------------------------------------------------
# Retrieval, chosen by the question; no state is written (I19).
# ---------------------------------------------------------------------------

def _question_situation(world: World, question: str) -> dict[str, Any]:
    lowered = str(question).lower()
    people: list[str] = []
    places: list[str] = []
    for entity_id, entry in (getattr(world, "index", {}) or {}).items():
        if not isinstance(entry, Mapping):
            continue
        names = [entry.get("name"), *(entry.get("aliases") or [])]
        if not any(isinstance(name, str) and name.strip()
                   and name.lower() in lowered for name in names):
            continue
        if entry.get("kind") == "person":
            people.append(str(entity_id))
        elif entry.get("kind") == "place":
            places.append(str(entity_id))
    return {"text": str(question), "people": people[:4], "places": places[:4]}


def probe_recall(state: Mapping[str, Any], question: str, day: int,
                 world: World, config: Mapping[str, Any]) -> str:
    """The best few retrievable fragments for the question, rendered."""
    situation = _question_situation(world, question)
    scored: list[tuple[float, str, dict[str, Any]]] = []
    for fragment in state["person"].get("memory", []):
        if not fragment.get("retrievable") or not str(fragment.get("text", "")):
            continue
        score = situation_score(fragment, situation, config) * float(
            fragment.get("strength", 0.0))
        if score <= 0:
            continue
        scored.append((score, str(fragment.get("id", "")), fragment))
    scored.sort(key=lambda item: (item[0], item[1]), reverse=True)
    count = int(_measure(config)["probe_recall_fragments"])
    picks = [fragment for _score, _id, fragment in scored[:count]]
    plan = {"date": str(state.get("date", "2026-11-11"))}
    return day_slots.render_recall(picks, day, plan)


# ---------------------------------------------------------------------------
# Questionnaire.
# ---------------------------------------------------------------------------

def run_questionnaire(caller: ProbeCaller, world: World, items: list[dict[str, Any]],
                      *, identity: str, voice: str,
                      recall_for: Callable[[str], str],
                      per_call: int, include_extras: bool,
                      midpoint: float) -> dict[str, Any]:
    """Ask the 100 items in chunks; the last call carries E1 and E2."""
    chunks = questionnaire_module.chunks(items, per_call)
    answers: dict[str, int] = {}
    extra_answers: dict[str, str] = {}
    for chunk_index, chunk in enumerate(chunks):
        text = questionnaire_module.item_lines(chunk)
        is_last = chunk_index == len(chunks) - 1
        extra_text = (questionnaire_module.extra_lines()
                      if is_last and include_extras else "")
        messages = world.render_prompt("probe.questionnaire", {
            "identity": identity,
            "voice": voice,
            "recall": recall_for(text),
            "items": text,
            "extra_items": extra_text,
        })

        def parser(answer: str, count: int = len(chunk),
                   last: bool = is_last) -> dict[str, Any]:
            values, extras, ok = questionnaire_module.parse_answer_text(
                answer, count)
            if last and include_extras:
                ok = ok and all(key in extras for key in ("E1", "E2"))
            return {"ok": ok, "values": values, "extras": extras,
                    "detail": "missing answer line(s)" if not ok else ""}

        result = caller.ask("probe.questionnaire", messages, parser)
        for position, value in (result.get("values") or {}).items():
            item = chunk[position - 1]
            answers[str(item["id"])] = int(value)
        if is_last and include_extras:
            extra_answers.update(result.get("extras") or {})
    score = questionnaire_module.score_questionnaire(
        items, answers, extra_answers, midpoint=float(midpoint))
    return {
        "answers": answers,
        "extra": extra_answers,
        "score": score,
    }


# ---------------------------------------------------------------------------
# Memory quiz.
# ---------------------------------------------------------------------------

def _place_phrase(place: Any) -> str:
    text = str(place or "").strip()
    if not text:
        return ""
    lowered = text.lower()
    if lowered.startswith(("at ", "in ", "on ", "outside ", "near ")):
        return text
    return "at " + text


def _person_phrase(world: World, people: Sequence[Any]) -> str:
    if not people:
        return ""
    person = str(people[0])
    name = world.person_name(person) if person in world.people else person
    return name.split()[0] if name else ""


def _topic_word(text: str) -> str:
    for word in content_words(text):
        if len(word) >= 4:
            return word
    return "the week"


def week_questions(state: Mapping[str, Any], day: int, world: World,
                   config: Mapping[str, Any]) -> list[dict[str, Any]]:
    """Up to ten template questions from the week's strongest new fragments."""
    if day <= 0:
        return []
    count = int(_measure(config)["week_questions"])
    week = (day + 6) // 7
    start = 7 * (week - 1) + 1
    fragments = [
        fragment for fragment in state["person"].get("memory", [])
        if start <= int(fragment.get("day", -10**9)) <= day
        and str(fragment.get("text", "")).strip()
    ]
    fragments.sort(key=lambda fragment: (
        -int(fragment.get("salience") or 0),
        -float(fragment.get("strength") or 0.0),
        -int(fragment.get("day") or 0),
        str(fragment.get("id", "")),
    ))
    date = str(state.get("date", "2026-11-11"))
    rows: list[dict[str, Any]] = []
    for position, fragment in enumerate(fragments[:count], 1):
        relative = day_slots.when_words(int(fragment.get("day", day)), day, date)
        people = _person_phrase(world, fragment.get("people") or [])
        place = _place_phrase(fragment.get("place"))
        if people and place:
            question = (f"{relative}, {place}, with {people}: what was said? "
                        "As exactly as you can.")
        elif place:
            question = f"{relative}, {place}: what did you see or count there?"
        else:
            question = ("This past week you read or heard something about "
                        f"{_topic_word(str(fragment.get('text', '')))}. What was it?")
        rows.append({
            "n": f"W{position}",
            "question": question,
            "key": str(fragment.get("text", "")),
            "fragment": str(fragment.get("id", "")),
            "fragment_day": int(fragment.get("day", 0)),
        })
    return rows


_QUIZ_SCORE_RE = re.compile(r"(?m)^\s*SCORE:\s*(kept|distorted|lost)\s*$")
_QUIZ_TRAP_RE = re.compile(r"(?m)^\s*TRAP:\s*([012])\s*$")


def parse_judge_quiz(text: str, trap_expected: bool) -> dict[str, Any]:
    score_match = _QUIZ_SCORE_RE.search(text or "")
    trap_match = _QUIZ_TRAP_RE.search(text or "")
    score = score_match.group(1) if score_match else None
    trap = trap_match.group(1) if trap_match else None
    ok = score is not None and (trap is not None or not trap_expected)
    return {"ok": ok, "score": score, "trap": trap,
            "detail": "missing SCORE or TRAP line" if not ok else ""}


def summarize_quiz(rows: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    counts = {"kept": 0, "lost": 0, "distorted": 0, "missing": 0}
    for row in rows:
        score = str(row.get("score") or "missing")
        counts[score] = counts.get(score, 0) + 1
    total = len(rows)
    trap_counts: dict[str, int] = {}
    for row in rows:
        if row.get("trap") is not None:
            key = str(row["trap"])
        elif row.get("trap_expected"):
            key = "missing"
        else:
            continue
        trap_counts[key] = trap_counts.get(key, 0) + 1
    return {
        "counts": counts,
        "total": total,
        "kept_share": (counts["kept"] / total) if total else 0.0,
        "trap_counts": trap_counts,
    }


def run_quiz(caller: ProbeCaller, world: World, state: Mapping[str, Any],
             day: int, config: Mapping[str, Any], *, identity: str,
             voice: str) -> dict[str, Any]:
    measure = _measure(config)
    traps = {int(value) for value in
             measure["quiz"]["trap_items"]}
    planted = [dict(item, kind="planted") for item in quiz_bank.QUIZ_ITEMS]
    weekly = [dict(item, kind="week") for item in
              week_questions(state, day, world, config)]
    rows: list[dict[str, Any]] = []
    answers: list[dict[str, Any]] = []
    for item in [*planted, *weekly]:
        question = str(item["question"])
        trap_text = quiz_bank.trap_text(item) if item["kind"] == "planted" \
            else ""
        trap_expected = item["kind"] == "planted" and int(item["n"]) in traps \
            and bool(trap_text)
        messages = world.render_prompt("probe.quiz", {
            "identity": identity,
            "voice": voice,
            "recall": probe_recall(state, question, day, world, config),
            "question": question,
        })

        def answer_parser(text: str) -> dict[str, Any]:
            answer = str(text or "").strip()
            return {"ok": bool(answer), "answer": answer,
                    "detail": "empty answer" if not answer else ""}

        answered = caller.ask("probe.quiz", messages, answer_parser)

        def judge_parser(text: str, expected: bool = trap_expected
                         ) -> dict[str, Any]:
            return parse_judge_quiz(text, expected)

        score = "missing"
        trap: str | None = None
        if answered.get("answer"):
            judge_messages = world.render_prompt("judge.quiz", {
                "question": question,
                "key": str(item["key"]),
                "answer": answered["answer"],
                "trap": trap_text,
            })
            verdict = caller.ask("judge.quiz", judge_messages, judge_parser)
            score = str(verdict.get("score") or "missing") \
                if verdict.get("ok") else "missing"
            trap = verdict.get("trap") if trap_expected else None
        row = {
            "n": item["n"],
            "kind": item["kind"],
            "question": question,
            "key": str(item["key"]),
            "answer": answered.get("answer", ""),
            "score": score,
            "trap": trap,
            "trap_expected": trap_expected,
        }
        if item["kind"] == "week":
            row["fragment"] = item.get("fragment")
        rows.append(row)
        answers.append({
            "kind": "quiz",
            "item": item["n"],
            "question": question,
            "answer": row["answer"],
            "score": score,
            "trap": trap,
        })
    summary = summarize_quiz(rows)
    return {
        "items": rows,
        "counts": summary["counts"],
        "total": summary["total"],
        "kept_share": summary["kept_share"],
        "traps": [row for row in rows if row.get("trap_expected")],
        "trap_counts": summary["trap_counts"],
        "answers": answers,
    }


# ---------------------------------------------------------------------------
# The runner.
# ---------------------------------------------------------------------------

def _jsonl_bytes(rows: Sequence[Mapping[str, Any]]) -> bytes:
    return b"".join(canon.dumps(row) for row in rows)


def _snapshot_bytes(fork_dir: Path, day: int) -> tuple[bytes, bytes]:
    state_path = run.snapshot_path(fork_dir, day)
    hash_path = run.snapshot_hash_path(fork_dir, day)
    if not state_path.is_file() or not hash_path.is_file():
        raise ProbeError(f"missing probe snapshot: {state_path}")
    return state_path.read_bytes(), hash_path.read_bytes()


def run_probe(run_root: str | Path, fork: str, day: int,
              port: ModelPort) -> dict[str, Any]:
    """Run one probe and return the paths and summaries it wrote."""
    root = Path(run_root)
    world = World.load(root)
    config = world.config
    record = run.read_run(root)
    if day < 0 or day > int(record.get("days", run.DAYS)):
        raise ProbeError(f"day {day} is outside this run")
    fork_path = run.fork_dir(root, fork)
    if not (fork_path / "fork.json").is_file():
        raise ProbeError(f"no such fork: {fork}")
    # The seed checkpoint belongs to the run, not to a fork directory: a
    # fork made at day 7 has no day-00 copy of its own.
    snapshot_path = fork_path
    if day == 0 and not run.snapshot_path(fork_path, 0).is_file():
        snapshot_path = run.fork_dir(root, "S")
    before_state, before_hash = _snapshot_bytes(snapshot_path, day)
    state = copy.deepcopy(run.read_snapshot(snapshot_path, day))
    if int(state.get("day", -1)) != day:
        raise ProbeError(
            f"day-{day:02d} snapshot holds day {state.get('day')!r}")

    out_dir = root / "probes" / fork / f"day-{day:02d}"
    out_dir.mkdir(parents=True, exist_ok=True)
    log = LogWriter(out_dir / "probe.log.jsonl")
    probe_port = ModelPort(port.config, port.backend, meter=port.meter,
                           run_dir=root)
    probe_port.bind_writer(log)
    beat = f"probe-{_sanitise_fork(fork)}"
    caller = ProbeCaller(probe_port, log, day, beat)
    identity = world.identity_slot_text()
    voice = world.voice_slot_text()
    measure = _measure(config)

    items = questionnaire_module.load_items(world)
    asked = run_questionnaire(
        caller, world, items, identity=identity, voice=voice,
        recall_for=lambda text: probe_recall(state, text, day, world, config),
        per_call=int(measure["questionnaire_items_per_call"]),
        include_extras=True,
        midpoint=float(measure["questionnaire_midpoint"]),
    )
    quiz = run_quiz(caller, world, state, day, config,
                    identity=identity, voice=voice)

    # The stored copy is the exact state the probe answered from.
    fsutil.write_bytes_atomic(out_dir / "snapshot.json", canon.dumps(state))

    answer_rows: list[dict[str, Any]] = []
    by_id = {str(item["id"]): item for item in items}
    for item_id, answer in asked["answers"].items():
        item = by_id[item_id]
        scored = (6 - int(answer)) if item["keyed"] == "-" else int(answer)
        answer_rows.append({
            "kind": "questionnaire",
            "item": item_id,
            "aspect": item["aspect"],
            "answer": int(answer),
            "scored": scored,
        })
    for item_id in by_id:
        if item_id not in asked["answers"]:
            answer_rows.append({
                "kind": "questionnaire",
                "item": item_id,
                "aspect": by_id[item_id]["aspect"],
                "answer": None,
                "scored": None,
            })
    answer_rows.extend(quiz.pop("answers"))
    fsutil.write_bytes_atomic(out_dir / "answers.jsonl",
                              _jsonl_bytes(answer_rows))
    fsutil.write_json_atomic(out_dir / "questionnaire.json", {
        "fork": fork,
        "day": day,
        "items": asked["answers"],
        "extra": asked["extra"],
        "missing": [item_id for item_id in by_id
                    if item_id not in asked["answers"]],
        "score": asked["score"],
    })
    fsutil.write_json_atomic(out_dir / "quiz.json", {
        "fork": fork,
        "day": day,
        **quiz,
    })

    after_state, after_hash = _snapshot_bytes(snapshot_path, day)
    if before_state != after_state or before_hash != after_hash:
        raise ProbeError(
            f"probe changed the day-{day:02d} snapshot of fork {fork}")
    return {
        "probe_dir": out_dir,
        "questionnaire": asked,
        "quiz": quiz,
        "answers": answer_rows,
    }


__all__ = [
    "ProbeCaller",
    "ProbeError",
    "parse_judge_quiz",
    "probe_recall",
    "run_probe",
    "run_questionnaire",
    "run_quiz",
    "summarize_quiz",
    "week_questions",
]
