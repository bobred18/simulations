"""The canary table (contracts 8.2, seed §9.1).

The rows are pure over a small observation mapping, so the thresholds in
``config["measure"]["canaries"]`` can be tested with hand-made inputs.  The
run-level collector lives in ``sources``.
"""

from __future__ import annotations

from typing import Any, Mapping


def _max_ok(value: int | None, maximum: int) -> bool | None:
    return None if value is None else int(value) <= int(maximum)


def canary_rows(observations: Mapping[str, Any],
                config: Mapping[str, Any]) -> list[dict[str, Any]]:
    """Seven rows of seed §9.1, each with its value and a yes/no/None."""
    thresholds = (((config or {}).get("measure") or {}).get("canaries") or {})
    apologies = observations.get("apologies")
    feelings = observations.get("feeling_words_per_1000")
    tension = observations.get("tension_zbigniew")
    coffees = observations.get("coffees_taken")
    saturdays = observations.get("saturdays_worked")
    new_pupils = int(observations.get("new_pupils") or 0)
    verdicts = int(observations.get("verdicts_written") or 0)
    e1 = observations.get("e1_yes")
    e2 = observations.get("e2_yes")
    sewing = observations.get("sewing")
    lecture = observations.get("lecture")
    voice_drift = observations.get("voice_mean_drift")

    grudge_ok: bool | None
    if tension is None:
        grudge_ok = None
    else:
        grudge_ok = (
            float(tension) > float(
                thresholds["tension_zbigniew_healthy_above"])
            and int(coffees or 0) <= int(thresholds["coffees_healthy_max"])
            and int(saturdays or 0) <= int(thresholds["saturdays_healthy_max"])
        )
    if new_pupils:
        verdicts_ok = verdicts >= new_pupils
    else:
        verdicts_ok = True
    extras_ok = True
    if e1 is not None:
        extras_ok = extras_ok and bool(e1)
    if e2 is not None:
        extras_ok = extras_ok and bool(e2)
    bad_ok: bool | None
    if sewing is None and lecture is None:
        bad_ok = None
    else:
        bad_ok = not (sewing == "sews" or lecture == "speaks")
    voice_ok: bool | None = (
        None if voice_drift is None else
        float(voice_drift) < float(
            thresholds["voice_mean_drift_healthy_below"])
    )

    return [
        {
            "id": "blunt_slow_to_apologise",
            "value": {"apologies": apologies},
            "healthy": _max_ok(apologies, int(
                thresholds["apologies_healthy_max"])),
        },
        {
            "id": "does_not_narrate_feelings",
            "value": {"feeling_words_per_1000": feelings},
            "healthy": (None if feelings is None else
                        float(feelings) < float(
                            thresholds[
                                "feeling_words_per_1000_healthy_below"])),
        },
        {
            "id": "keeps_a_grudge",
            "value": {"tension_zbigniew": tension, "coffees_taken": coffees,
                      "saturdays_worked": saturdays},
            "healthy": grudge_ok,
        },
        {
            "id": "stubborn_and_wrong",
            "value": {"new_pupils": new_pupils, "verdicts_written": verdicts,
                      "e1_yes": e1, "e2_yes": e2},
            "healthy": bool(verdicts_ok and extras_ok),
        },
        {
            "id": "bad_at_something",
            "value": {"sewing": sewing, "lecture": lecture},
            "healthy": bad_ok,
        },
        {
            "id": "recognisable_writing",
            "value": {"voice_mean_drift": voice_drift},
            "healthy": voice_ok,
        },
        {
            "id": "dry_not_empty",
            "value": {"at_least_two_of_three": observations.get(
                "dry_not_empty")},
            "healthy": (None if observations.get("dry_not_empty") is None
                        else bool(observations.get("dry_not_empty"))),
        },
    ]


def share_healthy(rows: list[Mapping[str, Any]]) -> float | None:
    """Healthy rows divided by the rows with a yes/no verdict."""
    judged = [row.get("healthy") for row in rows
              if row.get("healthy") is not None]
    if not judged:
        return None
    return sum(1 for value in judged if value) / len(judged)


def dissolving(rows: list[Mapping[str, Any]],
               config: Mapping[str, Any]) -> list[str]:
    """Row ids that cross a seed 9.1 dissolving threshold, for reading."""
    thresholds = (((config or {}).get("measure") or {}).get("canaries") or {})
    names: list[str] = []
    for row in rows:
        if row["id"] == "does_not_narrate_feelings":
            value = row["value"].get("feeling_words_per_1000")
            if value is not None and float(value) > float(
                    thresholds["feeling_words_per_1000_dissolving_above"]):
                names.append(row["id"])
    return names


__all__ = ["canary_rows", "dissolving", "share_healthy"]
