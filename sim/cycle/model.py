"""Backends and ports shared by the cycle runner and its CLI commands."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Mapping

from sim.model.fake import FakeBackend
from sim.model.fake_day import day_registry
from sim.model.meter import CostMeter
from sim.model.port import ModelPort


def build_backend(config: Mapping[str, Any], fake: bool,
                  priced_fake: bool = False) -> Any:
    if fake:
        return FakeBackend(dict(config), day_registry(), priced=priced_fake)
    from sim.model.deepseek import LiveBackend

    return LiveBackend(config)


def build_port(run_dir: str | Path, record: Mapping[str, Any],
               config: Mapping[str, Any], backend: Any) -> ModelPort:
    meter = CostMeter(
        float(record.get("budget_usd", 0.0)),
        spent_nusd=int(record.get("cost_nusd", 0)),
    )
    return ModelPort(config, backend, meter=meter, run_dir=run_dir)


__all__ = ["build_backend", "build_port"]
