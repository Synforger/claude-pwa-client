"""`tabs ide tour <json file>`: show a path through files as a tree in the editor, one step for each place. The file is
`{"title": ..., "steps": [{"file": ..., "line": ..., "text": ...}]}`; no steps takes the tour away."""
from __future__ import annotations

from backend.cli.ide_commands._command import Command
from backend.cli.ide_commands.forms import absolute
from backend.cli.ide_commands.json_file import read_json, refuse_over_size


def _parse(words: list[str]) -> dict | None:
    if len(words) != 1:
        return None
    tour = _tour_in(words[0])
    steps = tour.get("steps")
    if not isinstance(steps, list) or not all(isinstance(step, dict) and isinstance(step.get("file"), str)
                                              for step in steps):
        raise SystemExit(f"tabs: the tour in {words[0]} needs a \"steps\" list of objects that each name a \"file\"")
    asked = {"kind": "tour", "args": {**tour, "steps": [{**step, "file": absolute(step["file"])} for step in steps]}}
    refuse_over_size(asked, _too_large(words[0]))
    return asked


def _too_large(path: str) -> str:
    return f"tabs: the tour in {path} is too large to show: the window takes at most 1 MB"


def _tour_in(path: str) -> dict:
    tour = read_json(path, "tour file", _too_large(path))
    if not isinstance(tour, dict):
        raise SystemExit(f"tabs: the tour in {path} must be a JSON object with a \"title\" and \"steps\"")
    return tour


def _show(asked: dict, _body: dict) -> str:
    steps = asked["args"]["steps"]
    return f"tour: {len(steps)} step(s)" if steps else "tour: taken away"


COMMAND = Command(word="tour", usage="tabs ide tour <json file>", door="actions", parse=_parse, show=_show)
