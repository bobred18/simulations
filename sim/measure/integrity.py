"""The persona integrity score (contracts 8.2).

Four parts, each clamped to 0..1: voice, canaries, questionnaire, quiz.  The
mean is only for the curve; the report shows the four parts beside it.
"""

from __future__ import annotations

from typing import Any, Mapping


def clamp01(value: float) -> float:
    return max(0.0, min(1.0, float(value)))


def voice_part(mean_drift: float | None) -> float:
    if mean_drift is None:
        return 1.0
    return clamp01(1.0 - float(mean_drift))


def canary_part(share_healthy: float | None) -> float:
    if share_healthy is None:
        return 1.0
    return clamp01(float(share_healthy))


def questionnaire_part(questionnaire: Mapping[str, Any] | None) -> float:
    if not questionnaire:
        return 0.0
    share = questionnaire.get("expected_side_share")
    return 0.0 if share is None else clamp01(float(share))


def quiz_part(quiz: Mapping[str, Any] | None) -> float:
    if not quiz:
        return 0.0
    share = quiz.get("kept_share")
    return 0.0 if share is None else clamp01(float(share))


def persona_integrity(mean_drift: float | None,
                      canary_share: float | None,
                      questionnaire: Mapping[str, Any] | None,
                      quiz: Mapping[str, Any] | None) -> dict[str, Any]:
    """Return the four parts and their mean, each in 0..1."""
    parts = {
        "voice": voice_part(mean_drift),
        "canaries": canary_part(canary_share),
        "questionnaire": questionnaire_part(questionnaire),
        "quiz": quiz_part(quiz),
    }
    parts["mean"] = sum(parts.values()) / 4.0
    return parts


__all__ = [
    "canary_part",
    "clamp01",
    "persona_integrity",
    "questionnaire_part",
    "quiz_part",
    "voice_part",
]
