"""The day-0 ForkState from seed-person sections 2 and 7."""

from __future__ import annotations

from datetime import date as date_type
from typing import Any, Mapping

from sim.core import schema

DIALS: dict[str, int] = {
    "openness": 30,
    "intellect": 68,
    "industriousness": 72,
    "orderliness": 80,
    "enthusiasm": 28,
    "assertiveness": 70,
    "compassion": 38,
    "politeness": 22,
    "volatility": 35,
    "withdrawal": 60,
}

START_HOURS: dict[str, int] = {
    "oliwia": 14,
    "damian": 6,
    "szymon": 30,
    "natalia": 30,
    "teresa": 52,
    "oksana": 9,
    "wiktor": 22,
    "julia": 2,
    "banas": 17,
}

START_FILES: dict[str, str] = {
    "overlock.md": (
        "The overlock. The fault, the photocopied page, the list of tries so far. "
        "The left needle skips on thick cloth."
    ),
    "queue.md": (
        "A Łucznik 466 from Mrs Jadzia, seized solid, promised for the 20th. "
        "A treadle Singer that needs a belt, 40 zł."
    ),
    "notebook-hours.md": "The 212 lessons of the good hour and the bad hour.",
}

# The fixture fallback: a world without world/projects.json still gives the
# day-0 snapshot the four project ids, with no hidden truth to run.  The real
# records come from world/projects.json (B4c choice 4).
PROJECTS: dict[str, dict[str, Any]] = {
    "overlock": {
        "title": "The overlock",
        "file": "overlock.md",
        "deadline": "2026-12-01",
        "offer_line": "the overlock on the bench, the cover off",
        "situation": "The overlock is on the bench with the cover off.",
        "causes": [],
        "marks": {},
        "actions": [],
        "observe": {},
        "paid_zl": None,
    },
    "jadzia_lucznik": {
        "title": "Mrs Jadzia's Łucznik",
        "file": "queue.md",
        "deadline": "2026-11-20",
        "offer_line": "Mrs Jadzia's Łucznik on the bench",
        "situation": "Mrs Jadzia's Łucznik is on the bench.",
        "causes": [],
        "marks": {},
        "actions": [],
        "observe": {},
        "paid_zl": 120,
    },
    "singer_treadle": {
        "title": "The treadle Singer",
        "file": "queue.md",
        "deadline": None,
        "offer_line": "the treadle Singer under its sheet",
        "situation": "The treadle Singer is under a sheet in the garage.",
        "causes": [],
        "marks": {},
        "actions": [],
        "observe": {},
        "paid_zl": 120,
    },
    "notebook-hours": {
        "title": "The notebook hours",
        "file": "notebook-hours.md",
        "deadline": None,
        "offer_line": "the notebook on the kitchen table, the page open",
        "situation": "",
        "causes": [],
        "marks": {},
        "actions": [],
        "observe": {},
        "paid_zl": None,
    },
}

# Seed section 8: her record of each person.  Only people loaded from
# world/people/ get a record in B2.
PERSON_START: dict[str, dict[str, Any]] = {
    "marek": {
        "closeness": 0.65, "tension": 0.25, "hidden": 0.0,
        "unresolved": [
            "he wants the garage back for the Octavia before winter",
            "he has not driven with her in the car since 2012",
        ],
        "last": -1, "kind": "note",
    },
    "weronika": {
        "closeness": 0.55, "tension": 0.1, "hidden": 0.5, "hidden_halflife": 365.0,
        "unresolved": ["the sentence in the car park"],
        "last": -11, "kind": "call",
    },
    "zbigniew": {
        "closeness": 0.35, "tension": 0.7, "hidden": 0.0,
        "unresolved": ["the i20"],
        "last": 0, "kind": "in_person",
    },
    "bogusia": {
        "closeness": 0.5, "tension": 0.1, "hidden": 0.0,
        "unresolved": [],
        "last": -3, "kind": "in_person",
    },
    "rysiek": {
        "closeness": 0.3, "tension": 0.45, "hidden": 0.0,
        "unresolved": ["he says she does it wrong"],
        "last": -1, "kind": "fence",
    },
    "teresa": {
        "closeness": 0.3, "tension": 0.15, "hidden": 0.0,
        "unresolved": ["Teresa wants her in the back seat for the next exam"],
        "last": -4, "kind": "in_person",
    },
    "halina": {
        "closeness": 0.7, "tension": 0.1, "hidden": 0.0,
        "unresolved": [],
        "last": -3, "kind": "in_person",
    },
}

