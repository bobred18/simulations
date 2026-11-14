from __future__ import annotations

import ast
import unittest
from pathlib import Path

import sim

NETWORK_ROOTS = {"socket", "ssl", "http", "urllib"}
# ``extract`` imports urllib.parse for urljoin only; it opens no connection.
NETWORK_ALLOWED = {
    "model/deepseek.py",
    "room/fetch.py",
    "room/extract.py",
}


def _network_offenders(path: Path) -> bool:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    modules: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            modules.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            modules.append(node.module)
    roots = {module.split(".", 1)[0] for module in modules}
    return bool(roots & NETWORK_ROOTS)


class ImportScanTests(unittest.TestCase):
    def test_only_allowed_modules_import_network_modules(self) -> None:
        root = Path(sim.__file__).resolve().parent
        offenders: list[str] = []
        seen: set[str] = set()
        for path in sorted(root.rglob("*.py")):
            if "__pycache__" in path.parts:
                continue
            relative = path.relative_to(root).as_posix()
            if _network_offenders(path):
                if relative not in NETWORK_ALLOWED:
                    offenders.append(relative)
                else:
                    seen.add(relative)
        self.assertEqual(offenders, [])
        self.assertTrue(
            "model/deepseek.py" in seen,
            "the DeepSeek adapter should import urllib",
        )
        self.assertTrue(
            "room/fetch.py" in seen,
            "the room fetcher should import the network modules",
        )

    def test_day_world_night_and_room_are_offline(self) -> None:
        import sim.day.beats
        import sim.day.runner
        import sim.night.night
        import sim.room.cache
        import sim.room.passage
        import sim.room.search
        import sim.room.web
        import sim.world.plan
        import sim.world.world

        root = Path(sim.__file__).resolve().parent
        offenders: list[str] = []
        for package in ("day", "world", "night"):
            directory = root / package
            self.assertTrue(directory.is_dir(), package)
            for path in sorted(directory.rglob("*.py")):
                if "__pycache__" in path.parts:
                    continue
                if _network_offenders(path):
                    offenders.append(path.relative_to(root).as_posix())

        room = root / "room"
        self.assertTrue(room.is_dir(), "room")
        for path in sorted(room.rglob("*.py")):
            if "__pycache__" in path.parts:
                continue
            # fetch.py is the network boundary; extract.py imports only
            # urllib.parse and is covered by the explicit scan above.
            if path.name in {"fetch.py", "extract.py"}:
                continue
            if _network_offenders(path):
                offenders.append(path.relative_to(root).as_posix())
        self.assertEqual(offenders, [])


if __name__ == "__main__":
    unittest.main()
