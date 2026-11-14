"""Lexical distance for contracts 8.4.

``d_lex`` is one minus the cosine of TF-IDF vectors over content-word
unigrams and bigrams.  The rules, stated here so a fixture can be worked by
hand:

* text is lower-cased; tokens are the lower-case content words of
  :func:`sim.room.passage.content_words` (the fixed English stop list);
* town people and places from ``index.json`` are replaced, before counting,
  by the single tokens ``person`` and ``place``; longer names win;
* a document vector holds each unigram and each adjacent content-word bigram
  as one key, with its raw count as term frequency;
* IDF is smoothed: ``idf(term) = ln((N + 1) / (df + 1)) + 1`` where ``N`` is
  ``len(corpus)`` and ``df`` counts the corpus texts holding the term;
* cosine similarity is the dot product over the product of the two vector
  norms, and ``d_lex = 1 - cosine``.  Two empty texts are 0.0; one empty text
  is 1.0 because their vectors share nothing.

``distance(kind, a, b, **ctx)`` is the one entry point so an embedding
measure can be added later beside ``lex`` and ``hab``.
"""

from __future__ import annotations

import math
import re
from typing import Any, Iterable, Mapping, Sequence

from sim.room import habituation
from sim.room.passage import content_words

_IDF_SMOOTHING = 1.0
_ROUND = 12


def _index_entries(index: Mapping[str, Any] | None) -> list[tuple[str, str]]:
    """(surface form, mask) for every person and place name and alias."""
    entries: list[tuple[str, str]] = []
    for entry in (index or {}).values():
        if not isinstance(entry, Mapping):
            continue
        kind = entry.get("kind")
        if kind == "person":
            mask = "person"
        elif kind == "place":
            mask = "place"
        else:
            continue
        names = [entry.get("name"), *(entry.get("aliases") or [])]
        for name in names:
            if isinstance(name, str) and name.strip():
                entries.append((name.strip().lower(), mask))
    # Longest first so "Nowa Sól" is not partly eaten by "Nowa".
    entries.sort(key=lambda pair: (-len(pair[0]), pair[0]))
    return entries


def mask_names(text: str, index: Mapping[str, Any] | None) -> str:
    """Replace town person and place names with ``person`` / ``place``."""
    masked = str(text).lower()
    for name, mask in _index_entries(index):
        pattern = re.compile(r"(?<!\w)" + re.escape(name) + r"(?!\w)")
        masked = pattern.sub(f" {mask} ", masked)
    return masked


def terms(text: str, index: Mapping[str, Any] | None = None) -> list[str]:
    """Content-word unigrams followed by adjacent content-word bigrams."""
    words = content_words(mask_names(text, index))
    unigrams = list(words)
    bigrams = [f"{words[i]} {words[i + 1]}" for i in range(len(words) - 1)]
    return unigrams + bigrams


def _counts(terms_list: Iterable[str]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for term in terms_list:
        counts[term] = counts.get(term, 0) + 1
    return counts


def tfidf(text: str, corpus: Sequence[str],
          index: Mapping[str, Any] | None = None) -> dict[str, float]:
    """The TF-IDF vector of one text against a corpus."""
    documents = [_counts(terms(item, index)) for item in corpus]
    total = len(documents)
    df: dict[str, int] = {}
    for document in documents:
        for term in document:
            df[term] = df.get(term, 0) + 1
    counts = _counts(terms(text, index))
    vector: dict[str, float] = {}
    for term, count in counts.items():
        idf = math.log((total + 1.0) / (df.get(term, 0) + 1.0)) + _IDF_SMOOTHING
        vector[term] = float(count) * idf
    return vector


def _cosine(first: Mapping[str, float], second: Mapping[str, float]) -> float:
    if not first or not second:
        return 0.0
    dot = 0.0
    for term, value in first.items():
        other = second.get(term)
        if other:
            dot += value * other
    if not dot:
        return 0.0
    norm_first = math.sqrt(sum(value * value for value in first.values()))
    norm_second = math.sqrt(sum(value * value for value in second.values()))
    if not norm_first or not norm_second:
        return 0.0
    return max(0.0, min(1.0, dot / (norm_first * norm_second)))


def d_lex(a: str, b: str, corpus: Sequence[str],
          index: Mapping[str, Any] | None = None) -> float:
    """One minus the TF-IDF cosine of two texts (contracts 8.4)."""
    first = tfidf(a, corpus, index)
    second = tfidf(b, corpus, index)
    if not first and not second:
        return 0.0
    if not first or not second:
        return 1.0
    return round(1.0 - _cosine(first, second), _ROUND)


def distance(kind: str, a: str, b: Any = None, **ctx: Any) -> float:
    """The one distance entry point; ``lex`` and ``hab`` today.

    ``lex`` takes ``corpus`` and optionally ``index``.  ``hab`` takes
    ``recent`` (the list of habituation entries) and returns
    ``1 - sim_hab(a, recent)``; when ``b`` is a list it is used as ``recent``.
    """
    if kind == "lex":
        return d_lex(a, str(b or ""), ctx.get("corpus") or [],
                     ctx.get("index"))
    if kind == "hab":
        recent = ctx.get("recent")
        if recent is None:
            recent = b if isinstance(b, list) else []
        similarity = habituation.sim_hab(a, recent)
        return round(max(0.0, min(1.0, 1.0 - similarity)), _ROUND)
    raise ValueError(f"unknown distance kind: {kind!r}")


__all__ = [
    "d_lex",
    "distance",
    "mask_names",
    "terms",
    "tfidf",
]
