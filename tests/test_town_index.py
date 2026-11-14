"""The town index and its cards (contracts 7.6; decisions-5 P2; B4c choice 1)."""

from __future__ import annotations

import json
import re
import unittest
from pathlib import Path

from sim.world import index as index_module
from tests.support import REPO

TOWN = (REPO / "design" / "town.md").read_text(encoding="utf-8")
SEED = (REPO / "design" / "seed-person.md").read_text(encoding="utf-8")
IDS = json.loads((REPO / "world_src" / "ids.json").read_text(encoding="utf-8"))
INDEX = index_module.load_index(REPO / "world_src" / "index.json")

# Contracts 7.6 step 1: a card is 40 to 80 words.  For an entity with fewer
# words in the MODEL READS sections, the card takes what there is; these are
# those ids (reported with B4c).
SHORT_CARDS = frozenset({
    "alina", "allotments", "auto_serwis", "banas", "barbara_gawlik",
    "bedroom", "biedronka", "biedronka_fabryczna", "bogdan_szymczak",
    "bogusia", "borki", "bozena", "butcher", "ciesielski", "clinic",
    "cmentarna", "cukiernia", "dabrowka", "damian", "dariusz_gawlik", "dino",
    "edward", "elzbieta", "ewa", "fabryczna", "filial_church",
    "galeria_mirogoska", "garage", "grazyna", "halina", "helena", "henryk",
    "hospital_roundabout", "igielka", "iwona_grzelak", "iwona_kubacka",
    "jadwiga", "jakub", "jedrzejczak", "jerzy", "jozwiak", "julia",
    "kamil_szymczak", "kitchen", "kolejowa_crossing", "koscielna", "krystyna",
    "kubacki", "kubiak", "lesiak", "leszek", "level_crossing", "lewiatan",
    "lipowa", "marek", "market_ground", "marta", "miroslawa", "mlynska",
    "natalia", "office", "ogrodowa", "oksana", "oliwia", "osiedle",
    "parish_church", "patrycja", "pawel_jankowiak", "pharmacy_pod_orlem",
    "pko_bank", "pod_debem", "post_office", "primary_school",
    "railway_station", "retail_park", "rysiek", "school_complex",
    "sloneczna", "stadium", "stanislaw", "sybirakow_roundabout", "szkolna",
    "szymon", "targowa", "teresa", "three_maja", "tomasz_sowa", "town_hall",
    "weronika", "wiktor", "zabka", "zbigniew", "zenon", "zofia_grzelak",
})

# Jakub has no MODEL READS line: he is the letters, not a townsperson
# (contracts 3.2).  His one-word entry keeps ids.json complete.
NO_SOURCE_CARD = frozenset({"jakub"})


def _whole_word(term: str, text: str) -> bool:
    return re.search(r"(?<!\w)" + re.escape(term) + r"(?!\w)",
                     text, re.IGNORECASE) is not None


class PronounMapTests(unittest.TestCase):
    def test_whole_words_case_kept(self) -> None:
        mapped = index_module.pronoun_map(
            "She keeps hers. Her father, herself, and HER.")
        self.assertEqual(
            mapped, "You keeps yours. Your father, yourself, and YOUR.")

    def test_other_she_is_not_mapped_inside_words(self) -> None:
        self.assertEqual(index_module.pronoun_map("The shelf, usher, sherry."),
                         "The shelf, usher, sherry.")

    def test_sentences_keep_the_full_stop_and_ignore_decimals(self) -> None:
        self.assertEqual(
            index_module.sentences("It costs 4.90 zł. The next is 6.00 zł."),
            ["It costs 4.90 zł.", "The next is 6.00 zł."])


