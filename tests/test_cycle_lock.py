"""The run.json cost lock across real processes (core review M4, I17)."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import textwrap
import time
import unittest
from pathlib import Path
from unittest.mock import DEFAULT, patch

from sim.core import run
from tests.support import make_run_dir

WRITER = textwrap.dedent(
    """
    import sys
    from pathlib import Path
    from sim.core import run

    root = Path(sys.argv[1])
    for _ in range(200):
        run.add_cost(root, 1_000_000)
    print("ok")
    """
)

READER = textwrap.dedent(
    """
    import sys
    import time
    import traceback
    from pathlib import Path
    from sim.core import run

    root = Path(sys.argv[1])
    stop = Path(sys.argv[2])
    while not stop.exists():
        try:
            run.read_cost(root)
            run.read_run(root)
        except Exception:
            traceback.print_exc()
            raise SystemExit(2)
        time.sleep(0.001)
    print("ok")
    """
)

CAP_CALLER = textwrap.dedent(
    """
    import json
    import sys
    import time
    from pathlib import Path

    from sim.core import config as config_module, run
    from sim.model.fake import FakeBackend
    from sim.model.fake_day import day_registry
    from sim.model.meter import BudgetExceeded, CostMeter
    from sim.model.port import ModelPort

    root = Path(sys.argv[1])
    fork = sys.argv[2]
    record = run.read_run(root)
    config, _ = config_module.load_config()
    backend = FakeBackend(
        config,
        {"stub": lambda messages: " ".join(["x"] * 1500)},
        priced=True,
    )

    class Slow:
        mode = "fake"

        def complete(self, **kwargs):
            time.sleep(0.4)
            return backend.complete(**kwargs)

    port = ModelPort(
        config, Slow(), meter=CostMeter(float(record["budget_usd"]),
                                       spent_nusd=int(record["cost_nusd"])),
        run_dir=root)
    (root / f"ready-{fork}").touch()
    while not (root / "go").exists():
        time.sleep(0.01)
    messages = [{"role": "user", "content": " ".join(["word"] * 1000)}]
    successes = 0
    stopped = False
    for index in range(4):
        try:
            port.complete(f"{fork}/01/stub/{index}/0", "stub", messages)
        except BudgetExceeded:
            stopped = True
            break
        successes += 1
    print(json.dumps({"successes": successes, "stopped": stopped}))
    """
)


class CostLockTests(unittest.TestCase):
    def test_reader_recovers_when_replacing_run_json_briefly_hides_it(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = make_run_dir(Path(temp))
            run.add_cost(root, 123)
            for reader, expected in ((run.read_run, run.read_run(root)), (run.read_cost, 123)):
                with self.subTest(reader=reader.__name__), patch.object(
                    run.fsutil, "read_json", wraps=run.fsutil.read_json,
                    side_effect=[FileNotFoundError(), DEFAULT],
                ):
                    self.assertEqual(reader(root), expected)

    def test_missing_run_has_zero_cost_and_no_record(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            with self.assertRaises(FileNotFoundError):
                run.read_run(temp)
            self.assertEqual(run.read_cost(temp), 0)

    def test_four_processes_add_eight_hundred_million_without_loss(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = make_run_dir(Path(temp), run_id="lock", budget=1.0)
            stop = Path(temp) / "stop"
            writers = [
                subprocess.Popen(
                    [sys.executable, "-c", WRITER, str(root)],
                    stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
                for _ in range(4)
            ]
            reader = subprocess.Popen(
                [sys.executable, "-c", READER, str(root), str(stop)],
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            try:
                for process in writers:
                    out, err = process.communicate(timeout=180)
                    self.assertEqual(process.returncode, 0, err or out)
                stop.touch()
                out, err = reader.communicate(timeout=60)
                self.assertEqual(reader.returncode, 0, err or out)
            finally:
                if reader.poll() is None:
                    reader.kill()
                    reader.wait()
                for process in writers:
                    if process.poll() is None:
                        process.kill()
                        process.wait()
            self.assertEqual(run.read_cost(root), 800_000_000)
            self.assertEqual(run.read_run(root)["cost_usd"], 0.8)
            self.assertFalse((root / run.LOCK_NAME).exists())

    def test_two_processes_overshoot_the_cap_by_one_call_each(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            # canonical JSON keeps four decimal places, so 0.000005 would be
            # written as 0.0; 0.0001 is the smallest representable sub-cent cap
            # and still far below one priced fake call.
            root = make_run_dir(Path(temp), run_id="cap", budget=0.0001)
            processes = {
                fork: subprocess.Popen(
                    [sys.executable, "-c", CAP_CALLER, str(root), fork],
                    stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
                for fork in ("S", "A")
            }
            for _ in range(500):
                if all((root / f"ready-{fork}").exists() for fork in ("S", "A")):
                    break
                time.sleep(0.01)
            (root / "go").touch()
            results = {}
            for fork, process in processes.items():
                out, err = process.communicate(timeout=120)
                self.assertEqual(process.returncode, 0, err or out)
                results[fork] = json.loads(out.strip().splitlines()[-1])
            for fork, result in results.items():
                with self.subTest(fork=fork):
                    self.assertEqual(result["successes"], 1)
                    self.assertTrue(result["stopped"])
            cap_nusd = 100_000
            spend = run.read_cost(root)
            self.assertGreater(spend, cap_nusd)
            calls = []
            for fork in ("S", "A"):
                path = run.day_log_path(run.fork_dir(root, fork), 1)
                from sim.core.log import read_log

                calls.extend(entry["payload"] for entry in read_log(path)
                             if entry["kind"] == "model_call")
            self.assertEqual(len(calls), 2)
            self.assertEqual(sum(call["cost_nusd"] for call in calls), spend)
            # Two calls were in flight before either refreshed; the second
            # call of each process was refused.  The overshoot is bounded by
            # those two calls, never by a whole extra process's day.
            self.assertLessEqual(
                spend - cap_nusd, sum(call["cost_nusd"] for call in calls))


if __name__ == "__main__":
    unittest.main()
