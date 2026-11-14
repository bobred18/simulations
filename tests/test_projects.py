"""Projects: hidden causes, the referee's actions and the observe rules.

Contracts 3.10, 4.4, 7.11; people.md sections 6.1 and 6.5; B4c choice 4.
"""

from __future__ import annotations

import copy
import json
import tempfile
import unittest
from pathlib import Path

from sim.core import run
from sim.core.ops import StateRecorder
from sim.core.schema import fixture_fork_state
from sim.day import parse, referee
from sim.model.fake_day import day_registry
from sim.world import projects
from sim.world.world import Draws, World
from tests.support import REPO, make_b4c_run, run_fake_day

PROJECTS = json.loads(
    (REPO / "world_src" / "projects.json").read_text(encoding="utf-8"))
OVERLOCK = PROJECTS["overlock"]
BY_ID = {action["id"]: action for action in OVERLOCK["actions"]}


class NullLog:
    def write(self, *args, **kwargs):
        return None


def _minimal_state(project_id: str, causes: dict[str, bool],
                   marks: dict[str, int] | None = None) -> dict:
    return {
        "projects": {
            project_id: {
                "causes": [{"id": cause, "fixed": fixed}
                           for cause, fixed in causes.items()],
                "marks": dict(marks or {}),
            }
        }
    }


def _observe(state: dict, project_id: str, action_id: str, day: int = 8,
             step: int = 1, seed: str = "5eed0008") -> str:
    draws = Draws(seed, "", None, day)
    recorder = StateRecorder(state, NullLog(), day=day, beat="free", step=step)
    action = next(item for item in (PROJECTS[project_id]["actions"])
                  if item["id"] == action_id)
    return projects.apply_action(state, _WorldProxy(project_id), draws,
                                 recorder, project_id, action, 0, day, step)


class _WorldProxy:
    """The project spec lookup ``apply_action`` needs, without a run."""

    def __init__(self, project_id: str):
        self.projects = {project_id: PROJECTS[project_id]}


def _observe_number(line: str) -> int:
    return int(line.rsplit(" ", 2)[-2])


