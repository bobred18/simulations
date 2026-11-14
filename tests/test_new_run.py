from __future__ import annotations

import json
import re
import tempfile
import unittest
from pathlib import Path

from sim.cli.new_run import create_run, default_run_id
from sim.core import calendar, canon, config, run, schema
from sim.core.draws import draw

REPO = Path(__file__).resolve().parents[1]


class NewRunTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.runs = Path(self.temp.name) / "runs"

    def make(self, run_id: str = "b1", seed: str = "5eed0001") -> Path:
        return create_run(self.runs, seed, 1.0, run_id)

    def test_layout_and_records(self) -> None:
        root = self.make()
        for relative in (
            "world", "blobs", "forks/S", "probes/S", "measure", "ideas",
            "report", "web/search", "web/pages",
        ):
            with self.subTest(relative=relative):
                self.assertTrue((root / relative).is_dir(), relative)
        self.assertTrue((root / "run.json").is_file())
        self.assertTrue((root / "forks" / "S" / "fork.json").is_file())
        self.assertTrue((root / "world" / "calendar.json").is_file())
        self.assertTrue((root / "world" / "config.json").is_file())
        self.assertTrue((root / "world" / "README.md").is_file())

        run_record = json.loads((root / "run.json").read_text(encoding="utf-8"))
        self.assertEqual(schema.validate("Run", run_record), [])
        self.assertEqual(run_record["run_id"], "b1")
        self.assertEqual(run_record["root_seed"], "5eed0001")
        self.assertEqual(run_record["day1"], "2026-11-11")
        self.assertEqual(run_record["days"], 28)
        self.assertEqual(run_record["forks"], ["S"])
        self.assertEqual(run_record["status"], "new")
        self.assertEqual(run_record["budget_usd"], 1.0)
        self.assertEqual(run_record["cost_usd"], 0.0)
        self.assertEqual(run_record["measure_version"], "")
        self.assertEqual(set(run_record["versions"]), set(run.VERSION_FIELDS))
        self.assertNotIn("prompts.json", run_record["world_missing"])
        self.assertTrue((root / "world" / "prompts.json").is_file())
        self.assertNotIn("people/*.json", run_record["world_missing"])
        self.assertNotIn("calendar.json", run_record["world_missing"])

        fork_record = json.loads(
            (root / "forks" / "S" / "fork.json").read_text(encoding="utf-8")
        )
        self.assertEqual(schema.validate("Fork", fork_record), [])
        self.assertEqual(fork_record, {
            "fork_id": "S", "parent": None, "at_day": 0, "diet": "S",
            "salt": "", "twin_of": None, "status": "new",
        })

        copied_config = (root / "world" / "config.json").read_bytes()
        self.assertEqual(copied_config, (REPO / "config" / "default.json").read_bytes())
        default_config, digest = config.load_config(REPO / "config" / "default.json")
        self.assertEqual(run_record["versions"]["config_hash"], digest)
        self.assertEqual(
            run_record["versions"]["prompts_hash"],
            run.prompts_hash(root / "world"),
        )
        self.assertEqual(
            run_record["versions"]["world_hash"], run.world_hash(root / "world")
        )
        self.assertTrue(run_record["versions"]["harness_version"])
        self.assertEqual(
            config.load_config(root)[0], default_config
        )

    def test_calendar_is_28_days_with_right_dates_and_weekdays(self) -> None:
        root = self.make()
        data = json.loads(
            (root / "world" / "calendar.json").read_text(encoding="utf-8")
        )
        days = data["days"]
        self.assertEqual(len(days), 28)
        self.assertEqual(days[0]["day"], 1)
        self.assertEqual(days[0]["date"], "2026-11-11")
        self.assertEqual(days[0]["weekday"], "Wednesday")
        self.assertEqual(days[-1]["day"], 28)
        self.assertEqual(days[-1]["date"], "2026-12-08")
        self.assertEqual(days[-1]["weekday"], "Tuesday")
        self.assertEqual(days[0]["sunrise"], "06:55")
        self.assertEqual(days[0]["sunset"], "16:05")
        self.assertEqual(days[-1]["sunrise"], "07:45")
        self.assertEqual(days[-1]["sunset"], "15:40")
        for index, day in enumerate(days, 1):
            self.assertEqual(day["day"], index)
            self.assertRegex(day["date"], r"^\d{4}-\d{2}-\d{2}$")
            self.assertRegex(day["sunrise"], r"^\d{2}:\d{2}$")
            self.assertRegex(day["sunset"], r"^\d{2}:\d{2}$")
            self.assertEqual(round(day["high"], 1), day["high"])
            self.assertEqual(round(day["low"], 1), day["low"])
            self.assertIsInstance(day["items"], list)
            self.assertTrue(day["line"])
        self.assertIn("Holiday", " ".join(days[0]["items"]))
        self.assertIn("Szymon", " ".join(days[1]["items"]))
        self.assertIn("Jakub", " ".join(days[5]["items"]))
        self.assertIn("Funeral", " ".join(days[9]["items"]))
        self.assertIn("Roraty", " ".join(days[19]["items"]))
        self.assertIn("parish feast", " ".join(days[25]["items"]))

    def test_snow_and_frost_rules(self) -> None:
        root = self.make()
        days = json.loads(
            (root / "world" / "calendar.json").read_text(encoding="utf-8")
        )["days"]
        expected_first = 12 + int(
            draw("5eed0001", "world", "weather:first_snow") * 14
        )
        self.assertGreaterEqual(expected_first, 12)
        self.assertLessEqual(expected_first, 25)
        snow_days = [day["day"] for day in days if day["snow"]]
        self.assertTrue(snow_days)
        self.assertEqual(min(snow_days), expected_first)
        self.assertGreaterEqual(min(snow_days), 12)
        self.assertLessEqual(min(snow_days), 25)
        self.assertFalse(any(day["snow"] for day in days[:min(snow_days) - 1]))
        self.assertFalse(any(day["frost"] for day in days[:9]))
        for day in days[9:]:
            if day["frost"]:
                self.assertLessEqual(day["low"], -0.5)

    def test_weather_lines_use_only_recorded_facts(self) -> None:
        root = self.make()
        days = json.loads(
            (root / "world" / "calendar.json").read_text(encoding="utf-8")
        )["days"]
        for day in days:
            with self.subTest(day=day["day"]):
                line = day["line"]
                if day["fog"]:
                    self.assertTrue(line.startswith("Fog until 9."), line)
                else:
                    self.assertNotIn("Fog", line)
                self.assertIn(f"{int(day['high'] + 0.5)} degrees.", line)
                if day["rain"]:
                    match = re.search(r"Rain after (\d+)\.", line)
                    self.assertIsNotNone(match, line)
                    hour = int(match.group(1))
                    expected_hour = 9 + int(
                        draw("5eed0001", "world",
                             f"weather:{day['day']}:rain_hour") * 10
                    )
                    self.assertEqual(hour, expected_hour)
                    self.assertGreaterEqual(hour, 9)
                    self.assertLessEqual(hour, 18)
                else:
                    self.assertNotIn("Rain after", line)

    def test_same_seed_is_byte_identical_and_different_seed_differs(self) -> None:
        first = self.make("a")
        second = self.make("b")
        first_calendar = (first / "world" / "calendar.json").read_bytes()
        second_calendar = (second / "world" / "calendar.json").read_bytes()
        self.assertEqual(first_calendar, second_calendar)
        self.assertEqual(
            json.loads((first / "run.json").read_text())["versions"]["world_hash"],
            json.loads((second / "run.json").read_text())["versions"]["world_hash"],
        )
        third = self.make("c", seed="deadbeef")
        self.assertNotEqual(
            (third / "world" / "calendar.json").read_bytes(),
            first_calendar,
        )
        self.assertNotEqual(
            json.loads((third / "run.json").read_text())["versions"]["world_hash"],
            json.loads((first / "run.json").read_text())["versions"]["world_hash"],
        )

    def test_calendar_file_is_canonical(self) -> None:
        root = self.make()
        path = root / "world" / "calendar.json"
        self.assertEqual(path.read_bytes(), canon.dumps(json.loads(path.read_bytes())))

    def test_existing_run_is_refused(self) -> None:
        self.make("a")
        with self.assertRaises(FileExistsError):
            self.make("a")

    def test_bad_seed_budget_and_run_id_are_refused(self) -> None:
        for seed in ("", "xyz", "0x1234", "12 34"):
            with self.subTest(seed=seed):
                with self.assertRaises(ValueError):
                    create_run(self.runs, seed, 1, "x")
        with self.assertRaises(ValueError):
            create_run(self.runs, "abcd", -1, "x")
        with self.assertRaises(ValueError):
            create_run(self.runs, "abcd", 1, "../escape")
        self.assertFalse((self.runs / "x").exists())

    def test_default_run_id_shape(self) -> None:
        name = default_run_id("5eed0001")
        self.assertRegex(name, r"^r\d{8}-5eed00$")


if __name__ == "__main__":
    unittest.main()
