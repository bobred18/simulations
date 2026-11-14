from __future__ import annotations

import json
import unittest

from sim.world import build_src


class BuildSrcTests(unittest.TestCase):
    def test_cards_have_header_defaults_and_file_order(self) -> None:
        cards = build_src.cards_from_design()
        self.assertEqual(len(cards), 38)
        self.assertEqual(cards[0]["id"], "fx_roadworks")
        self.assertEqual(cards[-1]["id"], "tr_stop")
        by_id = {card["id"]: card for card in cards}
        roadworks = by_id["fx_roadworks"]
        self.assertEqual(roadworks["source"], {
            "type": "authored", "ref": "cards-people.md",
            "transposed": False, "real_people": [],
        })
        self.assertEqual(roadworks["date"], "2026-11-16")
        self.assertEqual(roadworks["window"]["time"], "07:00")
        self.assertEqual(roadworks["options"], None)
        self.assertEqual(roadworks["tags"], [])
        self.assertEqual(by_id["p1"]["trace"]["check_days"], [10])
        self.assertEqual(by_id["bg_party_invite"]["date"], "2026-11-14")

    def test_committed_cards_are_the_rebuild(self) -> None:
        committed = build_src.OUT_CARDS.read_bytes()
        self.assertEqual(build_src.cards_bytes(), committed)
        lines = [line for line in committed.split(b"\n") if line]
        self.assertEqual(len(lines), 38)
        self.assertTrue(committed.endswith(b"\n"))
        self.assertNotIn(b"\r", committed)
        # Opening the same design twice gives the same bytes.
        self.assertEqual(build_src.cards_bytes(), build_src.cards_bytes())

    def test_people_files_are_canonical_and_have_the_moves_row(self) -> None:
        people = build_src.people_from_design()
        self.assertEqual(sorted(people), [
            "bogusia", "marek", "rysiek", "teresa", "weronika", "zbigniew"])
        for person_id, payload in build_src.people_bytes(people).items():
            committed = (build_src.OUT_PEOPLE / f"{person_id}.json").read_bytes()
            self.assertEqual(payload, committed)
            self.assertNotIn(b"\r", committed)
            parsed = json.loads(committed)
            self.assertEqual(parsed["id"], person_id)
        teresa = json.loads((build_src.OUT_PEOPLE / "teresa.json").read_bytes())
        exam = next(item for item in teresa["agenda"]
                    if item["date"] == "2026-11-26")
        self.assertEqual(exam["moves"], [{
            "pupil_id": "damian", "from_time": "11:00", "to_time": "15:00",
        }])

    def test_write_all_is_deterministic(self) -> None:
        first = (build_src.cards_bytes(), build_src.people_bytes())
        second = (build_src.cards_bytes(), build_src.people_bytes())
        self.assertEqual(first, second)
        self.assertEqual(
            build_src.OUT_CARDS.read_bytes(), first[0])
        for person_id, payload in first[1].items():
            self.assertEqual(
                (build_src.OUT_PEOPLE / f"{person_id}.json").read_bytes(),
                payload)


if __name__ == "__main__":
    unittest.main()