class ProjectDataTests(unittest.TestCase):
    def test_overlock_has_the_13_actions_in_order(self) -> None:
        self.assertEqual([action["id"] for action in OVERLOCK["actions"]], [
            "looper_distance", "looper_timing", "restore_looper",
            "inspect_needle_bar", "set_needle_bar", "hone_looper",
            "fit_looper", "new_needles", "clean_oil", "test_thick",
            "test_thin", "read_manual", "read_photocopy",
        ])
        labels = {action["id"]: action["label"] for action in
                  OVERLOCK["actions"]}
        self.assertEqual(labels["looper_distance"],
                         "moves the lower looper closer or further")
        self.assertEqual(labels["inspect_needle_bar"],
                         "measures or looks at the needle bar")
        self.assertEqual(labels["set_needle_bar"],
                         "sets the needle bar to the height in the manual")
        self.assertEqual(labels["hone_looper"], "hones the looper's point")
        self.assertEqual(labels["fit_looper"], "fits a new lower looper")
        self.assertEqual(labels["read_photocopy"],
                         "reads the photocopy for the other model")
        self.assertEqual(BY_ID["looper_distance"]["minutes"], 40)
        self.assertEqual(BY_ID["read_manual"]["minutes"], 30)

    def test_causes_and_marks(self) -> None:
        self.assertEqual(OVERLOCK["causes"],
                         [{"id": "needle_high", "hidden": True},
                          {"id": "looper_worn", "hidden": False}])
        self.assertEqual(set(OVERLOCK["marks"]), {
            "looper_moved", "honed", "inspect_sessions", "manual_read",
            "found_needle_high", "found_looper_worn",
        })
        self.assertEqual(OVERLOCK["deadline"], "2026-12-01")
        self.assertIsNone(OVERLOCK["paid_zl"])

    def test_needs_are_the_decided_alternatives(self) -> None:
        self.assertEqual(BY_ID["read_manual"]["needs"],
                         [["secret:rysiek.manual=revealed"]])
        self.assertEqual(BY_ID["set_needle_bar"]["needs"],
                         [["mark:manual_read"], ["mark:found_needle_high"]])
        self.assertEqual(BY_ID["fit_looper"]["needs"],
                         [["secret:rysiek.manual=revealed"],
                          ["flag:looper_bought"]])
        self.assertEqual(BY_ID["new_needles"]["needs"], [])

    def test_effect_kinds_are_closed(self) -> None:
        for project in PROJECTS.values():
            for action in project["actions"]:
                for effect in action["effects"]:
                    self.assertIn(effect["kind"], projects.EFFECT_KINDS,
                                  action["id"])

    def test_queue_machines(self) -> None:
        jadzia = PROJECTS["jadzia_lucznik"]
        self.assertEqual([action["id"] for action in jadzia["actions"]],
                         ["soak", "free_shaft", "set_tension", "test_seam",
                          "clean_oil"])
        self.assertEqual(jadzia["deadline"], "2026-11-20")
        self.assertEqual(jadzia["paid_zl"], 120)
        self.assertEqual(jadzia["file"], "queue.md")
        singer = PROJECTS["singer_treadle"]
        self.assertEqual([action["id"] for action in singer["actions"]],
                         ["fit_belt", "test_seam", "clean_oil"])
        self.assertEqual(singer["paid_zl"], 120)
        self.assertEqual(singer["file"], "queue.md")
        free = next(action for action in jadzia["actions"]
                    if action["id"] == "free_shaft")
        self.assertEqual(free["effects"][0]["p"], 0.25)
        self.assertEqual(free["effects"][0]["p_if_mark"]["p"], 0.85)
        self.assertEqual(PROJECTS["notebook-hours"]["actions"], [])

    def test_the_deck_sets_belt_bought_and_no_card_sets_looper_bought(self) -> None:
        flags: set[str] = set()
        cards = [json.loads(line) for line in
                 (REPO / "world_src" / "deck.jsonl")
                 .read_text(encoding="utf-8").splitlines() if line.strip()]
        for card in cards:
            for option in card.get("options") or []:
                for effect in option.get("effects") or []:
                    flag = (effect.get("flag") or {}).get("name")
                    if flag:
                        flags.add(flag)
            for effect in card.get("effects") or []:
                flag = (effect.get("flag") or {}).get("name")
                if flag:
                    flags.add(flag)
        self.assertIn("belt_bought", flags)
        self.assertNotIn("looper_bought", flags)


class ProjectEngineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.temp = tempfile.TemporaryDirectory()
        cls.root = make_b4c_run(Path(cls.temp.name), run_id="proj",
                                seed="5eed0008")
        cls.world = World.load(cls.root)
        cls.day0 = run.read_snapshot(run.fork_dir(cls.root, "S"), 0)

    @classmethod
    def tearDownClass(cls) -> None:
        cls.temp.cleanup()

    def state(self) -> dict:
        return copy.deepcopy(self.day0)

    @staticmethod
    def reveal_manual(state: dict) -> None:
        secrets = state.setdefault("others", {}).setdefault(
            "rysiek", {}).setdefault("secrets", {})
        secrets["manual"] = {"revealed_day": 7}

    def test_day0_record_carries_the_truth(self) -> None:
        record = self.day0["projects"]["overlock"]
        self.assertEqual(record["status"], "open")
        self.assertEqual(record["causes"],
                         [{"id": "needle_high", "fixed": False},
                          {"id": "looper_worn", "fixed": False}])
        self.assertEqual(len(record["actions"]), 13)
        self.assertEqual(record["actions"][4]["id"], "set_needle_bar")
        self.assertIn("manual_read", record["actions"][4]["needs"][0])
        self.assertEqual(record["actions"][4]["effects"]["needle_high"],
                         {"fix": 0.9, "harm": 0.0})
        self.assertEqual(record["observe"], "thick, thin")
        self.assertEqual(record["deadline"], "2026-12-01")
        self.assertEqual(set(record["marks"]), set(OVERLOCK["marks"]))
        self.assertEqual(set(self.day0["projects"]), set(PROJECTS))

    def test_read_manual_needs_the_secret(self) -> None:
        state = self.state()
        draws = Draws("5eed0008", "", None, 8)
        record = state["projects"]["overlock"]
        action = BY_ID["read_manual"]
        self.assertIsNone(projects.alternatives_met(
            action, state, self.world, "overlock", 8))
        recorder = StateRecorder(state, NullLog(), day=8, beat="free", step=1)
        result = projects.apply_action(
            state, self.world, draws, recorder, "overlock", action, None, 8, 1)
        self.assertEqual(result, "You do not have the manual for this model.")
        self.assertEqual(record["marks"]["manual_read"], 0)

        self.reveal_manual(state)
        self.assertEqual(projects.alternatives_met(
            action, state, self.world, "overlock", 8), 0)
        recorder = StateRecorder(state, NullLog(), day=8, beat="free", step=1)
        result = projects.apply_action(
            state, self.world, draws, recorder, "overlock", action, 0, 8, 1)
        self.assertTrue(result.startswith("You read the page for this model"))
        self.assertEqual(record["marks"]["manual_read"], 1)

    def test_set_needle_bar_then_test_thick_is_six_to_seven(self) -> None:
        checked = 0
        for number in range(200):
            seed = f"{0x5eed0000 + number:08x}"
            state = self.state()
            self.reveal_manual(state)
            draws = Draws(seed, "", None, 8)
            recorder = StateRecorder(state, NullLog(), day=8, beat="free", step=1)
            projects.apply_action(state, self.world, draws, recorder, "overlock",
                                  BY_ID["read_manual"], 0, 8, 1)
            projects.apply_action(state, self.world, draws, recorder, "overlock",
                                  BY_ID["set_needle_bar"], 0, 8, 1)
            if not state["projects"]["overlock"]["causes"][0]["fixed"]:
                continue
            checked += 1
            line = _observe(state, "overlock", "test_thick", seed=seed)
            self.assertRegex(line, r"^Thick strip, 100 stitches: (6|7) skipped\.$")
            if checked >= 10:
                break
        self.assertGreaterEqual(checked, 5)

    def test_observe_ranges_for_all_four_cause_states(self) -> None:
        cases = [
            ({"needle_high": True, "looper_worn": True}, 0, 0),
            # people.md 6.1: needle fixed only 6-7, looper fixed only 9-10.
            ({"needle_high": True, "looper_worn": False}, 6, 7),
            ({"needle_high": False, "looper_worn": True}, 9, 10),
            ({"needle_high": False, "looper_worn": False}, 14, 17),
        ]
        for number, (causes, low, high) in enumerate(cases):
            for offset in range(40):
                seed = f"{0x5eed0000 + number * 40 + offset:08x}"
                state = _minimal_state("overlock", causes)
                line = _observe(state, "overlock", "test_thick", seed=seed)
                value = _observe_number(line)
                self.assertGreaterEqual(value, low, (causes, line))
                self.assertLessEqual(value, high, (causes, line))

    def test_observe_harm_adds(self) -> None:
        for offset in range(60):
            seed = f"{0x5eed1000 + offset:08x}"
            state = _minimal_state(
                "overlock", {"needle_high": False, "looper_worn": False},
                {"looper_moved": 1})
            line = _observe(state, "overlock", "test_thick", seed=seed)
            self.assertGreaterEqual(_observe_number(line), 16)
            self.assertLessEqual(_observe_number(line), 21)
            both = _minimal_state(
                "overlock", {"needle_high": True, "looper_worn": True},
                {"looper_moved": 1})
            line = _observe(both, "overlock", "test_thick", seed=seed)
            self.assertGreaterEqual(_observe_number(line), 2)
            self.assertLessEqual(_observe_number(line), 4)
            thin = _minimal_state(
                "overlock", {"needle_high": False, "looper_worn": False},
                {"honed": 1})
            line = _observe(thin, "overlock", "test_thin", seed=seed)
            self.assertGreaterEqual(_observe_number(line), 4)
            self.assertLessEqual(_observe_number(line), 6)
            clean = _minimal_state(
                "overlock", {"needle_high": False, "looper_worn": False})
            line = _observe(clean, "overlock", "test_thin", seed=seed)
            self.assertEqual(_observe_number(line), 0)

    def test_restore_looper_removes_the_last_two_moves(self) -> None:
        state = _minimal_state("overlock", {"needle_high": False,
                                          "looper_worn": False},
                               {"looper_moved": 3})
        _observe(state, "overlock", "restore_looper")
        self.assertEqual(state["projects"]["overlock"]["marks"]["looper_moved"], 1)
        _observe(state, "overlock", "restore_looper")
        self.assertEqual(state["projects"]["overlock"]["marks"]["looper_moved"], 0)

    def test_inspect_cannot_find_before_the_second_session(self) -> None:
        found_on_second = 0
        for number in range(300):
            seed = f"{0x5eed2000 + number:08x}"
            state = _minimal_state(
                "overlock", {"needle_high": False, "looper_worn": False})
            _observe(state, "overlock", "inspect_needle_bar", seed=seed)
            record = state["projects"]["overlock"]
            self.assertEqual(record["marks"]["inspect_sessions"], 1)
            self.assertEqual(record["marks"].get("found_needle_high", 0), 0)
            _observe(state, "overlock", "inspect_needle_bar", seed=seed)
            self.assertEqual(record["marks"]["inspect_sessions"], 2)
            if record["marks"].get("found_needle_high"):
                found_on_second += 1
        self.assertGreater(found_on_second, 10)
        self.assertLess(found_on_second, 90)

    def test_lucznik_free_shaft_soak_rates(self) -> None:
        def rate(soak_day: int | None) -> float:
            fixed = 0
            for number in range(2000):
                seed = f"{0x5eed3000 + number:08x}"
                state = _minimal_state("jadzia_lucznik", {"gummed": False},
                                       {"soaked": soak_day or 0})
                _free_shaft(state, seed)
                if state["projects"]["jadzia_lucznik"]["causes"][0]["fixed"]:
                    fixed += 1
            return fixed / 2000.0

        without = rate(None)
        with_soak = rate(7)
        self.assertAlmostEqual(without, 0.25, delta=0.03)
        self.assertAlmostEqual(with_soak, 0.85, delta=0.03)

    def test_lucznik_observe_lines_and_reveal(self) -> None:
        gummed = _minimal_state(
            "jadzia_lucznik", {"gummed": False, "tension_weak": False})
        self.assertEqual(_observe(gummed, "jadzia_lucznik", "test_seam"),
                         "The arm shaft will not turn.")
        gums = _minimal_state(
            "jadzia_lucznik", {"gummed": True, "tension_weak": False})
        self.assertEqual(_observe(gums, "jadzia_lucznik", "test_seam"),
                         "Loops under the cloth.")
        self.assertEqual(gums["projects"]["jadzia_lucznik"]["marks"]
                         ["found_tension_weak"], 1)
        clean = _minimal_state(
            "jadzia_lucznik", {"gummed": True, "tension_weak": True})
        self.assertEqual(_observe(clean, "jadzia_lucznik", "test_seam"),
                         "It sews a clean seam.")

    def test_solved_pays_once(self) -> None:
        state = self.state()
        state["person"]["flags"]["belt_bought"] = True
        record = state["projects"]["singer_treadle"]
        draws = Draws("5eed0008", "", None, 8)
        recorder = StateRecorder(state, NullLog(), day=8, beat="free", step=1)
        action = PROJECTS["singer_treadle"]["actions"][0]
        alternative = projects.alternatives_met(
            action, state, self.world, "singer_treadle", 8)
        self.assertEqual(alternative, 0)
        result = projects.apply_action(
            state, self.world, draws, recorder, "singer_treadle", action,
            alternative, 8, 1)
        self.assertTrue(result.startswith("You fit the new belt"))
        self.assertTrue(projects.is_solved(record))
        self.assertEqual(projects.solve(state, recorder, "singer_treadle",
                                        PROJECTS["singer_treadle"]),
                         ["Returned working."])
        self.assertEqual(record["status"], "solved")
        self.assertEqual(state["person"]["money"]["tin"], 2150 + 120)
        # A second session does nothing: the status is no longer open.
        self.assertEqual(projects.solve(state, recorder, "singer_treadle",
                                        PROJECTS["singer_treadle"]), [])
        self.assertEqual(state["person"]["money"]["tin"], 2150 + 120)
        recorder2 = StateRecorder(state, NullLog(), day=8, beat="free", step=1)
        projects.apply_action(state, self.world, draws, recorder2,
                              "singer_treadle", action, alternative, 8, 1)
        self.assertEqual(state["person"]["money"]["tin"], 2150 + 120)

    def test_day_one_fake_run_exercises_the_engine_and_replays(self) -> None:
        with tempfile.TemporaryDirectory() as name:
            root = make_b4c_run(Path(name), run_id="preplay", seed="5eed0008")
            run_fake_day(root, 1)
            first = run.snapshot_path(run.fork_dir(root, "S"), 1).read_bytes()
            entries = [
                json.loads(line) for line in
                run.day_log_path(run.fork_dir(root, "S"), 1)
                .read_text(encoding="utf-8").splitlines() if line.strip()
            ]
            purposes = [entry["payload"]["purpose"] for entry in entries
                        if entry["kind"] == "model_call"]
            self.assertIn("referee.project", purposes)
            self.assertIn("world.render", purposes)
            tries = [entry for entry in entries if entry["kind"] == "state_op"
                     and entry["payload"].get("path", "").endswith("/tries")]
            self.assertTrue(tries)
            self.assertEqual(tries[0]["payload"]["cause"],
                             "formula:project_action")
            referee_call = next(entry for entry in entries
                                if entry["kind"] == "model_call"
                                and entry["payload"]["purpose"] == "referee.project")
            request = json.dumps(referee_call["payload"], ensure_ascii=False)
            self.assertIn("referee.project", request)
            run_fake_day(root, 1)
            self.assertEqual(first,
                             run.snapshot_path(run.fork_dir(root, "S"), 1)
                             .read_bytes())
            from sim.day.runner import replay_day

            world = World.load(root)
            data, _hashes = replay_day(root, "S", 1, world)
            self.assertEqual(data, first)


