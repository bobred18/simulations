"""The frozen run world: calendar, timetable, pupils, deck, people, prompts."""

from __future__ import annotations

import json
from datetime import date as date_type, timedelta
from pathlib import Path
from typing import Any, Mapping

from sim.core import config as config_module
from sim.core import canon, draws as draws_module
from sim.core import run, schema
from sim.day import stub_templates, templates
from sim.world import day0
from sim.world import deck as deck_module
from sim.world import index as index_module
from sim.world import projects as projects_module
from sim.world import triggers as triggers_module

# Every purpose the code calls.  A real world/prompts.json must hold them all
# (B4b choice 1); a fixture world without prompts.json uses the stub registry.
CALLED_PURPOSES = (
    "person.wake",
    "person.routine",
    "person.event",
    "person.social",
    "person.free",
    "person.letter",
    "person.journal",
    "other.<id>",
    "referee.event",
    "referee.social",
    "referee.free",
    "referee.verdict",
    "referee.project",
    "fragmenter",
    "dream.strip",
    "dream.recombine",
    "others.advance",
    "world.fact",
    "world.render",
)

# ``fx_overlock_buyer`` names Mrs Fabiś, who has no OtherFile, pupil record or
# town-index entry.  The design spells her name but the mined ids file omits
# her; keep the card and count her as known so the loader is still the gate for
# every other people id.
CARD_ONLY_PEOPLE = frozenset({"fabis"})


def identity_bundle_hash(world: "World") -> str:
    """The hash of the static identity bundle (contracts 3.2, I10).

    It covers the identity card, the voice sample, the seed memories as
    written and the day-0 dials.  None of the four may change inside a run.
    """
    payload = {
        "identity": world.identity_slot_text(),
        "voice": world.voice_slot_text(),
        "seed_memories": world.seed_memories,
        "dials": dict(day0.DIALS),
    }
    return canon.canonical_hash(payload)


def _read_json(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, 1):
            if not line.strip():
                continue
            try:
                item = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"{path}:{line_number}: invalid JSON: {exc}") from exc
            if not isinstance(item, dict):
                raise ValueError(f"{path}:{line_number}: expected an object")
            items.append(item)
    return items


