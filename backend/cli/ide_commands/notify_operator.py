"""`tabs ide notify [--warn | --error] <text>`: show the operator a short message in the editor. The window shows one
every two seconds; what comes between is dropped."""
from __future__ import annotations

from backend.cli.ide_commands._command import Command

LEVELS = {"--warn": "warn", "--error": "error"}


def _parse(words: list[str]) -> dict | None:
    level = LEVELS.get(words[0], "info") if words else "info"
    text = " ".join(words[1:] if words and words[0] in LEVELS else words)
    return {"kind": "notify", "args": {"text": text, "level": level}} if text else None


def _show(asked: dict, _body: dict) -> str:
    return f"notified: {asked['args']['text']}"


COMMAND = Command(
    word="notify", usage="tabs ide notify [--warn | --error] <text>", door="actions", parse=_parse, show=_show)