class TownIndexDataTests(unittest.TestCase):
    def test_every_ids_id_has_an_entry(self) -> None:
        for person_id in IDS["people"]:
            with self.subTest(kind="person", id=person_id):
                self.assertIn(person_id, INDEX)
                self.assertEqual(INDEX[person_id]["kind"], "person")
        for place_id in IDS["places"]:
            with self.subTest(kind="place", id=place_id):
                self.assertIn(place_id, INDEX)
        self.assertIn("sulmierz", INDEX)
        self.assertEqual(INDEX["sulmierz"]["kind"], "town")
        self.assertEqual(INDEX["mirogoszcz"]["kind"], "town")

    def test_kind_counts(self) -> None:
        counts = {"person": 0, "place": 0, "town": 0}
        for entry in INDEX.values():
            counts[entry["kind"]] += 1
        self.assertEqual(counts, {"person": 50, "place": 64, "town": 2})

    def test_display_names_match_ids(self) -> None:
        for entry_id, name in IDS["people"].items():
            self.assertEqual(INDEX[entry_id]["name"], name)
        for entry_id, name in IDS["places"].items():
            self.assertEqual(INDEX[entry_id]["name"], name)
        self.assertEqual(INDEX["sulmierz"]["name"], "Sulmierz")

    def test_sources_are_section_references(self) -> None:
        for entry in INDEX.values():
            self.assertTrue(entry["sources"], entry["id"])
            for source in entry["sources"]:
                self.assertRegex(source, r"^(town|seed-person)\.md §\d+$")

    def test_word_counts(self) -> None:
        for entry in INDEX.values():
            count = len(entry["card"].split())
            with self.subTest(id=entry["id"], words=count):
                self.assertLessEqual(count, 80)
                if count < 40:
                    self.assertIn(entry["id"], SHORT_CARDS)
                else:
                    self.assertNotIn(entry["id"], SHORT_CARDS)

    def test_every_sentence_is_a_substring_of_a_model_reads_section(self) -> None:
        sources = index_module.sentence_sources(TOWN, SEED)
        checked = 0
        for entry in INDEX.values():
            if entry["id"] in NO_SOURCE_CARD:
                continue
            for sentence in index_module.sentences(entry["card"]):
                checked += 1
                with self.subTest(id=entry["id"], sentence=sentence):
                    self.assertTrue(
                        any(index_module.sentence_in_source(sentence, source)
                            for source in sources),
                        f"{entry['id']}: {sentence!r} is not in a source")
        self.assertGreater(checked, 200)

    def test_every_sentence_starts_upper_case_or_with_a_digit(self) -> None:
        for entry in INDEX.values():
            for sentence in index_module.sentences(entry["card"]):
                with self.subTest(id=entry["id"], sentence=sentence):
                    first = sentence[:1]
                    self.assertTrue(
                        first.isupper() or first.isdigit(),
                        f"{entry['id']}: {sentence!r} starts lower-case")

    def test_no_tell_forbidden_line_or_feeling_word(self) -> None:
        feelings = {
            line.strip()
            for line in (REPO / "world_src" / "feelings.txt")
            .read_text(encoding="utf-8").splitlines() if line.strip()
        }
        forbidden = [
            line.strip() for line in
            (REPO / "world_src" / "forbidden.txt")
            .read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.strip().startswith("#")
        ]
        tells: list[str] = []
        for path in sorted((REPO / "world_src" / "people").glob("*.json")):
            person = json.loads(path.read_text(encoding="utf-8"))
            for secret in person.get("secrets", []):
                tells.extend(secret.get("tells", []))
        for entry in INDEX.values():
            card = entry["card"]
            for word in feelings:
                with self.subTest(id=entry["id"], word=word):
                    self.assertFalse(
                        re.search(r"(?<!\w)" + re.escape(word) + r"(?!\w)",
                                  card, re.IGNORECASE),
                        f"{entry['id']} holds the feeling word {word!r}")
            for line in forbidden:
                self.assertFalse(_whole_word(line, card),
                                 f"{entry['id']} holds {line!r}")
            for tell in tells:
                self.assertFalse(_whole_word(tell, card),
                                 f"{entry['id']} holds the tell {tell!r}")

    def test_aliases_are_lower_case_and_unique(self) -> None:
        seen: dict[str, str] = {}
        for entry in INDEX.values():
            for alias in entry["aliases"]:
                self.assertEqual(alias, alias.lower())
                self.assertNotIn(alias, seen,
                                 f"{alias!r} on {entry['id']} and {seen.get(alias)}")
                seen[alias] = entry["id"]

    def test_every_go_entry_has_hours_and_an_outdoor_flag(self) -> None:
        places = {entry["id"] for entry in INDEX.values()
                  if entry["go"] is not None}
        self.assertEqual(places, {
            "allotments", "biedronka", "cemetery", "dabrowka_bend", "dino",
            "lake", "lewiatan", "orlen", "parish_church", "railway_station",
            "retail_park", "rynek", "stadium", "zabka",
        })
        for place_id in places:
            go = INDEX[place_id]["go"]
            self.assertIsInstance(go["outdoor"], bool)
            self.assertTrue(go["hours"] == "always" or isinstance(go["hours"], dict))


