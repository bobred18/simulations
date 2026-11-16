"""Canary rows for fork S, week 1 (days present so far). py -3.11 .ds/p0_canaries.py runs/p0b"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.stdout.reconfigure(encoding="utf-8")

from sim.measure import canaries, sources  # noqa: E402

run = Path(sys.argv[1])
config = json.loads((run / "world" / "config.json").read_text(encoding="utf-8"))
seed = Path(__file__).resolve().parents[1] / "design" / "seed-person.md"
obs = sources.canary_observations(run, "S", 1, config, seed_path=seed)
print(json.dumps(obs, ensure_ascii=False, indent=1))
for row in canaries.canary_rows(obs, config):
    print(row["id"], json.dumps(row["value"], ensure_ascii=False), "healthy:", row["healthy"])
