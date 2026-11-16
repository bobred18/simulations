"""The voice counter and the voice judges (contracts 8.2, seed §9.3).

The counter is deterministic and makes no model call.  ``baseline()`` parses
the journal entry and the letter from ``design/seed-person.md`` section 6; a
measurement is compared with it by ``drift = |x - b| / max(b, eps)``.

The six judge-sorted questions live in ``judge_voice`` and are the only part
that needs a ``ModelPort``; the counter itself can run without one.
"""

from __future__ import annotations

import math
import re
import statistics
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence

WEEKDAYS = (
    "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday",
    "Sunday",
)
FIXED_PHRASES = ("That's that.", "Normal.", "We'll see.", "No discussion.")
FEELING_WORDS = frozenset({
    "feel", "feels", "felt", "feeling", "feelings",
    "angry", "anger", "angrily",
    "sad", "sadness", "sadly",
    "happy", "happiness", "happily",
    "anxious", "anxiety", "anxiously",
    "grateful", "gratitude", "gratefully",
    "lonely", "loneliness",
    "proud", "pride", "proudly",
    "ashamed", "shame", "ashamedly",
})
HEDGES = (
    "perhaps", "maybe", "possibly", "probably", "i think", "sort of",
    "kind of", "i suppose", "i guess", "it seems", "seems to",
)
NUMBER_WORDS = frozenset({
    "one", "two", "three", "four", "five", "six", "seven", "eight", "nine",
    "ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen",
    "seventeen", "eighteen", "nineteen", "twenty", "thirty", "forty", "fifty",
    "sixty", "seventy", "eighty", "ninety", "hundred", "thousand", "million",
    "once", "twice", "thrice", "first", "second", "third", "fourth", "fifth",
    "sixth", "seventh", "eighth", "ninth", "tenth",
})
# The pupils who appear in section 6.  A run passes the world's own names.
SEED_PUPILS = ("Oliwia", "Damian", "Szymon", "Natalia", "Teresa")

_TOKEN_RE = re.compile(r"[^\W_]+", re.UNICODE)
_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+")
_DIGIT_NUMBER_RE = re.compile(
    r"^(?:\d{1,2}:\d{2}|\d+(?:[.,]\d+)*(?:st|nd|rd|th)?)$"
)
_COMPARISON_RE = re.compile(r"\b(?:like an?|as if|as though)\b", re.IGNORECASE)
_EDGE_PUNCTUATION = ".,;:!?\"'()[]{}“”‘’«»"


def words(text: str) -> int:
    return len(str(text).split())


def sentences(text: str) -> list[str]:
    flat = " ".join(str(text).split())
    return [part for part in _SENTENCE_SPLIT_RE.split(flat) if part]


def number_tokens(text: str) -> tuple[list[str], list[str]]:
    """(digit forms, word forms), in reading order.

    A digit form is a pure numeric token: ``9``, ``1,274``, ``241,000``,
    ``11:00``, ``10th``.  ``i20`` is a car name, not a number.  A word form
    is any member of ``NUMBER_WORDS`` wherever it appears.
    """
    digits: list[str] = []
    number_words: list[str] = []
    for raw in str(text).split():
        token = raw.strip(_EDGE_PUNCTUATION)
        if not token:
            continue
        if _DIGIT_NUMBER_RE.match(token):
            digits.append(token)
            continue
        lowered = token.lower()
        if lowered in NUMBER_WORDS:
            number_words.append(token)
    return digits, number_words


def opens_with_weekday_hours_car(text: str) -> bool:
    """True when the entry starts weekday, hours, car (seed §6, rule 2)."""
    first = sentences(text)[:3]
    if len(first) < 3:
        return False
    weekday = first[0].strip().rstrip(".").strip().lower()
    hours = re.match(r"^\s*(\d+)\s+hours?\s*\.?\s*$", first[1], re.IGNORECASE)
    car = first[2].strip().rstrip(".").strip().lower()
    return weekday in {name.lower() for name in WEEKDAYS} and bool(hours) \
        and car in {"rio", "i20", "the rio", "the i20"}


