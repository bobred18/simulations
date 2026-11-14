"""The room's web layer, answers and lookup (contracts 4.5, 7.10 and 8.4).

This package implements the web half of contracts 7.10 and the safety rules
of I16.  ``fetch.py`` is the only module here that opens a connection to the
outside world; ``extract.py`` additionally imports ``urllib.parse`` for URL
joining.  The other modules stay offline (contracts section 1 and I4).

Every tunable value lives in the run's frozen ``config.json``: the web values
under ``"web"`` and the room's own values under ``"room"``.  There is no
in-code fallback table: a missing section or key is an error, so every caller
passes the full run config (B5b).
"""

from __future__ import annotations

from typing import Any, Mapping


def settings(config: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """Return the ``web`` section of a run config.

    The whole run config is expected, as loaded by
    :func:`sim.core.config.load_config`; a missing ``web`` section is a
    configuration error, not a default.
    """
    if not isinstance(config, Mapping) or "web" not in config:
        raise KeyError("config has no 'web' section")
    section = config["web"]
    if not isinstance(section, Mapping):
        raise TypeError("config['web'] must be an object")
    return dict(section)


def room_settings(config: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """Return the ``room`` section of a run config (B5b)."""
    if not isinstance(config, Mapping) or "room" not in config:
        raise KeyError("config has no 'room' section")
    section = config["room"]
    if not isinstance(section, Mapping):
        raise TypeError("config['room'] must be an object")
    return dict(section)


__all__ = ["room_settings", "settings"]
