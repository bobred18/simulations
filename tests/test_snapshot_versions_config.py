from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from sim.core import canon, config, fsutil, run, schema
from sim.day import stub_templates


class SnapshotTests(unittest.TestCase):
    def test_write_read_and_sha_sidecar(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            fork = Path(temp) / "forks" / "S"
            state = schema.fixture_fork_state()
            digest = run.write_snapshot(fork, 3, state)
            self.assertEqual(
                run.snapshot_path(fork, 3).name,
                "day-03.state.json",
            )
            self.assertEqual(
                run.snapshot_path(fork, 3).read_bytes(),
                canon.dumps(state),
            )
            self.assertEqual(digest, canon.sha256_hex(canon.dumps(state)))
            self.assertEqual(
                run.snapshot_hash_path(fork, 3).read_text(encoding="ascii"),
                digest + "\n",
            )
            self.assertEqual(run.read_snapshot(fork, 3), state)

    def test_corrupt_one_byte_raises(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            fork = Path(temp) / "forks" / "S"
            run.write_snapshot(fork, 0, {"day": 0, "name": "Dorota"})
            path = run.snapshot_path(fork, 0)
            data = bytearray(path.read_bytes())
            data[0] = data[0] ^ 1
            path.write_bytes(bytes(data))
            with self.assertRaises(run.SnapshotHashMismatch):
                run.read_snapshot(fork, 0)

    def test_missing_hash_raises(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            fork = Path(temp) / "forks" / "S"
            run.write_snapshot(fork, 0, {"day": 0})
            run.snapshot_hash_path(fork, 0).unlink()
            with self.assertRaises(run.SnapshotHashMismatch):
                run.read_snapshot(fork, 0)

    def test_write_snapshot_leaves_no_temporary_file(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            fork = Path(temp) / "forks" / "S"
            run.write_snapshot(fork, 1, {"day": 1})
            names = sorted(path.name for path in fork.iterdir())
            self.assertEqual(names, ["day-01.state.json", "day-01.state.sha256"])


class VersionTests(unittest.TestCase):
    def test_versions_are_the_four_replay_fields(self) -> None:
        self.assertEqual(set(run.Versions()), set(run.VERSION_FIELDS))

    def test_each_replay_version_must_match(self) -> None:
        base = run.Versions("h", "p", "w", "c")
        for field in run.VERSION_FIELDS:
            with self.subTest(field=field):
                other = run.Versions("h", "p", "w", "c")
                other[field] = "different"
                with self.assertRaises(run.VersionMismatch) as caught:
                    run.check_versions(base, other)
                self.assertIn(field, caught.exception.fields)

    def test_harness_version_hashes_sim_code_not_git(self) -> None:
        # T32: it was git HEAD, so a letter or docs commit broke replay of
        # run c1 mid-run.  Now only the Python files under sim/ count.
        with tempfile.TemporaryDirectory() as temp:
            repo = Path(temp)
            (repo / "sim" / "core").mkdir(parents=True)
            (repo / "sim" / "core" / "a.py").write_bytes(b"x = 1\n")
            (repo / "sim" / "b.py").write_bytes(b"y = 2\n")
            first = run.harness_version(repo)
            self.assertTrue(first.startswith(run.HARNESS_PREFIX))
            self.assertEqual(run.harness_version(repo), first)

            # Docs, config, design files, caches and git state do not count.
            (repo / "HANDOFF.md").write_text("notes\n", encoding="utf-8")
            (repo / "config").mkdir()
            (repo / "config" / "default.json").write_text("{}", encoding="utf-8")
            (repo / "sim" / "README.md").write_text("doc\n", encoding="utf-8")
            (repo / "sim" / "__pycache__").mkdir()
            (repo / "sim" / "__pycache__" / "c.py").write_bytes(b"z = 3\n")
            (repo / ".git").mkdir()
            (repo / ".git" / "HEAD").write_text("ref: x\n", encoding="utf-8")
            self.assertEqual(run.harness_version(repo), first)

            # CRLF line endings hash like LF.
            (repo / "sim" / "b.py").write_bytes(b"y = 2\r\n")
            self.assertEqual(run.harness_version(repo), first)

            # A code change, a new module or a rename changes it.
            (repo / "sim" / "b.py").write_bytes(b"y = 3\n")
            changed = run.harness_version(repo)
            self.assertNotEqual(changed, first)
            (repo / "sim" / "b.py").write_bytes(b"y = 2\n")
            (repo / "sim" / "d.py").write_bytes(b"")
            self.assertNotEqual(run.harness_version(repo), first)
            (repo / "sim" / "d.py").unlink()
            (repo / "sim" / "b.py").rename(repo / "sim" / "e.py")
            self.assertNotEqual(run.harness_version(repo), first)

    def test_harness_version_of_this_repo_is_stable(self) -> None:
        version = run.harness_version()
        self.assertTrue(version.startswith(run.HARNESS_PREFIX))
        self.assertEqual(len(version), len(run.HARNESS_PREFIX) + 64)
        self.assertEqual(run.harness_version(), version)


class ConfigTests(unittest.TestCase):
    def test_default_config_and_hash(self) -> None:
        loaded, digest = config.load_config()
        self.assertEqual(loaded["purposes"]["ping"]["model"], "deepseek-flash")
        self.assertEqual(digest, canon.canonical_hash(loaded))
        self.assertEqual(loaded["P_EVENT"]["S"], 0.6)
        self.assertEqual(set(loaded["models"]),
                         {"deepseek-flash", "deepseek-v4-pro"})
        self.assertEqual(
            loaded["models"]["deepseek-flash"],
            {
                "input_cache_hit": 0.006,
                "input_cache_miss": 0.3,
                "output": 1.2,
                "peak": {
                    "input_cache_hit": 0.006,
                    "input_cache_miss": 0.3,
                    "output": 1.2,
                },
                "off_peak": {
                    "input_cache_hit": 0.003,
                    "input_cache_miss": 0.15,
                    "output": 0.6,
                },
                "price_basis": "peak",
                "price_source": "https://api-docs.deepseek.com/quick_start/pricing",
                "price_checked": "2026-11-14",
            },
        )
        self.assertEqual(
            loaded["models"]["deepseek-v4-pro"]["input_cache_miss"], 1.32
        )
        self.assertEqual(
            loaded["price_source"],
            "https://api-docs.deepseek.com/quick_start/pricing",
        )
        self.assertEqual(loaded["price_checked"], "2026-11-14")

    def test_run_config_resolution(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "run"
            world = root / "world"
            world.mkdir(parents=True)
            payload = {"purposes": {"default": {"model": "deepseek-flash",
                                                "params": {}}},
                       "models": {}}
            fsutil.write_json_atomic(world / "config.json", payload)
            loaded, digest = config.load_config(root)
            self.assertEqual(loaded, payload)
            self.assertEqual(digest, canon.canonical_hash(payload))
            resolved, _ = config.load_config(world)
            self.assertEqual(resolved, payload)

    def test_missing_config_raises(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            with self.assertRaises(FileNotFoundError):
                config.load_config(temp)


class WorldHashingTests(unittest.TestCase):
    def test_world_hash_is_sorted_and_excludes_config(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            world = Path(temp) / "world"
            world.mkdir()
            (world / "b.txt").write_bytes(b"b\n")
            (world / "a.txt").write_bytes(b"a\n")
            (world / "config.json").write_bytes(b'{"x":1}\n')
            first = run.world_hash(world)
            (world / "config.json").write_bytes(b'{"x":2}\n')
            self.assertEqual(run.world_hash(world), first)
            expected = canon.canonical_hash([
                ["a.txt", canon.sha256_hex(b"a\n")],
                ["b.txt", canon.sha256_hex(b"b\n")],
            ])
            self.assertEqual(first, expected)
            (world / "calendar.json").write_bytes(b'{"days":[]}\n')
            self.assertNotEqual(run.world_hash(world), first)

    def test_n6_prompts_hash_uses_the_stub_registry_when_missing(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            world = Path(temp) / "world"
            world.mkdir()
            self.assertEqual(
                run.prompts_hash(world),
                canon.canonical_hash(stub_templates.STUB_PROMPTS),
            )
            (world / "prompts.json").write_bytes(b'{"p":1}\n')
            self.assertEqual(
                run.prompts_hash(world),
                canon.sha256_hex(b'{"p":1}\n'),
            )

    def test_world_missing_lists_expected_files(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            world = Path(temp) / "world"
            world.mkdir()
            missing = run.world_missing(world)
            self.assertIn("deck.jsonl", missing)
            self.assertIn("prompts.json", missing)
            self.assertIn("letters/day-06.md", missing)
            self.assertIn("people/*.json", missing)
            (world / "people").mkdir()
            (world / "people" / "rysiek.json").write_text("{}", encoding="utf-8")
            self.assertNotIn("people/*.json", run.world_missing(world))


if __name__ == "__main__":
    unittest.main()