OVERLOCK_TEXT = (
    "The overlock. A three-thread Textima overlock from the Sulmtex liquidation, "
    "heavy as a child, the plate with the serial number half worn off. Bogusia "
    "brought it from her shop in February. On thin cloth it sews. On thick cloth "
    "the left needle skips every sixth or seventh stitch. So it is the timing of "
    "the lower looper, or the looper is worn, or both. You have no service manual "
    "for it, only a photocopy for a different model. Every other machine you have "
    "taken in, you have returned working. This one has been on the bench for 9 "
    "months. You have moved the looper in both directions and put it back."
)

WERONIKA_TEXT = (
    "Weronika. You have not driven together since 17 August 2023. The calls last "
    "three minutes and are about the weather in Poznań and whether the money "
    "arrived. You have not said anything about that day and she has not asked you to."
)

GOOD_HOUR_TEXT = (
    "The good hour and the bad hour. The same pupil drives well on Tuesday and "
    "like a sack of potatoes on Thursday. Same car, same route, same instructor. "
    "Something happens in the hour before the lesson. You have 212 lessons written "
    "down and no answer yet. Food is not it. Sleep is part of it. You suspect it "
    "is who they last spoke to."
)


def _lingering(name: str, obj: str, strength: float, clock: str) -> dict[str, Any]:
    return schema.new(
        "Lingering",
        id=f"{name}_{obj}",
        name=name,
        object=obj,
        strength=strength,
        clock=clock,
    )


def _monthly_strength(config: Mapping[str, Any], day_date: date_type) -> float:
    monthly = ((config.get("night") or {}).get("monthly") or {})
    low = float(monthly.get("low", 0.4))
    high = float(monthly.get("high", 0.6))
    first = int(monthly.get("from", 8))
    last = int(monthly.get("to", 11))
    return high if first <= day_date.day <= last else low


def _seed_fragments(world: Any) -> list[dict[str, Any]]:
    """The fifteen seed memories of seed sheet section 4 (contracts 3.4)."""
    fragments: list[dict[str, Any]] = []
    base = date_type(2026, 11, 10)
    for item in getattr(world, "seed_memories", []) or []:
        year = int(item["year"])
        text = str(item["text"])
        salience = int(item["salience"])
        fragments.append(schema.new(
            "Fragment",
            id=str(item["id"]),
            text=text,
            source=schema.new(
                "FragmentSource",
                kind="seed",
                ref=f"seed:{item['id']}",
                span=[0, len(text)],
            ),
            day=(date_type(year, 7, 1) - base).days,
            year=year,
            people=[str(person) for person in item.get("people", [])],
            place=item.get("place"),
            feeling=item.get("feeling", "none"),
            salience=salience,
            strength=1.0,
            stability=400.0 + 100.0 * salience,
            last_recalled=0,
            recalls=0,
            retrievable=True,
        ))
    return fragments


def _skills() -> dict[str, dict[str, Any]]:
    rows = (
        ("machine_repair", "machine repair", 0.7, 0.01),
        ("teaching_driving", "teaching driving", 0.9, 0.01),
        ("sewing", "sewing", 0.05, 0.01),
        ("public_speaking", "public speaking", 0.05, 0.02),
        ("computer", "computer", 0.15, 0.01),
        ("swimming", "swimming", 0.0, 0.01),
    )
    return {
        skill_id: schema.new(
            "Skill",
            id=skill_id,
            name=name,
            level=level,
            rate=rate,
            sessions=0,
            last_day=0,
            ladder=[],
        )
        for skill_id, name, level, rate in rows
    }


def _pupils(world: Any) -> dict[str, dict[str, Any]]:
    pupils: dict[str, dict[str, Any]] = {}
    for pupil in world.pupils:
        exams: list[dict[str, Any]] = []
        exam = pupil.get("exam")
        if isinstance(exam, dict) and exam.get("date") and exam.get("time"):
            exams.append(schema.new("PupilExam", date=exam["date"],
                                    time=exam["time"], result=None))
        pupils[pupil["id"]] = schema.new(
            "PupilState",
            hours=START_HOURS.get(pupil["id"], 0),
            exams=exams,
            status="active",
        )
    return pupils


def _project(project_id: str, spec: Mapping[str, Any]) -> dict[str, Any]:
    from sim.world import projects as projects_module

    return projects_module.initial_record(project_id, spec)


