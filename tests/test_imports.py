from __future__ import annotations

import ast
import unittest
from pathlib import Path

import sim

NETWORK_ROOTS = {"socket", "ssl", "http", "urllib"}


class ImportScanTests(unittest.TestCase):
    def test_only_deepseek_imports_network_modules(self) -> None:
        root = Path(sim.__file__).resolve().parent
        offenders: list[str] = []
        deepseek_seen = False
        for path in sorted(root.rglob("*.py")):
            if "__pycache__" in path.parts:
                continue
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            modules: list[str] = []
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    modules.extend(alias.name for alias in node.names)
                elif isinstance(node, ast.ImportFrom) and node.module:
                    modules.append(node.module)
            roots = {module.split(".", 1)[0] for module in modules}
            if roots & NETWORK_ROOTS:
                relative = path.relative_to(root).as_posix()
                if relative != "model/deepseek.py":
                    offenders.append(relative)
                else:
                    deepseek_seen = True
        self.assertEqual(offenders, [])
        self.assertTrue(deepseek_seen, "the DeepSeek adapter should import urllib")

    def test_day_world_and_night_packages_are_offline(self) -> None:
        import sim.day.beats
        import sim.day.runner
        import sim.night.night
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
                tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
                modules: list[str] = []
                for node in ast.walk(tree):
                    if isinstance(node, ast.Import):
                        modules.extend(alias.name for alias in node.names)
                    elif isinstance(node, ast.ImportFrom) and node.module:
                        modules.append(node.module)
                roots = {module.split(".", 1)[0] for module in modules}
                if roots & NETWORK_ROOTS:
                    offenders.append(path.relative_to(root).as_posix())
        self.assertEqual(offenders, [])


if __name__ == "__main__":
    unittest.main()