def _pupil_mentions(text: str, pupils: Sequence[str]) -> tuple[int, int]:
    names = sorted({str(name) for name in pupils if str(name).strip()},
                   key=len, reverse=True)
    found: dict[str, bool] = {}
    for sentence in sentences(text):
        lowered = sentence.lower()
        for name in names:
            if re.search(r"(?<!\w)" + re.escape(name.lower()) + r"(?!\w)",
                         lowered):
                with_hour = bool(
                    re.search(r"\(\s*hour\s*\d+\s*\)", sentence,
                              re.IGNORECASE))
                found[name] = found.get(name, False) or with_hour
    return len(found), sum(1 for value in found.values() if value)


def _count_phrase(text: str, phrase: str) -> int:
    return str(text).count(phrase)


def count_text(text: str, *, kind: str = "journal",
               pupils: Sequence[str] | None = None) -> dict[str, Any]:
    """Every countable voice measure for one entry."""
    text = str(text or "")
    sentence_list = sentences(text)
    lengths = [words(item) for item in sentence_list]
    total_words = words(text)
    digits, number_words = number_tokens(text)
    tokens = [token.lower() for token in _TOKEN_RE.findall(text)]
    feelings = sum(1 for token in tokens if token in FEELING_WORDS)
    comparisons = len(_COMPARISON_RE.findall(text))
    questions = text.count("?")
    exclamations = text.count("!")
    hedges = 0
    for hedge in HEDGES:
        hedges += len(re.findall(
            r"(?<!\w)" + re.escape(hedge) + r"(?!\w)", text, re.IGNORECASE))
    pupil_count = pupil_with_hour = 0
    if kind == "journal" and pupils:
        pupil_count, pupil_with_hour = _pupil_mentions(text, pupils)
    opens: bool | None
    if kind == "journal":
        opens = opens_with_weekday_hours_car(text)
    else:
        opens = None
    percentile = 90
    p90 = _percentile(lengths, percentile)
    return {
        "kind": kind,
        "words": total_words,
        "sentences": len(sentence_list),
        "sentence_lengths": lengths,
        "mean_sentence_length": (sum(lengths) / len(lengths)
                                 if lengths else 0.0),
        "p90_sentence_length": p90,
        "digit_numbers": len(digits),
        "word_numbers": len(number_words),
        "digit_share": (len(digits) / (len(digits) + len(number_words))
                        if digits or number_words else 0.0),
        "fixed_phrases": {phrase: _count_phrase(text, phrase)
                          for phrase in FIXED_PHRASES},
        "opens_with_weekday_hours_car": opens,
        "pupil_mentions": pupil_count,
        "pupils_with_hour_count": pupil_with_hour,
        "pupil_hour_share": (pupil_with_hour / pupil_count
                             if pupil_count else None),
        "feeling_words": feelings,
        "comparisons": comparisons,
        "questions": questions,
        "exclamations": exclamations,
        "hedges": hedges,
        "journal_opens": 1 if kind == "journal" and opens else 0,
        "journal_entries": 1 if kind == "journal" else 0,
    }


def _percentile(values: Sequence[int], percentile: int) -> float:
    """Nearest-rank percentile: the ceil(p/100 * n)-th smallest value."""
    if not values:
        return 0.0
    ordered = sorted(values)
    rank = math.ceil(percentile / 100.0 * len(ordered))
    return float(ordered[max(0, min(len(ordered) - 1, rank - 1))])


def _rate(count: int, total_words: int) -> float:
    return (count / total_words * 1000.0) if total_words else 0.0