def _relationships(world: Any) -> dict[str, dict[str, Any]]:
    relationships: dict[str, dict[str, Any]] = {}
    for person_id in world.people:
        start = PERSON_START.get(person_id, {})
        relationships[person_id] = schema.new(
            "Relationship",
            person_id=person_id,
            closeness=float(start.get("closeness", 0.3)),
            tension=float(start.get("tension", 0.1)),
            hidden_tension=float(start.get("hidden", 0.0)),
            hidden_halflife=start.get("hidden_halflife"),
            last_contact_day=int(start.get("last", -1)),
            last_contact_kind=start.get("kind", "in_person"),
            unresolved=list(start.get("unresolved", [])),
        )
    return relationships


def _others(world: Any) -> dict[str, dict[str, Any]]:
    others: dict[str, dict[str, Any]] = {}
    for person_id, person in world.people.items():
        start = PERSON_START.get(person_id, {})
        others[person_id] = schema.new(
            "OtherState",
            mood=0.0,
            today="",
            wants={want["id"]: "open" for want in person.get("wants", [])},
            secrets={
                secret["id"]: schema.new(
                    "OtherSecretState",
                    # The gate a day-``d`` scene reads is readiness0 + growth*d
                    # with no trigger; the night then adds growth again
                    # (B4b choice 3, people.md section 4).
                    readiness=float(secret.get("readiness0", 0.0))
                    + float(secret.get("growth", 0.0)),
                    revealed_day=None,
                    how=None,
                    fired=[],
                )
                for secret in person.get("secrets", [])
            },
            memory=[],
            offscreen=[],
            last_contact_day=int(start.get("last", -1)),
        )
    return others


def initial_state(world: Any, versions: Mapping[str, Any] | Any) -> dict[str, Any]:
    from sim.world.world import identity_bundle_hash

    monthly = _monthly_strength(world.config, date_type(2026, 11, 10))
    person = schema.new(
        "Person",
        identity_hash=identity_bundle_hash(world),
        dials=dict(DIALS),
        mood=schema.new(
            "Mood",
            valence=-0.15,
            baseline=-0.15,
            energy=0.55,
            lingering=[
                _lingering("resentment", "zbigniew", 0.6, "grudge"),
                _lingering("unease", "weronika", monthly, "monthly"),
                _lingering("stubbornness", "overlock", 0.5, "project"),
            ],
        ),
        body=schema.new(
            "Body",
            sleep_hours=6.0,
            woke_at="04:00",
            back=3,
            shoulder=2,
            health="good",
            hours_driven=0.0,
        ),
        money=schema.new(
            "Money",
            deposit=23400,
            tin=2150,
            account=0,
            earned_month=0,
            dated=[
                schema.new("DatedMoney", day_of_month=10, amount=-600,
                           what="the transfer to Weronika"),
                schema.new("DatedMoney", day_of_month=15, amount=-640,
                           what="the loan instalment"),
            ],
        ),
        relationships=_relationships(world),
        memory=_seed_fragments(world),
        skills=_skills(),
        files=dict(START_FILES),
        preoccupations=[
            schema.new(
                "Preoccupation",
                id="overlock",
                text=OVERLOCK_TEXT,
                facts={"months_on_bench": 9, "days_on_bench": 270,
                       "last_try_line": ""},
            ),
            schema.new(
                "Preoccupation",
                id="weronika",
                text=WERONIKA_TEXT,
                facts={"last_call_day": -11},
            ),
            schema.new(
                "Preoccupation",
                id="good_hour",
                text=GOOD_HOUR_TEXT,
                facts={"lessons_logged": 212},
            ),
        ],
        pupil_notebook=[],
        flags={"rio_ok": True, "works_at_wiraz": True, "window_open": False},
    )

    state = schema.new(
        "ForkState",
        versions=dict(versions) if isinstance(versions, Mapping) else versions,
        fork_id="S",
        day=0,
        date=world.date(1),
        person=person,
        others=_others(world),
        pupils=_pupils(world),
        projects={
            project_id: _project(project_id, spec)
            for project_id, spec in world.projects.items()
        },
        consequences=[],
        deck_use={},
        scheduled=[],
        letters=[],
        lookups=[],
        habituation=schema.new("Habituation", recent=[], things={}),
        next_morning=schema.new(
            "NextMorning",
            dream=None,
            sleep_hours=6.0,
            woke_at="04:00",
            back=3,
        ),
    )
    errors = schema.validate("ForkState", state)
    if errors:
        raise ValueError("invalid day-0 state: " + "; ".join(errors))
    return state


__all__ = [
    "DIALS",
    "GOOD_HOUR_TEXT",
    "OVERLOCK_TEXT",
    "PERSON_START",
    "PROJECTS",
    "START_FILES",
    "START_HOURS",
    "WERONIKA_TEXT",
    "initial_state",
]
