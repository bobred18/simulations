"""The template language of prompts.md Part A.

- ``{name}`` is a slot when the name is lower-case letters and underscores.
- ``[[ ... {name} ... ]]`` is a span with exactly one slot; if the slot is
  empty the whole span renders as nothing, its line break included.
- ``<<name>>`` is replaced at compile time by ``blocks[name]``.
- a line that is exactly ``@@@`` splits the system message from the user one.
"""

from __future__ import annotations

import re
from typing import Any, Mapping

SLOT_RE = re.compile(r"\{([a-z_]+)\}")
SPAN_RE = re.compile(r"\[\[(.*?)\]\]", re.DOTALL)
BLOCK_RE = re.compile(r"<<([a-z_]+)>>")
SPLIT_RE = re.compile(r"(?m)^@@@[ \t]*$")


class TemplateError(ValueError):
    """A template does not follow the Part A rules."""


def _require_slots(compiled: str, slots: Mapping[str, Any]) -> None:
    """Strict rendering: every slot the template names must be in ``slots``.

    An empty string is a valid value (rule 7 of contracts 6.1); a missing key
    is a caller bug and must not silently render as nothing.
    """
    missing = sorted(set(SLOT_RE.findall(compiled)) - set(slots))
    if missing:
        raise TemplateError(
            "missing slot(s): " + ", ".join(repr(name) for name in missing)
        )


def inline_blocks(text: str, blocks: Mapping[str, str] | None = None) -> str:
    blocks = blocks or {}

    def replace(match: re.Match[str]) -> str:
        name = match.group(1)
        if name not in blocks:
            raise TemplateError(f"unknown block: {name!r}")
        block = blocks[name]
        if SLOT_RE.search(block):
            raise TemplateError(f"block {name!r} holds a slot")
        return block

    return BLOCK_RE.sub(replace, text)


def compile_template(text: str, blocks: Mapping[str, str] | None = None) -> str:
    """Inline every ``<<block>>``; the result still holds slots and spans."""
    return inline_blocks(text, blocks)


def _slot_names(body: str) -> list[str]:
    return SLOT_RE.findall(body)


def render_part(part: str, slots: Mapping[str, Any]) -> str:
    """Render spans and slots in one system or user part."""

    def span(match: re.Match[str]) -> str:
        body = match.group(1)
        names = _slot_names(body)
        if len(names) != 1:
            raise TemplateError(
                f"a span must hold exactly one slot, found {len(names)}: {body!r}"
            )
        name = names[0]
        if name not in slots:
            raise TemplateError(f"missing slot: {name!r}")
        value = slots[name]
        if value is None or value == "":
            return ""
        return body.replace("{" + name + "}", str(value))

    rendered = SPAN_RE.sub(span, part)

    def bare(match: re.Match[str]) -> str:
        name = match.group(1)
        if name not in slots:
            raise TemplateError(f"missing slot: {name!r}")
        value = slots[name]
        return "" if value is None else str(value)

    return SLOT_RE.sub(bare, rendered)


def render(template: str, slots: Mapping[str, Any],
           blocks: Mapping[str, str] | None = None) -> list[dict[str, str]]:
    """Compile and render a template into chat messages.

    Strict: every slot the template names must be a key of ``slots``.  An
    empty string is a valid value and renders as nothing (6.1 rule 7).
    """
    compiled = compile_template(template, blocks)
    _require_slots(compiled, slots)
    parts = SPLIT_RE.split(compiled, maxsplit=1)
    if len(parts) == 1:
        messages = [{"role": "user", "content": render_part(parts[0], slots).strip()}]
    else:
        system = render_part(parts[0], slots).strip()
        user = render_part(parts[1], slots).strip()
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        if user:
            messages.append({"role": "user", "content": user})
    if not messages or not messages[-1]["content"]:
        raise TemplateError("template rendered to no messages")
    return messages


def render_text(template: str, slots: Mapping[str, Any],
                blocks: Mapping[str, str] | None = None) -> str:
    """Render one text part, for static slots such as identity and voice."""
    compiled = compile_template(template, blocks)
    _require_slots(compiled, slots)
    return render_part(compiled, slots).strip()


def fixed_text(template: str, blocks: Mapping[str, str] | None = None) -> str:
    """The fixed text and slot wordings of a template, for the I14 scans.

    Slot markers become empty, span markers are removed, block text stays.
    """
    compiled = compile_template(template, blocks)
    return SLOT_RE.sub("", compiled.replace("[[", "").replace("]]", ""))


__all__ = [
    "BLOCK_RE",
    "SLOT_RE",
    "SPAN_RE",
    "SPLIT_RE",
    "TemplateError",
    "compile_template",
    "fixed_text",
    "inline_blocks",
    "render",
    "render_part",
    "render_text",
]