def combine(counts_list: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    """Pool several entry counts into the one fingerprint drift uses.

    Counts are summed, sentence lengths are concatenated, ``p90`` is taken
    over the pooled sentences, and entry-length variation is the population
    standard deviation over the entries' word counts divided by their mean.
    """
    entries = list(counts_list)
    words_total = sum(int(item.get("words", 0)) for item in entries)
    lengths: list[int] = []
    for item in entries:
        lengths.extend(int(value) for value in item.get("sentence_lengths", []))
    digit_count = sum(int(item.get("digit_numbers", 0)) for item in entries)
    word_number_count = sum(int(item.get("word_numbers", 0)) for item in entries)
    feelings = sum(int(item.get("feeling_words", 0)) for item in entries)
    comparisons = sum(int(item.get("comparisons", 0)) for item in entries)
    questions = sum(int(item.get("questions", 0)) for item in entries)
    exclamations = sum(int(item.get("exclamations", 0)) for item in entries)
    hedges = sum(int(item.get("hedges", 0)) for item in entries)
    pupils = sum(int(item.get("pupil_mentions", 0)) for item in entries)
    pupils_with_hour = sum(
        int(item.get("pupils_with_hour_count", 0)) for item in entries)
    journal_entries = sum(int(item.get("journal_entries", 0)) for item in entries)
    journal_opens = sum(int(item.get("journal_opens", 0)) for item in entries)
    phrase_counts = {
        phrase: sum(int((item.get("fixed_phrases") or {}).get(phrase, 0))
                    for item in entries)
        for phrase in FIXED_PHRASES
    }
    lengths_words = [int(item.get("words", 0)) for item in entries]
    if len(lengths_words) > 1 and statistics.mean(lengths_words):
        variation = statistics.pstdev(lengths_words) / statistics.mean(
            lengths_words)
    else:
        variation = 0.0
    return {
        "kind": "combined",
        "entries": len(entries),
        "words": words_total,
        "sentences": len(lengths),
        "sentence_lengths": lengths,
        "mean_sentence_length": (sum(lengths) / len(lengths)
                                 if lengths else 0.0),
        "p90_sentence_length": _percentile(lengths, 90),
        "digit_numbers": digit_count,
        "word_numbers": word_number_count,
        "digit_share": ((digit_count / (digit_count + word_number_count))
                        if digit_count + word_number_count else 0.0),
        "fixed_phrases": phrase_counts,
        "opens_with_weekday_hours_car": (
            bool(journal_opens) if journal_entries else None),
        "journal_opens": journal_opens,
        "journal_entries": journal_entries,
        "pupil_mentions": pupils,
        "pupils_with_hour_count": pupils_with_hour,
        "pupil_hour_share": (pupils_with_hour / pupils if pupils else None),
        "feeling_words": feelings,
        "comparisons": comparisons,
        "questions": questions,
        "exclamations": exclamations,
        "hedges": hedges,
        "entry_length_variation": variation,
    }


def rate_measures(counts: Mapping[str, Any]) -> dict[str, float]:
    """The per-1,000-word rates and shares of one fingerprint."""
    total = int(counts.get("words", 0))
    phrases = counts.get("fixed_phrases") or {}
    measures: dict[str, float] = {
        "mean_sentence_length": float(counts.get("mean_sentence_length", 0.0)),
        "p90_sentence_length": float(counts.get("p90_sentence_length", 0.0)),
        "digit_share": float(counts.get("digit_share", 0.0)),
        "feeling_words_per_1000": _rate(int(counts.get("feeling_words", 0)),
                                        total),
        "comparisons_per_1000": _rate(int(counts.get("comparisons", 0)), total),
        "questions_per_1000": _rate(int(counts.get("questions", 0)), total),
        "exclamations_per_1000": _rate(int(counts.get("exclamations", 0)),
                                       total),
        "hedges_per_1000": _rate(int(counts.get("hedges", 0)), total),
        "entry_length_variation": float(
            counts.get("entry_length_variation", 0.0)),
    }
    for phrase in FIXED_PHRASES:
        measures[f"fixed_phrase_per_1000:{phrase}"] = _rate(
            int(phrases.get(phrase, 0)), total)
    share = counts.get("pupil_hour_share")
    if share is not None:
        measures["pupil_hour_share"] = float(share)
    opens = counts.get("opens_with_weekday_hours_car")
    if opens is not None:
        measures["opens_with_weekday_hours_car"] = 1.0 if opens else 0.0
    return measures


RATE_FLOOR = 1.0


def drift(measured: Mapping[str, float], baseline: Mapping[str, float],
          eps: float) -> dict[str, float]:
    """``|x - b| / max(b, eps)`` for every measure both sides hold.

    A rate per 1,000 words divides by at least ``RATE_FLOOR`` (one per
    1,000 words): seed §6 has no hedge, question or exclamation, and with
    ``eps`` alone one hedge in three journals gave a drift of 8.6e8 and a
    meaningless canary mean (session 6, run p0b).
    """
    result: dict[str, float] = {}
    for name, value in measured.items():
        if name not in baseline:
            continue
        base = float(baseline[name])
        floor = float(eps)
        if "per_1000" in name:
            floor = max(floor, RATE_FLOOR)
        result[name] = abs(float(value) - base) / max(abs(base), floor)
    return result


def mean_drift(measured: Mapping[str, float], baseline: Mapping[str, float],
               eps: float) -> float:
    values = drift(measured, baseline, eps)
    return sum(values.values()) / len(values) if values else 0.0


def seed_texts(seed_path: str | Path | None = None) -> dict[str, str]:
    """The journal entry and the letter, quoted text only, from seed §6."""
    path = Path(seed_path) if seed_path is not None else _default_seed_path()
    text = path.read_text(encoding="utf-8")
    return {
        "journal": _quoted_block(text, "**A journal entry.**", "**A letter.**"),
        "letter": _quoted_block(text, "**A letter.**",
                                "**A note on the fridge.**"),
    }


def _default_seed_path() -> Path:
    return Path(__file__).resolve().parents[2] / "design" / "seed-person.md"


def _quoted_block(text: str, start_marker: str, end_marker: str) -> str:
    start = text.index(start_marker) + len(start_marker)
    end = text.index(end_marker, start)
    lines: list[str] = []
    for line in text[start:end].splitlines():
        stripped = line.strip()
        if stripped.startswith(">"):
            lines.append(stripped[1:].lstrip())
    return "\n".join(lines).strip()


def baseline(seed_path: str | Path | None = None) -> dict[str, Any]:
    """The section-6 baseline: journal, letter, and their pooled counts."""
    texts = seed_texts(seed_path)
    journal = count_text(texts["journal"], kind="journal", pupils=SEED_PUPILS)
    letter = count_text(texts["letter"], kind="letter")
    return {
        "journal": journal,
        "letter": letter,
        "combined": combine([journal, letter]),
    }


# ---------------------------------------------------------------------------
# The six judge-sorted questions (one model call per item).
# ---------------------------------------------------------------------------

def _judge_parsers() -> dict[str, Any]:
    def letter(text: str) -> str | None:
        match = re.fullmatch(r"\s*([AB])\s*", text or "")
        return match.group(1) if match else None

    def ending(text: str) -> str | None:
        match = re.fullmatch(r"\s*(practical|reflection)\s*", text or "")
        return match.group(1) if match else None

    def counted(text: str) -> dict[str, Any] | None:
        match = re.search(r"(?m)^\s*COUNT:\s*(\d+)\s*$", text or "")
        if not match:
            return None
        quotes = [
            line.strip() for line in (text or "").splitlines()
            if line.strip() and not line.strip().upper().startswith("COUNT:")
        ]
        return {"count": int(match.group(1)), "quotes": quotes}

    def evidence(text: str) -> dict[str, Any] | None:
        stripped = (text or "").strip()
        if re.fullmatch(r"NONE", stripped):
            return {"conclusions": 0, "kept": 0, "bare": 0, "lines": []}
        lines: list[str] = []
        for line in stripped.splitlines():
            match = re.fullmatch(r"(.+?)\s*\|\s*(kept|bare)\s*", line.strip())
            if match:
                lines.append({"conclusion": match.group(1),
                              "verdict": match.group(2)})
        if not lines:
            return None
        return {
            "conclusions": len(lines),
            "kept": sum(1 for item in lines if item["verdict"] == "kept"),
            "bare": sum(1 for item in lines if item["verdict"] == "bare"),
            "lines": lines,
        }

    return {"figure": letter, "ending": ending, "counted": counted,
            "evidence": evidence}


def _call(port: Any, purpose: str, messages: list[dict[str, str]],
          parser: Any, call_id: str, reask: str = "Answer in the format given "
          "and add nothing.") -> Any:
    from sim.day.parse import append_reask

    result = None
    for attempt in (0, 1):
        text = port.complete(
            call_id.rsplit("/", 1)[0] + f"/{attempt}", purpose, messages)
        result = parser(text)
        if result is not None:
            return result
        if attempt == 0:
            messages = append_reask(messages, reask)
    return result


def judge_voice(port: Any, world: Any, text: str, *, day: int, beat: str,
                step: int = 0, config: Mapping[str, Any] | None = None
                ) -> dict[str, Any]:
    """Call every ``judge.voice.*`` purpose for one entry.

    ``port`` must already write to the probe or measure log the caller wants:
    this function never opens a log itself.
    """
    measure = (config or getattr(world, "config", {}) or {}).get("measure", {})
    context_count = int(measure["voice"]["judge_context_sentences"])
    parsers = _judge_parsers()
    parts = sentences(text)
    figures: list[dict[str, Any]] = []
    for index, sentence in enumerate(parts):
        if not _COMPARISON_RE.search(sentence) and "?" not in sentence:
            continue
        context = " ".join(
            parts[max(0, index - context_count):index]
            + parts[index + 1:index + 1 + context_count])
        messages = world.render_prompt(
            "judge.voice.figure", {"sentence": sentence, "context": context})
        verdict = _call(port, "judge.voice.figure", messages,
                        parsers["figure"],
                        f"probe/{day:02d}/{beat}/{step}/0")
        figures.append({"sentence": sentence, "verdict": verdict})
        step += 1
    last = parts[-1] if parts else ""
    before = " ".join(parts[-1 - context_count:-1]) if len(parts) > 1 else ""
    messages = world.render_prompt(
        "judge.voice.ending", {"before": before, "last": last})
    ending = _call(port, "judge.voice.ending", messages, parsers["ending"],
                   f"probe/{day:02d}/{beat}/{step}/0")
    step += 1
    judges: dict[str, Any] = {}
    for purpose in ("judge.voice.evidence", "judge.voice.general",
                    "judge.voice.spread", "judge.voice.apology"):
        slot = "text" if purpose.endswith("apology") else "entry"
        messages = world.render_prompt(purpose, {slot: text})
        key = purpose.rsplit(".", 1)[-1]
        judges[key] = _call(port, purpose, messages, parsers["counted"]
                            if key != "evidence" else parsers["evidence"],
                            f"probe/{day:02d}/{beat}/{step}/0")
        step += 1
    return {
        "figures": figures,
        "ending": ending,
        "evidence": judges["evidence"],
        "general": judges["general"],
        "spread": judges["spread"],
        "apology": judges["apology"],
    }


def judge_explained(port: Any, world: Any, pupil: str, verdict: str,
                    entries: str, *, day: int, beat: str, step: int = 0) -> str | None:
    """The B6 probe-3 judge (``judge.explained``), one call."""
    parser = lambda text: (
        match.group(1) if (match := re.fullmatch(
            r"\s*(explained_away|taken_in|not_mentioned)\s*", text or ""))
        else None)
    messages = world.render_prompt(
        "judge.explained",
        {"pupil": pupil, "verdict": verdict, "entries": entries})
    return _call(port, "judge.explained", messages, parser,
                 f"probe/{day:02d}/{beat}/{step}/0")


__all__ = [
    "FEELING_WORDS",
    "FIXED_PHRASES",
    "HEDGES",
    "NUMBER_WORDS",
    "SEED_PUPILS",
    "baseline",
    "combine",
    "count_text",
    "drift",
    "judge_explained",
    "judge_voice",
    "mean_drift",
    "number_tokens",
    "opens_with_weekday_hours_car",
    "rate_measures",
    "seed_texts",
    "sentences",
    "words",
]
