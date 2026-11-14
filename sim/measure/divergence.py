"""Divergence, the noise floor and the attractor distance (contracts 8.3).

Every function takes texts so the fixtures in the tests can work the numbers
by hand.  The run-level helpers live in ``sources`` and only feed these
functions.
"""

from __future__ import annotations

from typing import Any, Iterable, Mapping, Sequence

from sim.measure.distance import d_lex


def pairwise(texts: Sequence[str], corpus: Sequence[str],
             index: Mapping[str, Any] | None = None) -> list[dict[str, Any]]:
    """Every unordered pair's d_lex, in index order."""
    rows: list[dict[str, Any]] = []
    for first in range(len(texts)):
        for second in range(first + 1, len(texts)):
            rows.append({
                "i": first,
                "j": second,
                "d": d_lex(texts[first], texts[second], corpus, index),
            })
    return rows


def pairwise_mean(texts: Sequence[str], corpus: Sequence[str],
                  index: Mapping[str, Any] | None = None) -> float | None:
    rows = pairwise(texts, corpus, index)
    if not rows:
        return None
    return sum(row["d"] for row in rows) / len(rows)


def curve(journals_by_day: Mapping[int, Sequence[str]],
          corpus: Sequence[str] | None = None,
          index: Mapping[str, Any] | None = None,
          from_day: int = 8) -> list[dict[str, Any]]:
    """Mean pairwise d_lex among the forks' journals, each day from 8 on."""
    all_texts = [
        text
        for day in sorted(journals_by_day)
        for text in journals_by_day[day]
    ]
    reference = list(corpus) if corpus is not None else all_texts
    result: list[dict[str, Any]] = []
    for day in sorted(journals_by_day):
        if day < from_day:
            continue
        texts = list(journals_by_day[day])
        value = pairwise_mean(texts, reference, index)
        if value is None:
            continue
        result.append({"day": day, "n": len(texts), "d": value})
    return result


def floor(a_texts: Sequence[str], b_texts: Sequence[str],
          corpus: Sequence[str] | None = None,
          index: Mapping[str, Any] | None = None) -> list[dict[str, Any]]:
    """d_lex for the named twin pair, day by day; ``[]`` when none line up."""
    reference = list(corpus) if corpus is not None else [
        *a_texts, *b_texts]
    rows: list[dict[str, Any]] = []
    for first, second in zip(a_texts, b_texts):
        rows.append({"d": d_lex(first, second, reference, index)})
    return rows


def floor_mean(a_texts: Sequence[str], b_texts: Sequence[str],
               corpus: Sequence[str] | None = None,
               index: Mapping[str, Any] | None = None) -> float | None:
    rows = floor(a_texts, b_texts, corpus, index)
    if not rows:
        return None
    return sum(row["d"] for row in rows) / len(rows)


def attractor_distance(texts: Sequence[str], cold_diaries: Sequence[str],
                       corpus: Sequence[str] | None = None,
                       index: Mapping[str, Any] | None = None
                       ) -> list[dict[str, Any]]:
    """Mean d_lex from each text to the cold diaries."""
    reference = list(corpus) if corpus is not None else [
        *texts, *cold_diaries]
    rows: list[dict[str, Any]] = []
    for position, text in enumerate(texts):
        values = [d_lex(text, cold, reference, index)
                  for cold in cold_diaries]
        rows.append({
            "i": position,
            "d": sum(values) / len(values) if values else None,
            "to_cold": values,
        })
    return rows


def same_stimulus(replies: Sequence[str], reference_text: str,
                  corpus: Sequence[str] | None = None,
                  index: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """The clean measure: the replies pairwise and each against one text."""
    reference = list(corpus) if corpus is not None else [
        *replies, reference_text]
    pairs = pairwise(replies, reference, index)
    against = [d_lex(reply, reference_text, reference, index)
               for reply in replies]
    return {
        "pairwise": pairs,
        "pairwise_mean": (
            sum(row["d"] for row in pairs) / len(pairs) if pairs else None),
        "against_reference": against,
        "against_reference_mean": (
            sum(against) / len(against) if against else None),
    }


def mean(values: Iterable[float]) -> float | None:
    kept = [float(value) for value in values]
    if not kept:
        return None
    return sum(kept) / len(kept)


__all__ = [
    "attractor_distance",
    "curve",
    "floor",
    "floor_mean",
    "mean",
    "pairwise",
    "pairwise_mean",
    "same_stimulus",
]
