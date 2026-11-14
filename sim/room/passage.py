"""Deterministic passage picking for lookups (contracts 7.10 and 8.4).

No model is involved.  A page is split into paragraph-sized passages, then
the passage with the most distinct content-word overlap with the query wins;
ties keep the earlier passage.
"""

from __future__ import annotations

import re
from typing import Any, Mapping

from sim.room import settings

STOP_WORDS = frozenset(
    {
        "a",
        "about",
        "after",
        "again",
        "all",
        "also",
        "am",
        "an",
        "and",
        "any",
        "are",
        "as",
        "at",
        "be",
        "because",
        "been",
        "before",
        "being",
        "but",
        "by",
        "can",
        "could",
        "did",
        "do",
        "does",
        "for",
        "from",
        "had",
        "has",
        "have",
        "he",
        "her",
        "here",
        "him",
        "his",
        "how",
        "i",
        "if",
        "in",
        "into",
        "is",
        "it",
        "its",
        "just",
        "me",
        "more",
        "most",
        "my",
        "no",
        "not",
        "of",
        "on",
        "or",
        "our",
        "out",
        "over",
        "she",
        "so",
        "some",
        "than",
        "that",
        "the",
        "their",
        "them",
        "then",
        "there",
        "these",
        "they",
        "this",
        "those",
        "through",
        "to",
        "too",
        "under",
        "up",
        "us",
        "very",
        "was",
        "we",
        "were",
        "what",
        "when",
        "where",
        "which",
        "who",
        "why",
        "will",
        "with",
        "would",
        "you",
        "your",
    }
)
TOKEN_RE = re.compile(r"[^\W_]+(?:['\u2019][^\W_]+)*", re.UNICODE)
SENTENCE_SPLIT_RE = re.compile(r"(?<=[.?!])\s+")
SENTENCE_END_RE = re.compile(r"[.?!][\"')\]]*$")
PARAGRAPH_SPLIT_RE = re.compile(r"\n\s*\n")
WHITESPACE_RE = re.compile(r"\s+")


def content_words(text: str) -> list[str]:
    """Lowercase content words in order; possessives lose their ``'s``."""
    words: list[str] = []
    for match in TOKEN_RE.findall(text.lower()):
        word = match.replace("\u2019", "'")
        if word.endswith("'s"):
            word = word[:-2]
        if word and word not in STOP_WORDS:
            words.append(word)
    return words


def _clean(value: str) -> str:
    return WHITESPACE_RE.sub(" ", value.replace("\u00a0", " ")).strip()


def _split_long(paragraph: str, target: int) -> list[str]:
    """Split a rule-breaking paragraph at sentence ends, up to ``target``."""
    if len(paragraph.split()) <= 1.5 * target:
        return [paragraph]
    sentences = [piece.strip() for piece in SENTENCE_SPLIT_RE.split(paragraph)]
    sentences = [piece for piece in sentences if piece]
    if len(sentences) <= 1:
        return [paragraph]
    pieces: list[str] = []
    current: list[str] = []
    current_count = 0
    for sentence in sentences:
        sentence_count = len(sentence.split())
        if current and current_count + sentence_count > target:
            pieces.append(" ".join(current))
            current = []
            current_count = 0
        current.append(sentence)
        current_count += sentence_count
    if current:
        pieces.append(" ".join(current))
    return pieces


def passages(
    text: str,
    target: int = 250,
    config: Mapping[str, Any] | None = None,
) -> list[str]:
    """Split text into passages of about ``target`` words.

    Paragraphs are joined while they fit, and a passage under 60% of the
    target also takes the next piece if the sum stays within 1.5 times the
    target; a paragraph longer than 1.5 times the target is first split at
    sentence ends.  Empty input gives ``[]``.
    """
    if config is not None:
        target = int(settings(config).get("passage_target_words", target))
    target = max(1, int(target))
    if not text or not text.strip():
        return []

    paragraphs = [
        _clean(piece)
        for piece in PARAGRAPH_SPLIT_RE.split(
            text.replace("\r\n", "\n").replace("\r", "\n")
        )
    ]
    paragraphs = [piece for piece in paragraphs if piece]

    pieces: list[str] = []
    for paragraph in paragraphs:
        pieces.extend(_split_long(paragraph, target))

    result: list[str] = []
    current: list[str] = []
    current_count = 0
    for piece in pieces:
        count = len(piece.split())
        # Close the passage when the next piece would pass the target, unless
        # the passage is still short (under 60% of the target) and the join
        # stays within 1.5 times the target: a short paragraph followed by a
        # long one gave 87-word excerpts in the B5a live smoke.
        over = current_count + count > target
        short = current_count < 0.6 * target and current_count + count <= 1.5 * target
        if current and over and not short:
            result.append(" ".join(current))
            current = []
            current_count = 0
        current.append(piece)
        current_count += count
    if current:
        result.append(" ".join(current))
    return result


def _cut_to_words(passage: str, max_words: int) -> str:
    words = passage.split()
    if len(words) <= max_words:
        return passage
    lower_bound = max(0, max_words - 40)
    cut = max_words
    for index in range(max_words - 1, lower_bound - 1, -1):
        if SENTENCE_END_RE.search(words[index]):
            cut = index + 1
            break
    return " ".join(words[:cut])


def best_passage(
    text: str,
    q: str,
    max_words: int = 400,
    config: Mapping[str, Any] | None = None,
) -> str:
    """Return the best word-overlap passage, cut to ``max_words`` words.

    Ties go to the earlier passage, and a query with no shared content word
    gets the first passage.  The cut prefers a sentence end in the last 40
    words of the allowed window; otherwise it cuts at the word.
    """
    if max_words <= 0:
        return ""
    target = 250
    if config is not None:
        target = int(settings(config).get("passage_target_words", target))
    candidates = passages(text, target=target)
    if not candidates:
        return ""
    query_words = set(content_words(q))
    best_index = 0
    best_score = -1
    for index, candidate in enumerate(candidates):
        score = len(query_words & set(content_words(candidate)))
        if score > best_score:
            best_index = index
            best_score = score
    return _cut_to_words(candidates[best_index], int(max_words))


__all__ = ["STOP_WORDS", "best_passage", "content_words", "passages"]
