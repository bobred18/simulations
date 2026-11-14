"""The run-wide web cache (contracts 2.1, 7.10 and I2).

Every fork shares ``web/search`` and ``web/pages``.  A cache fill writes a
canonical temporary file and links it into place, so the first stored answer
wins and a fork that loses the race reads the winner's bytes.  Replay reads
only stored files and raises :class:`CacheMiss` rather than calling out.
"""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Mapping

from sim.core import canon
from sim.room import settings
from sim.room.fetch import FetchRefused, Page
from sim.room.search import Result


class CacheMiss(KeyError):
    """A replay asked for a search or page that was never recorded."""

    def __init__(self, key: str) -> None:
        self.key = key
        super().__init__(key)

    def __str__(self) -> str:
        return f"cache miss: {self.key}"


class CacheRefused(FetchRefused):
    """A search (or page) the live adapter refused; the refusal is cached."""

    def __init__(self, key: str, reason: str) -> None:
        self.key = key
        super().__init__(reason)


def _now_iso() -> str:
    return (
        datetime.now(timezone.utc)
        .replace(microsecond=0)
        .isoformat()
        .replace("+00:00", "Z")
    )


def _value(obj: Any, name: str, default: Any = None) -> Any:
    if isinstance(obj, Mapping):
        return obj.get(name, default)
    return getattr(obj, name, default)


def _result_dict(result: Any) -> dict[str, str]:
    return {
        "url": str(_value(result, "url", "")),
        "title": str(_value(result, "title", "")),
        "snippet": str(_value(result, "snippet", "")),
    }


class WebCache:
    """A live or replay cache over one run directory's web folders."""

    def __init__(
        self,
        run_dir: str | Path,
        searcher: Any,
        fetcher: Any,
        live: bool,
        config: Mapping[str, Any] | None = None,
    ) -> None:
        self.run_dir = Path(run_dir)
        self.searcher = searcher
        self.fetcher = fetcher
        self.live = bool(live)
        self.config = settings(config)
        self.search_dir = self.run_dir / "web" / "search"
        self.pages_dir = self.run_dir / "web" / "pages"
        if self.live:
            # Replay must not write anything, including empty cache folders.
            self.search_dir.mkdir(parents=True, exist_ok=True)
            self.pages_dir.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def search_key(q: str) -> str:
        return hashlib.sha256(q.encode("utf-8")).hexdigest()[:20]

    @staticmethod
    def page_key(url: str) -> str:
        return hashlib.sha256(url.encode("utf-8")).hexdigest()[:20]

    def search_path(self, q: str) -> Path:
        return self.search_dir / f"{self.search_key(q)}.json"

    def page_path(self, url: str) -> Path:
        return self.pages_dir / f"{self.page_key(url)}.json"

    def _read(self, path: Path) -> dict[str, Any]:
        with path.open("r", encoding="utf-8") as handle:
            data = json.load(handle)
        if not isinstance(data, dict):
            raise ValueError(f"cache file is not an object: {path}")
        return data

    def _store(self, path: Path, payload: Mapping[str, Any]) -> dict[str, Any]:
        """Write once, remove the temporary file, return the stored object."""
        data = canon.dumps(dict(payload))
        fd, temporary = tempfile.mkstemp(
            prefix=f".{path.name}.", suffix=".tmp", dir=path.parent
        )
        temporary_path = Path(temporary)
        try:
            with os.fdopen(fd, "wb") as handle:
                handle.write(data)
            try:
                os.link(temporary_path, path)
            except FileExistsError:
                # Another fork stored the first answer while we were writing.
                pass
        finally:
            try:
                temporary_path.unlink()
            except FileNotFoundError:
                pass
        return self._read(path)

    def _from_search_record(self, data: Mapping[str, Any]) -> list[Result]:
        records = data.get("results", [])
        if not isinstance(records, list):
            return []
        results: list[Result] = []
        for record in records:
            if isinstance(record, Mapping):
                results.append(
                    Result(
                        url=str(record.get("url", "")),
                        title=str(record.get("title", "")),
                        snippet=str(record.get("snippet", "")),
                    )
                )
        return results

    def search(self, q: str) -> tuple[list[Result], bool]:
        """Return ``(results, hit)``; replay refuses a miss.

        A search the live adapter refuses is stored as a refusal, first write
        wins, like a page refusal.  Both the live refusal and its replay
        raise :class:`CacheRefused`, so the lookup can answer with the
        connection-down line (B5b).
        """
        path = self.search_path(q)
        if path.is_file():
            data = self._read(path)
            if "refused" in data:
                raise CacheRefused(self.search_key(q), str(data["refused"]))
            return self._from_search_record(data), True
        if not self.live:
            raise CacheMiss(self.search_key(q))

        fetched_at = _now_iso()
        try:
            results = [_result_dict(item) for item in self.searcher.search(q)]
        except FetchRefused as exc:
            self._store(path, {
                "q": q, "results": [], "refused": exc.reason,
                "fetched_at": fetched_at,
            })
            raise CacheRefused(self.search_key(q), exc.reason) from exc
        stored = self._store(
            path,
            {"q": q, "results": results, "fetched_at": fetched_at},
        )
        if "refused" in stored:
            # Another fork's refusal won the first write.
            raise CacheRefused(self.search_key(q), str(stored["refused"]))
        return self._from_search_record(stored), False

    def _recent(self, published: Any, fetched_at: str) -> bool:
        if not isinstance(published, str) or not published:
            return False
        try:
            published_date = date.fromisoformat(published[:10])
            fetched_date = date.fromisoformat(fetched_at[:10])
        except (TypeError, ValueError):
            return False
        age = (fetched_date - published_date).days
        maximum = int(self.config["news_max_age_days"])
        return 0 <= age <= maximum

    def _page_from_record(self, data: Mapping[str, Any]) -> Page:
        links = data.get("links", [])
        return Page(
            url=str(data.get("url", "")),
            final_url=str(data.get("final_url", data.get("url", ""))),
            status=int(data.get("status", 200)),
            content_type=str(data.get("content_type", "")),
            title=str(data.get("title", "")),
            text=str(data.get("text", "")),
            links=[str(link) for link in links] if isinstance(links, list) else [],
            published=data.get("published"),
        )

    def page(self, url: str) -> tuple[Page | None, bool]:
        """Return ``(page_or_none, hit)``; refusals are cached as refusals."""
        path = self.page_path(url)
        if path.is_file():
            data = self._read(path)
            if "refused" in data:
                return None, True
            return self._page_from_record(data), True
        if not self.live:
            raise CacheMiss(self.page_key(url))

        fetched_at = _now_iso()
        try:
            page = self.fetcher.fetch(url)
        except FetchRefused as exc:
            self._store(path, {"url": url, "refused": exc.reason})
            return None, False

        published = _value(page, "published")
        if self._recent(published, fetched_at):
            self._store(path, {"url": url, "refused": "recent"})
            return None, False

        payload = {
            "url": str(_value(page, "url", url)),
            "final_url": str(_value(page, "final_url", url)),
            "status": int(_value(page, "status", 200)),
            "content_type": str(_value(page, "content_type", "")),
            "title": str(_value(page, "title", "")),
            "text": str(_value(page, "text", "")),
            "links": [str(link) for link in _value(page, "links", [])],
            "published": published,
            "fetched_at": fetched_at,
        }
        stored = self._store(path, payload)
        return self._page_from_record(stored), False


__all__ = ["CacheMiss", "CacheRefused", "WebCache"]