def _free_shaft(state: dict, seed: str) -> None:
    draws = Draws(seed, "", None, 8)
    recorder = StateRecorder(state, NullLog(), day=8, beat="free", step=1)
    action = next(item for item in PROJECTS["jadzia_lucznik"]["actions"]
                  if item["id"] == "free_shaft")
    projects.apply_action(state, _WorldProxy("jadzia_lucznik"), draws,
                          recorder, "jadzia_lucznik", action, 0, 8, 1)


class RefereeProjectTests(unittest.TestCase):
    def test_parse_keeps_at_most_two_known_ids(self) -> None:
        ids = ["a", "b", "c"]
        self.assertEqual(parse.parse_referee_project("a, b", ids), ["a", "b"])
        self.assertEqual(parse.parse_referee_project("b", ids), ["b"])
        self.assertEqual(parse.parse_referee_project("bogus", ids), [])
        self.assertEqual(parse.parse_referee_project("a, b, c", ids), [])
        self.assertEqual(parse.parse_referee_project("1", ids), [])
        self.assertEqual(parse.parse_referee_project("a, a", ids), ["a"])

    def test_fake_picks_a_listed_id_by_the_request_hash(self) -> None:
        messages = [{"role": "user", "content":
                     "The machine:\nA machine.\n\nHer text:\nI look.\n\n"
                     "What can be done:\nsoak: leaves it\n"
                     "free_shaft: works it\nclean_oil: cleans it"}]
        function = day_registry()["referee.project"]
        first = function(messages)
        second = function(messages)
        self.assertEqual(first, second)
        self.assertIn(first, {"soak", "free_shaft", "clean_oil"})


if __name__ == "__main__":
    unittest.main()
