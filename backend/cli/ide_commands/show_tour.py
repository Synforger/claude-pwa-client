"""`tabs ide tour <json file>`: show a path through files as a tree in the editor, one step for each place. The file is
`{"title": ..., "steps": [{"file": ..., "line": ..., "text": ...}]}`; no steps takes the tour away."""
from __future__ import annotations

import json

from backend.cli.ide_commands._command import Command
from backend.cli.ide_commands.forms import absolute


def _parse(words: list[str]) -> dict | None:
    if len(words) != 1:
        return None
    try:
        with open(absolute(words[0]), encoding="utf-8") as opened:
            tour = json.load(opened)
    except (OSError, ValueError):
        return None
    steps = tour.get("steps") if isinstance(tour, dict) else None
    if not isinstance(steps, list) or not all(isinstance(step, dict) and isinstance(step.get("file"), str)
                                              for step in steps):
        return None
    return {"kind": "tour", "args": {**tour, "steps": [{**step, "file": absolute(step["file"])} for step in steps]}}


def _show(asked: dict, _body: dict) -> str:
    steps = asked["args"]["steps"]
    return f"tour: {len(steps)} step(s)" if steps else "tour: taken away"


COMMAND = Command(word="tour", usage="tabs ide tour <json file>", door="actions", parse=_parse, show=_show)