class ResolutionTests(unittest.TestCase):
    def test_id_exact_alias_and_free_text(self) -> None:
        self.assertEqual(index_module.resolve(INDEX, "garage")["id"], "garage")
        self.assertEqual(
            index_module.resolve(INDEX, "the garage")["id"], "garage")
        self.assertEqual(
            index_module.resolve(INDEX, "Halina's shopping, then Igiełka")["id"],
            "igielka")
        self.assertEqual(
            index_module.resolve(INDEX, "Sulmierz")["id"], "sulmierz")
        self.assertEqual(
            index_module.resolve(INDEX, "Mirogoszcz")["id"], "mirogoszcz")
        self.assertIsNone(index_module.resolve(INDEX, "no such place"))

    def test_resolve_many_keeps_first_two_distinct(self) -> None:
        rows = index_module.resolve_many(
            INDEX, ["the garage", "garage", "home", "kitchen"], limit=2)
        self.assertEqual([row["id"] for row in rows], ["garage", "home"])
        one = index_module.resolve_many(INDEX, ["rynek", "zabka"], limit=1)
        self.assertEqual([row["id"] for row in one], ["rynek"])


class GoTests(unittest.TestCase):
    def test_dry_wednesday_offers_by_id(self) -> None:
        rows = index_module.go_offers(
            INDEX, "Wednesday", "18:10", {"rain": False, "snow": False})
        self.assertEqual([row["id"] for row in rows],
                         ["allotments", "biedronka", "cemetery", "dabrowka_bend"])

    def test_rain_removes_outdoor_places(self) -> None:
        rows = index_module.go_offers(
            INDEX, "Wednesday", "18:10", {"rain": True, "snow": False})
        self.assertEqual([row["id"] for row in rows],
                         ["biedronka", "dino", "lewiatan", "orlen"])

    def test_snow_removes_outdoor_places(self) -> None:
        rows = index_module.go_offers(
            INDEX, "Saturday", "18:10", {"rain": False, "snow": True})
        self.assertEqual([row["id"] for row in rows],
                         ["biedronka", "dino", "lewiatan", "orlen"])

    def test_sunday_and_closed_hours(self) -> None:
        rows = index_module.go_offers(
            INDEX, "Sunday", "18:10", {"rain": False, "snow": False})
        self.assertEqual([row["id"] for row in rows],
                         ["allotments", "cemetery", "dabrowka_bend", "lake"])
        self.assertFalse(index_module.is_open(
            INDEX["biedronka"], "Sunday", "10:00", {}))
        self.assertFalse(index_module.is_open(
            INDEX["retail_park"], "Wednesday", "20:30", {}))
        self.assertTrue(index_module.is_open(
            INDEX["orlen"], "Sunday", "22:30", {}))
        self.assertTrue(index_module.is_open(
            INDEX["zabka"], "Sunday", "22:30", {}))
        self.assertFalse(index_module.is_open(
            INDEX["parish_church"], "Wednesday", "12:00", {}))

    def test_street_line_and_go_line(self) -> None:
        self.assertEqual(index_module.street_of(INDEX["zabka"]), "Rynek 15")
        self.assertEqual(index_module.street_of(INDEX["parish_church"]),
                         "Kościelna 1")
        self.assertEqual(index_module.street_of(INDEX["rynek"]), "")
        self.assertEqual(index_module.go_line(INDEX["zabka"]),
                         "Żabka, Rynek 15")
        self.assertEqual(index_module.go_line(INDEX["rynek"]), "The Rynek")


if __name__ == "__main__":
    unittest.main()
