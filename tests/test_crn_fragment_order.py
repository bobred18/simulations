"""T34: weighted life draws over fragments ignore the fork prefix of ids.

Contracts 2.2: forks A to E keep the empty salt, so two forks in the same
state with the same diet draw the same (common random numbers).  Core review
M2 took the fork id out of the draw *keys*.  The weighted picks (recall, dream
and the harvester's collision pairs) still ordered their candidates by the
full id inside ``choose``.  Children A and E of fork C then sort their own
fragments on opposite sides of the inherited ``C-…`` ones
(``A-11-01 < C-08-01 < E-11-01``), so the same u picked different fragments.
"""

from __future__ import annotations

import unittest

from sim.ideas.harvest import collision_pairs
from sim.night import dream, recall
from sim.night.keys import draw_id_map, fragment_draw_id
from sim.world.world import Draws
from tests import support

U_GRID = [index / 40 for index in range(40)]


class FixedDraws:
    """A ``Draws`` stand-in whose every life draw returns ``u``."""

    def __init__(self, u: float) -> None:
        self.u = u
        self.salt = ""
        self.root_seed = "5eed0034"

    def life(self, key, used_for, beat="plan", step=0) -> float:
        return self.u

    choose = staticmethod(Draws.choose)


def _fragment(fragment_id: str, day: int, **extra) -> dict:
    fragment = {
        "id": fragment_id,
        "day": day,
        "people": [],
        "place": None,
        "feeling": "none",
        "salience": 2,
        "strength": 1.0,
        "retrievable": True,
        "text": f"text {fragment_id}",
    }
    fragment.update(extra)
    return fragment


def _child_memory(child: str) -> list[dict]:
    """The same state as seen by child ``child`` of fork C (forked at day 10)."""
    return [
        _fragment("M01", -400),
        _fragment("S-03-01", 3),
        _fragment("C-08-01", 8),
        _fragment("C-09-02", 9, people=["oliwia"]),
        _fragment(f"{child}-11-01", 11),
        _fragment(f"{child}-12-01", 12, people=["rysiek"]),
        _fragment(f"{child}-12-told-rysiek-00", 12),
    ]


def _draw_ids(fragment) -> str | None:
    return None if fragment is None else fragment_draw_id(fragment)


class WeightedPickOrderTests(unittest.TestCase):
    def test_recall_weighted_pick_is_the_same_for_children_a_and_e(self) -> None:
        for u in U_GRID:
            with self.subTest(u=u):
                picks = [
                    recall._weighted_pick(_child_memory(child), FixedDraws(u),
                                          "recall:12:wake:0:mood", "test",
                                          "wake", 0)
                    for child in ("A", "E")
                ]
                self.assertEqual(_draw_ids(picks[0]), _draw_ids(picks[1]))

    def test_dream_weighted_pick_is_the_same_for_children_a_and_e(self) -> None:
        for u in U_GRID:
            with self.subTest(u=u):
                picks = [
                    dream._weighted(_child_memory(child), FixedDraws(u),
                                    "dream:12:old", "test", "strength", set())
                    for child in ("A", "E")
                ]
                self.assertEqual(_draw_ids(picks[0]), _draw_ids(picks[1]))

    def test_collision_pairs_are_the_same_for_children_a_and_e(self) -> None:
        config = support.default_config()
        picks = {}
        for child in ("A", "E"):
            pairs = collision_pairs(_child_memory(child), 2, 8, 14, config,
                                    Draws("5eed0034", "", None, 0))
            picks[child] = [(fragment_draw_id(first), fragment_draw_id(second))
                            for first, second in pairs]
        self.assertTrue(picks["A"])
        self.assertEqual(picks["A"], picks["E"])

    def test_draw_id_map_refuses_a_clash(self) -> None:
        with self.assertRaises(ValueError):
            draw_id_map([_fragment("A-08-01", 8), _fragment("C-08-01", 8)])
        mapped = draw_id_map([_fragment("M01", -1), _fragment("A-08-01", 8)])
        self.assertEqual(sorted(mapped), ["08-01", "M01"])


if __name__ == "__main__":
    unittest.main()
