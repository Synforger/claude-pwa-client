"""`tabs ide open-url <URL>`: ask the operator, in the window, to open a link in their browser. It opens only when they
press the button of the confirmation; nothing comes back."""
from __future__ import annotations

from backend.cli.ide_commands._command import Command

#: The kind of the hand this command sends.
KIND = "open-url"


def _parse(words: list[str]) -> dict | None:
    return {"kind": KIND, "args": {"url": words[0]}} if len(words) == 1 else None


def _show(asked: dict, _body: dict) -> str:
    return f"asked: open {asked['args']['url']} (it opens only if the operator accepts in VS Code)"


COMMAND = Command(word="open-url", usage="tabs ide open-url <URL>", door="actions", parse=_parse, show=_show)