class World:
    """Everything the day reads that was frozen at new-run time."""

    def __init__(self, run_dir: str | Path, *, run_record: dict[str, Any],
                 config: dict[str, Any], config_hash: str,
                 calendar: list[dict[str, Any]],
                 timetable: dict[str, Any], pupils: list[dict[str, Any]],
                 feelings: set[str], deck: list[dict[str, Any]],
                 people: dict[str, dict[str, Any]],
                 prompts: dict[str, Any], letters: dict[str, str],
                 seed_memories: list[dict[str, Any]] | None = None,
                 noise: list[str] | None = None,
                 arrival_pupils: list[dict[str, Any]] | None = None,
                 known_people: set[str] | None = None,
                 triggers: dict[str, dict[str, list[dict[str, Any]]]] | None = None,
                 index: dict[str, dict[str, Any]] | None = None,
                 projects: dict[str, dict[str, Any]] | None = None,
                 radio: list[dict[str, Any]] | None = None,
                 shelf: list[dict[str, Any]] | None = None):
        self.run_dir = Path(run_dir)
        self.run_record = run_record
        self.root_seed = str(run_record["root_seed"])
        self.config = config
        self.config_hash = config_hash
        self.calendar = {int(item["day"]): item for item in calendar}
        self.timetable = timetable
        self.pupils = pupils
        self.arrival_pupils = list(arrival_pupils or [])
        self.pupils_by_id = {
            item["id"]: item for item in [*pupils, *self.arrival_pupils]
        }
        self.feelings = feelings
        self.deck = deck
        self.deck_by_id = {}
        for card in deck:
            if card["id"] in self.deck_by_id:
                raise deck_module.DeckError([f"duplicate card id {card['id']!r}"])
            self.deck_by_id[card["id"]] = card
        self.people = people
        self.known_people = set(known_people or set())
        self.known_people.update(people)
        self.known_people.update(self.pupils_by_id)
        self.known_people.update(CARD_ONLY_PEOPLE)
        self.known_people.add("jakub")
        self.prompts = prompts
        self.triggers = dict(triggers or {})
        self.trigger_index = triggers_module.build_index(people, self.triggers)
        self.letters = letters
        self.seed_memories = list(seed_memories or [])
        self.noise = list(noise or [])
        # The town index and the projects' hidden truth.  A fixture world
        # without the files gets an empty index and the four fallback projects.
        self.index = dict(index or {})
        self.projects = dict(projects) if projects is not None else dict(day0.PROJECTS)
        # The room's frozen feeds (contracts 7.10): radio items and the shelf.
        self.radio = list(radio or [])
        self.shelf = list(shelf or [])

    # -- loading ---------------------------------------------------------
    @classmethod
    def load(cls, run_dir: str | Path) -> "World":
        root = Path(run_dir)
        world_dir = root / "world"
        run_record = run.read_run(root)
        # The frozen config must exist in the run; never fall back to the live
        # repo config (core review m3, contracts 2.4).
        config, config_hash = config_module.load_run_config(root)

        calendar_path = world_dir / "calendar.json"
        if not calendar_path.is_file():
            raise FileNotFoundError(f"missing world calendar: {calendar_path}")
        calendar_obj = _read_json(calendar_path)
        calendar = calendar_obj["days"] if isinstance(calendar_obj, dict) else calendar_obj

        timetable_path = world_dir / "timetable.json"
        timetable = _read_json(timetable_path) if timetable_path.is_file() else {}

        pupils_path = world_dir / "pupils.json"
        pupils: list[dict[str, Any]] = []
        if pupils_path.is_file():
            data = _read_json(pupils_path)
            pupils = data["pupils"] if isinstance(data, dict) else data
            for pupil in pupils:
                errors = schema.validate("Pupil", pupil)
                if errors:
                    raise ValueError(f"{pupils_path}: {pupil.get('id')}: " + "; ".join(errors))

        arrivals_path = world_dir / "pupils_arrivals.json"
        arrival_pupils: list[dict[str, Any]] = []
        if arrivals_path.is_file():
            data = _read_json(arrivals_path)
            arrival_pupils = data["pupils"] if isinstance(data, dict) else data
            for pupil in arrival_pupils:
                errors = schema.validate("Pupil", pupil)
                if errors:
                    raise ValueError(
                        f"{arrivals_path}: {pupil.get('id')}: " + "; ".join(errors))

        known_people: set[str] = set()
        ids_path = world_dir / "ids.json"
        if ids_path.is_file():
            ids = _read_json(ids_path)
            if isinstance(ids, dict) and isinstance(ids.get("people"), dict):
                known_people.update(str(key) for key in ids["people"])

        feelings_path = world_dir / "feelings.txt"
        feelings: set[str] = set()
        if feelings_path.is_file():
            feelings = {
                line.strip().lower()
                for line in feelings_path.read_text(encoding="utf-8").splitlines()
                if line.strip()
            }

        deck_path = world_dir / "deck.jsonl"
        deck = _read_jsonl(deck_path) if deck_path.is_file() else []
        cards_people_path = world_dir / "cards_people.jsonl"
        if cards_people_path.is_file():
            deck.extend(_read_jsonl(cards_people_path))
        seen: set[str] = set()
        duplicates: list[str] = []
        for card in deck:
            card_id = card.get("id")
            if isinstance(card_id, str) and card_id in seen:
                duplicates.append(card_id)
            elif isinstance(card_id, str):
                seen.add(card_id)
        if duplicates:
            raise deck_module.DeckError(
                [f"duplicate card id {card_id!r}" for card_id in duplicates])

        people: dict[str, dict[str, Any]] = {}
        people_dir = world_dir / "people"
        if people_dir.is_dir():
            for path in sorted(people_dir.glob("*.json")):
                person = _read_json(path)
                errors = schema.validate("OtherFile", person)
                if errors:
                    raise ValueError(f"{path}: " + "; ".join(errors))
                people[person["id"]] = person

        prompts = cls._load_prompts(world_dir / "prompts.json")
        triggers_table: dict[str, dict[str, list[dict[str, Any]]]] = {}
        triggers_path = world_dir / "triggers.json"
        if triggers_path.is_file():
            triggers_table = triggers_module.load_triggers(triggers_path, people)
        letters: dict[str, str] = {}
        letters_dir = world_dir / "letters"
        if letters_dir.is_dir():
            for path in sorted(letters_dir.glob("*.md")):
                letters[path.stem] = path.read_text(encoding="utf-8")

        seed_memories: list[dict[str, Any]] = []
        seed_path = world_dir / "seed_memories.json"
        if seed_path.is_file():
            data = _read_json(seed_path)
            seed_memories = data["memories"] if isinstance(data, dict) else data
            if not isinstance(seed_memories, list):
                raise ValueError(f"{seed_path}: expected a list of memories")

        noise: list[str] = []
        noise_path = world_dir / "noise.txt"
        if noise_path.is_file():
            noise = [
                line.strip()
                for line in noise_path.read_text(encoding="utf-8").splitlines()
                if line.strip()
            ]

        index: dict[str, dict[str, Any]] = {}
        index_path = world_dir / "index.json"
        if index_path.is_file():
            index = index_module.load_index(index_path)

        projects = dict(day0.PROJECTS)
        projects_path = world_dir / "projects.json"
        if projects_path.is_file():
            projects = projects_module.load_projects(projects_path)

        radio: list[dict[str, Any]] = []
        radio_path = world_dir / "radio.jsonl"
        if radio_path.is_file():
            radio = _read_jsonl(radio_path)
        shelf: list[dict[str, Any]] = []
        shelf_path = world_dir / "shelf.jsonl"
        if shelf_path.is_file():
            shelf = _read_jsonl(shelf_path)

        world = cls(root, run_record=run_record, config=config,
                    config_hash=config_hash, calendar=calendar,
                    timetable=timetable, pupils=pupils, feelings=feelings,
                    deck=deck, people=people, prompts=prompts, letters=letters,
                    seed_memories=seed_memories, noise=noise,
                    arrival_pupils=arrival_pupils, known_people=known_people,
                    triggers=triggers_table, index=index, projects=projects,
                    radio=radio, shelf=shelf)
        errors = deck_module.validate_cards(deck, world)
        if errors:
            raise deck_module.DeckError(errors)
        return world

    @staticmethod
    def _load_prompts(path: Path) -> dict[str, Any]:
        if not path.is_file():
            return {
                "slots": dict(stub_templates.STUB_PROMPTS["slots"]),
                "blocks": dict(stub_templates.STUB_PROMPTS["blocks"]),
                "purposes": {key: dict(value)
                             for key, value in stub_templates.STUB_PROMPTS["purposes"].items()},
                "lines": {group: dict(values)
                          for group, values in stub_templates.STUB_PROMPTS["lines"].items()},
            }
        data = _read_json(path)
        if not isinstance(data, dict):
            raise ValueError(f"{path}: expected an object")
        prompts: dict[str, Any] = {
            "slots": dict(data.get("slots") or {}),
            "blocks": dict(data.get("blocks") or {}),
            "purposes": dict(data.get("purposes") or {}),
        }
        # The lines are the Part B wordings the day reads; a fixture prompts
        # file may leave them out, so the stub copies stay as the fallback.
        lines = {group: dict(values)
                 for group, values in stub_templates.STUB_PROMPTS["lines"].items()}
        for group, values in (data.get("lines") or {}).items():
            if not isinstance(values, dict):
                raise ValueError(f"{path}: lines.{group} must be an object")
            lines.setdefault(group, {}).update(values)
        prompts["lines"] = lines
        missing = [purpose for purpose in CALLED_PURPOSES
                   if purpose not in prompts["purposes"]]
        if missing:
            raise ValueError(
                f"{path}: missing purpose(s) the code calls: " + ", ".join(missing))
        return prompts

    def line(self, group: str, key: str) -> str:
        """One of the Part B wordings (gate, mood, re-ask)."""
        value = (self.prompts.get("lines") or {}).get(group, {}).get(key)
        if value:
            return str(value)
        return str(stub_templates.STUB_PROMPTS["lines"][group][key])

    # -- prompts ---------------------------------------------------------
    def prompt_spec(self, purpose: str) -> dict[str, Any]:
        purposes = self.prompts["purposes"]
        if purpose in purposes:
            return purposes[purpose]
        if purpose.startswith("other.") and "other.<id>" in purposes:
            return purposes["other.<id>"]
        raise KeyError(f"no prompt for purpose {purpose!r}")

    def render_prompt(self, purpose: str, slots: Mapping[str, Any]) -> list[dict[str, str]]:
        spec = self.prompt_spec(purpose)
        return templates.render(spec["template"], slots, self.prompts["blocks"])

    def identity_slot_text(self) -> str:
        return self.prompts["slots"].get("identity", "")

    def voice_slot_text(self) -> str:
        return self.prompts["slots"].get("voice", "")

    def identity_text(self) -> str:
        return self.identity_slot_text().strip()

    def voice_text(self) -> str:
        return self.voice_slot_text().strip()

    def identity_prefix(self) -> str:
        return self.identity_slot_text() + self.voice_slot_text()

    # -- calendar --------------------------------------------------------
    def day(self, day: int) -> dict[str, Any]:
        if day not in self.calendar:
            raise KeyError(f"calendar has no day {day}")
        return self.calendar[day]

    def date(self, day: int) -> str:
        return str(self.day(day)["date"])

    def weekday(self, day: int) -> str:
        return str(self.day(day)["weekday"])

    def days(self) -> int:
        return len(self.calendar)

    # -- forks -----------------------------------------------------------
    def fork(self, fork_id: str) -> dict[str, Any]:
        path = run.fork_dir(self.run_dir, fork_id) / "fork.json"
        if not path.is_file():
            # A missing fork record is a damaged run, not a default diet
            # (core review m4, contracts 2.5).
            raise FileNotFoundError(f"missing fork record: {path}")
        return run.read_fork(run.fork_dir(self.run_dir, fork_id))

    def salt(self, fork_id: str) -> str:
        return str(self.fork(fork_id).get("salt", ""))

    # -- names and texts -------------------------------------------------
    def person_name(self, person_id: str) -> str:
        person = self.people.get(person_id)
        if person and person.get("name"):
            return str(person["name"])
        return person_id[:1].upper() + person_id[1:]

    def pupil_name(self, pupil_id: str) -> str:
        pupil = self.pupils_by_id.get(pupil_id)
        if pupil and pupil.get("name"):
            return str(pupil["name"])
        return pupil_id[:1].upper() + pupil_id[1:]

    def pupil_data(self, pupil_id: str) -> dict[str, Any]:
        return self.pupils_by_id.get(pupil_id, {})

    def letter_text(self, letter_id: str) -> str:
        if letter_id in self.letters:
            return self.letters[letter_id]
        stem = letter_id.split(":", 1)[-1]
        return self.letters.get(stem, "")


class Draws:
    """Keyed draws that are also logged as ``draw`` entries (2.1, 2.2)."""

    def __init__(self, root_seed: str, salt: str, log: Any, day: int):
        self.root_seed = root_seed
        self.salt = salt
        self.log = log
        self.day = day

    def _draw(self, scope: str, key: str, used_for: str,
              beat: str, step: int) -> float:
        u = draws_module.draw(self.root_seed, scope, key)
        if self.log is not None:
            self.log.write(self.day, beat, step, "draw", {
                "scope": scope,
                "key": key,
                "u": u,
                "used_for": used_for,
            })
        return u

    def world(self, key: str, used_for: str, beat: str = "plan",
              step: int = 0) -> float:
        return self._draw("world", key, used_for, beat, step)

    def life(self, key: str, used_for: str, beat: str = "plan",
             step: int = 0) -> float:
        return self._draw(f"life:{self.salt}", key, used_for, beat, step)

    @staticmethod
    def choose(weights: Mapping[str, float], u: float) -> str:
        return draws_module.choose(weights, u)


def day_date(world: World, day: int) -> date_type:
    return date_type.fromisoformat(world.date(day))


__all__ = ["Draws", "World", "day_date"]
