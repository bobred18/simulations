"""The idea pipeline (contracts 9): harvest, filter, lens, baseline, sheet.

The package has no web.  It reads the life's logs, plans, snapshots and the
run-wide caches as data, and every model call goes through the harness
``ModelPort`` with call ids that start ``ideas/``.
"""

from __future__ import annotations

from sim.ideas.baseline import (
    baseline_count,
    baseline_pool,
    padding_for,
    run_baseline,
)
from sim.ideas.calibrate import load_fixture, run_calibration
from sim.ideas.filter import (
    merge_near_scores,
    near_verdict,
    parse_cold_ideas,
    parse_near,
    run_filter,
)
from sim.ideas.harvest import (
    collision_pairs,
    parse_scan,
    run_harvest,
    validate_sparks,
)
from sim.ideas.lens import parse_lens, run_lens
from sim.ideas.sheet import build_sheet, render_sheet, run_sheet
from sim.ideas.store import IdeasCaller, cycle_dir, read_sparks, write_sparks

__all__ = [
    "IdeasCaller",
    "baseline_count",
    "baseline_pool",
    "build_sheet",
    "collision_pairs",
    "cycle_dir",
    "load_fixture",
    "merge_near_scores",
    "near_verdict",
    "padding_for",
    "parse_cold_ideas",
    "parse_lens",
    "parse_near",
    "parse_scan",
    "read_sparks",
    "render_sheet",
    "run_baseline",
    "run_calibration",
    "run_filter",
    "run_harvest",
    "run_lens",
    "run_sheet",
    "validate_sparks",
    "write_sparks",
]
