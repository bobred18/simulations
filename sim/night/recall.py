"""Recall scoring (contracts 6.3).

The beat builds a small situation and passes it here with the life draws and
the set of fragments already shown today.  This module chooses the fragments
in the contracted order (situation picks, mood, old, extra) and the day applies
the recall ops.
"""

from __future__ import annotations

import re
from typing import Any, Iterable, Mapping, Sequence

from sim.core.ops import StateRecorder
from sim.night import decay
from sim.night.keys import draw_id_map, fragment_draw_id

NEGATIVE_FEELINGS = ("shame", "anger", "fear", "grief", "pain")
POSITIVE_FEELINGS = ("pride", "relief", "appetite")

_WORD_RE = re.compile(r"[^\W\d_]+", re.UNICODE)


def content_words(text: str) -> set[str]:
    """Lower-case letters only, four letters or more (Polish letters included)."""
    return {
        word for word in _WORD_RE.findall(str(text).lower())
        if len(word) >= 4
    }


def jaccard(first: set[str], second: set[str]) -> float:
    if not first or not second:
        return 0.0
    union = first | second
    if not union:
        return 0.0
    return len(first & second) / len(union)


def situation_score(fragment: Mapping[str, Any],
                    situation: Mapping[str, Any],
                    config: Mapping[str, Any]) -> float:
    spec = decay.section(config, "recall")
    shared_person = float(spec.get("shared_person", 2))
    same_place = float(spec.get("same_place", 1))
    weight = float(spec.get("jaccard_weight", 3))
    score = 0.0
    people = set(fragment.get("people") or [])
    score += shared_person * len(people & set(situation.get("people") or []))
    place = fragment.get("place")
    if place and place in set(situation.get("places") or []):
        score += same_place
    score += weight * jaccard(
        content_words(str(fragment.get("text", ""))),
        content_words(str(situation.get("text", ""))),
    )
    return score


def _retrievable(fragment: Mapping[str, Any]) -> bool:
    return bool(fragment.get("retrievable"))


def _pool(state: Mapping[str, Any], shown: set[str],
          exclude: Iterable[str] = ()) -> list[dict[str, Any]]:
    blocked = set(shown) | set(exclude)
    return [
        fragment for fragment in state["person"].get("memory", [])
        if _retrievable(fragment) and fragment.get("id") not in blocked
    ]


def _weighted_pick(candidates: Sequence[Mapping[str, Any]], draws: Any,
                   key: str, used_for: str, beat: str, step: int,
                   weight_field: str = "strength") -> dict[str, Any] | None:
    if not candidates:
        return None
    by_draw_id = draw_id_map(candidates)
    weights = {
        draw_id: max(0.0, float(fragment.get(weight_field, 0.0)))
        for draw_id, fragment in by_draw_id.items()
    }
    weights = {key_id: value for key_id, value in weights.items() if value > 0}
    if not weights:
        return None
    u = draws.life(key, used_for, beat=beat, step=step)
    chosen = draws.choose(weights, u)
    return by_draw_id[chosen]


def _tie_break(tied: list[dict[str, Any]], draws: Any, day: int, beat: str,
               step: int) -> list[dict[str, Any]]:
    if len(tied) <= 1:
        return tied
    return sorted(
        tied,
        key=lambda fragment: (
            draws.life(
                f"recall:{day}:{beat}:{step}:tie:{fragment_draw_id(fragment)}",
                "recall tie", beat=beat, step=step),
            fragment_draw_id(fragment),
        ),
    )


def _situation_picks(candidates: list[dict[str, Any]],
                     situation: Mapping[str, Any], draws: Any, day: int,
                     beat: str, step: int, config: Mapping[str, Any],
                     count: int) -> list[dict[str, Any]]:
    scored: list[tuple[float, dict[str, Any]]] = []
    for fragment in candidates:
        score = situation_score(fragment, situation, config)
        if score <= 0:
            continue
        scored.append((score * float(fragment.get("strength", 0.0)), fragment))
    scored.sort(key=lambda pair: pair[0], reverse=True)
    ordered: list[dict[str, Any]] = []
    index = 0
    while index < len(scored):
        end = index + 1
        while end < len(scored) and scored[end][0] == scored[index][0]:
            end += 1
        group = [fragment for _score, fragment in scored[index:end]]
        ordered.extend(_tie_break(group, draws, day, beat, step))
        index = end
    return ordered[:count]


