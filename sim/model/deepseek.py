"""The only module allowed to import network modules: DeepSeek chat adapter."""

from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Any, Callable
from urllib import error, request as urllib_request

from sim.model.pricing import price_usage
from sim.model.types import Generation, ModelCallError

API_URL = "https://api.deepseek.com/chat/completions"
DEFAULT_TIMEOUT = 120.0
DEFAULT_MAX_RETRIES = 3
BACKOFFS = (2, 4, 8)


def load_api_key(credentials_path: str | Path | None = None) -> str:
    """Read DEEPSEEK_API_KEY from the environment, then a simple refs: parse."""
    from_env = os.environ.get("DEEPSEEK_API_KEY")
    if from_env and from_env.strip():
        return from_env.strip()

    path = Path(credentials_path) if credentials_path else Path.home() / ".dsh" / ".credentials.yaml"
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError as exc:
        raise RuntimeError(
            "DEEPSEEK_API_KEY is unset and the credentials file cannot be read"
        ) from exc

    in_refs = False
    candidates: list[str] = []
    for line in lines:
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if not line[:1].isspace() and stripped.endswith(":"):
            in_refs = stripped[:-1].strip() == "refs"
            continue
        if not stripped.startswith("DEEPSEEK_API_KEY:"):
            continue
        value = stripped.split(":", 1)[1].strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
            value = value[1:-1]
        if value:
            candidates.append(value)
            if in_refs:
                return value
    if candidates:
        return candidates[0]
    raise RuntimeError("DEEPSEEK_API_KEY is not present in the environment or refs:")


def _status_of(response: Any) -> int | None:
    status = getattr(response, "status", None)
    if status is None:
        status = getattr(response, "code", None)
    if status is None and hasattr(response, "getcode"):
        status = response.getcode()
    try:
        return int(status) if status is not None else None
    except (TypeError, ValueError):
        return None


def _close(response: Any) -> None:
    close = getattr(response, "close", None)
    if callable(close):
        close()


def _int(value: Any) -> int:
    try:
        return max(0, int(value))
    except (TypeError, ValueError):
        return 0


class LiveBackend:
    mode = "live"

    def __init__(self, config: dict[str, Any] | None = None,
                 api_key: str | None = None,
                 opener: Any = None,
                 sleep: Callable[[float], None] | None = None,
                 timeout: float = DEFAULT_TIMEOUT,
                 max_retries: int = DEFAULT_MAX_RETRIES,
                 url: str = API_URL):
        self.config = config or {}
        self._api_key = api_key
        self._opener = opener
        self._sleep = sleep or time.sleep
        self.timeout = timeout
        self.max_retries = max_retries
        self.url = url

    def _key(self) -> str:
        if self._api_key is None:
            self._api_key = load_api_key()
        return self._api_key

    def _open(self, req: urllib_request.Request) -> Any:
        opener = self._opener
        if opener is None:
            opener = urllib_request.build_opener()
        open_method = getattr(opener, "open", None)
        if callable(open_method):
            return open_method(req, timeout=self.timeout)
        return opener(req, timeout=self.timeout)

    def _report(self, on_error: Callable[[dict[str, Any]], None] | None,
                attempt: int, reason: str, started: float) -> None:
        if on_error is not None:
            on_error(
                {
                    "attempt": attempt,
                    "error": reason,
                    "wall_ms": max(0, int(round((time.perf_counter() - started) * 1000))),
                }
            )

    def complete(self, *, call_id: str, purpose: str, request: dict[str, Any],
                 request_hash: str,
                 on_error: Callable[[dict[str, Any]], None] | None = None,
                 **_: Any) -> Generation:
        key = self._key()
        params = dict(request.get("params") or {})
        body = dict(params)
        body["model"] = request["model"]
        body["messages"] = request["messages"]
        try:
            data = json.dumps(body, ensure_ascii=False, allow_nan=False).encode("utf-8")
        except (TypeError, ValueError) as exc:
            raise ModelCallError("model request is not valid JSON") from exc

        http_request = urllib_request.Request(
            self.url,
            data=data,
            headers={
                "Content-Type": "application/json",
                "Accept": "application/json",
                "Authorization": f"Bearer {key}",
            },
            method="POST",
        )

        attempts = max(0, int(self.max_retries)) + 1
        for attempt in range(1, attempts + 1):
            started = time.perf_counter()
            response = None
            try:
                response = self._open(http_request)
                status = _status_of(response)
                if status == 429 or (status is not None and 500 <= status <= 599):
                    _close(response)
                    self._report(on_error, attempt, f"HTTP {status}", started)
                    if attempt < attempts:
                        self._sleep(BACKOFFS[min(attempt - 1, len(BACKOFFS) - 1)])
                        continue
                    raise ModelCallError("model call failed: retryable HTTP status")
                if status is not None and status >= 400:
                    _close(response)
                    self._report(on_error, attempt, f"HTTP {status}", started)
                    raise ModelCallError(f"model call failed with HTTP {status}")
                raw = response.read()
                _close(response)
                try:
                    obj = json.loads(raw.decode("utf-8"))
                except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                    self._report(on_error, attempt, "invalid JSON response", started)
                    raise ModelCallError("model response was not valid JSON") from exc
            except error.HTTPError as exc:
                status = int(exc.code)
                _close(exc)
                self._report(on_error, attempt, f"HTTP {status}", started)
                retryable = status == 429 or 500 <= status <= 599
                if retryable and attempt < attempts:
                    self._sleep(BACKOFFS[min(attempt - 1, len(BACKOFFS) - 1)])
                    continue
                raise ModelCallError(f"model call failed with HTTP {status}") from exc
            except (error.URLError, TimeoutError, OSError) as exc:
                self._report(on_error, attempt, type(exc).__name__, started)
                if attempt < attempts:
                    self._sleep(BACKOFFS[min(attempt - 1, len(BACKOFFS) - 1)])
                    continue
                raise ModelCallError("model call failed after retries") from exc

            try:
                choices = obj.get("choices") or []
                message = choices[0]["message"]
                content = message.get("content")
                if content is None:
                    content = ""
                if not isinstance(content, str):
                    raise TypeError("content is not text")
                reasoning = message.get("reasoning_content")
                if reasoning is not None and not isinstance(reasoning, str):
                    reasoning = None
                raw_usage = obj.get("usage") or {}
            except (IndexError, KeyError, TypeError, AttributeError) as exc:
                self._report(on_error, attempt, "malformed response", started)
                raise ModelCallError("model response had no usable choice") from exc

            prompt = _int(raw_usage.get("prompt_tokens"))
            completion = _int(raw_usage.get("completion_tokens"))
            hit = _int(raw_usage.get("prompt_cache_hit_tokens"))
            if not hit:
                details = raw_usage.get("prompt_tokens_details") or {}
                hit = _int(details.get("cached_tokens"))
            raw_miss = raw_usage.get("prompt_cache_miss_tokens")
            miss = _int(raw_miss) if raw_miss is not None else None
            if prompt == 0 and (hit or miss):
                prompt = hit + (miss or 0)
            if hit > prompt:
                hit = prompt
            if miss is None:
                miss = max(0, prompt - hit)
            usage = {"in": prompt, "out": completion, "cache_hit": hit}
            # An unpriced model raises: a silent 0 would defeat the budget cap.
            cost = price_usage(self.config, body["model"], usage, cache_miss=miss)
            return Generation(
                text=content,
                usage=usage,
                cost_usd=cost,
                reasoning_text=reasoning or None,
            )

        raise ModelCallError("model call failed")


__all__ = ["API_URL", "LiveBackend", "load_api_key"]
