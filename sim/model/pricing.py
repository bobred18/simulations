"""Price token usage from config/default.json's per-million-token rates."""

from __future__ import annotations

from typing import Any

MILLION = 1_000_000.0


def model_prices(config: dict[str, Any], model_id: str) -> dict[str, Any]:
    try:
        prices = config["models"][model_id]
    except (KeyError, TypeError) as exc:
        raise KeyError(f"no prices configured for model {model_id!r}") from exc
    for field in ("input_cache_hit", "input_cache_miss", "output"):
        if field not in prices:
            raise KeyError(f"model {model_id!r} is missing price field {field!r}")
    return prices


def price_usage(config: dict[str, Any], model_id: str,
                usage: dict[str, int], cache_miss: int | None = None) -> float:
    """Cost in USD using cache-hit, cache-miss and output rates per 1M tokens."""
    prices = model_prices(config, model_id)
    prompt = int(usage.get("in", 0))
    output = int(usage.get("out", 0))
    hit = int(usage.get("cache_hit", 0))
    if cache_miss is None:
        cache_miss = max(0, prompt - hit)
    miss = max(0, int(cache_miss))
    return (
        hit * float(prices["input_cache_hit"])
        + miss * float(prices["input_cache_miss"])
        + output * float(prices["output"])
    ) / MILLION


__all__ = ["MILLION", "model_prices", "price_usage"]