def _mood_pick(candidates: list[dict[str, Any]], state: Mapping[str, Any],
               draws: Any, day: int, beat: str, step: int,
               config: Mapping[str, Any]) -> dict[str, Any] | None:
    spec = decay.section(config, "recall")
    mood_min = float(spec.get("mood_min", 0.2))
    lingering = state["person"].get("mood", {}).get("lingering", [])
    strongest = max(
        lingering, key=lambda item: float(item.get("strength", 0.0)),
        default=None,
    )
    if strongest is not None and float(strongest.get("strength", 0.0)) >= mood_min:
        feelings = {str(strongest.get("name"))}
    else:
        valence = float(state["person"]["mood"].get("valence", 0.0))
        if valence < 0:
            feelings = set(NEGATIVE_FEELINGS)
        elif valence > 0:
            feelings = set(POSITIVE_FEELINGS)
        else:
            return None
    pool = [fragment for fragment in candidates
            if fragment.get("feeling") in feelings]
    return _weighted_pick(pool, draws, f"recall:{day}:{beat}:{step}:mood",
                          "recall mood", beat, step)


def _old_pick(candidates: list[dict[str, Any]], day: int, draws: Any,
              beat: str, step: int, config: Mapping[str, Any]
              ) -> dict[str, Any] | None:
    spec = decay.section(config, "recall")
    threshold = day - int(spec.get("old_after_days", 30))
    pool = [fragment for fragment in candidates
            if int(fragment.get("day", 0)) < threshold]
    return _weighted_pick(pool, draws, f"recall:{day}:{beat}:{step}:old",
                          "recall old", beat, step)


def _negative_pick(candidates: list[dict[str, Any]], day: int, draws: Any,
                   beat: str, step: int, config: Mapping[str, Any]
                   ) -> dict[str, Any] | None:
    spec = decay.section(config, "recall")
    minimum = int(spec.get("negative_min_salience", 4))
    pool = [
        fragment for fragment in candidates
        if fragment.get("feeling") in NEGATIVE_FEELINGS
        and int(fragment.get("salience", 0)) >= minimum
    ]
    return _weighted_pick(pool, draws, f"recall:{day}:{beat}:{step}:neg",
                          "recall negative", beat, step)


def recall_for_beat(state: Mapping[str, Any], beat: str, day: int,
                    plan: Mapping[str, Any] | None = None,
                    world: Any = None,
                    situation: Mapping[str, Any] | None = None,
                    draws: Any = None, shown: set[str] | None = None,
                    step: int = 0, withdrew: bool = False
                    ) -> list[dict[str, Any]]:
    """Choose the fragments for one beat, in render order (contracts 6.3)."""
    if draws is None or world is None:
        return []
    if shown is None:
        shown = set()
    config = world.config
    picks: list[dict[str, Any]] = []

    def add(candidate: dict[str, Any] | None) -> None:
        if candidate is not None and candidate.get("id") not in shown:
            picks.append(candidate)
            shown.add(str(candidate.get("id")))

    if beat == "free" and situation is None:
        return []

    if beat in ("routine", "event", "social", "free", "letter") and situation is not None:
        count = int(decay.section(config, "recall").get("situation_picks", 3))
        candidates = _pool(state, shown, [pick["id"] for pick in picks])
        for fragment in _situation_picks(candidates, situation, draws, day,
                                         beat, step, config, count):
            add(fragment)

    if beat in ("wake", "event", "social", "letter", "journal"):
        add(_mood_pick(_pool(state, shown, [pick["id"] for pick in picks]),
                        state, draws, day, beat, step, config))
        add(_old_pick(_pool(state, shown, [pick["id"] for pick in picks]),
                      day, draws, beat, step, config))

    if withdrew and beat in ("free", "letter", "journal"):
        add(_negative_pick(_pool(state, shown, [pick["id"] for pick in picks]),
                           day, draws, beat, step, config))
    return picks


def apply_recall(state: Any, fragments: Sequence[Mapping[str, Any]], day: int,
                 log: Any, beat: str, step: int,
                 config: Mapping[str, Any]) -> None:
    """The end-of-beat recall ops: last_recalled, stability, recalls."""
    if not fragments:
        return
    recorder = StateRecorder(state, log, day=day, beat=beat, step=step)
    indexes = {
        str(fragment.get("id")): index
        for index, fragment in enumerate(state["person"].get("memory", []))
    }
    for fragment in fragments:
        fragment_id = str(fragment.get("id"))
        index = indexes.get(fragment_id)
        if index is None:
            continue
        recorder.set_if_changed(
            f"/person/memory/{index}/last_recalled", day, "formula:recall")
        recorder.set_if_changed(
            f"/person/memory/{index}/stability",
            decay.recall_stability(float(fragment.get("stability", 0.0)), config),
            "formula:recall",
        )
        recorder.add(f"/person/memory/{index}/recalls", 1, "formula:recall")


__all__ = [
    "NEGATIVE_FEELINGS",
    "POSITIVE_FEELINGS",
    "apply_recall",
    "content_words",
    "jaccard",
    "recall_for_beat",
    "situation_score",
]
