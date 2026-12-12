"""`tabs ide tour <json file>`: show a path through files as a tree in the editor, one step for each place. The file is
`{"title": ..., "steps": [{"file": ..., "line": ..., "text": ...}]}`; no steps takes the tour away."""
from __future__ import annotations

import json

from backend.cli.ide_commands._command import Command
from backend.cli.ide_commands.forms import absolute

#: What a hand may weigh as the backend reads it (`MAX_BODY_BYTES` of `backend/routes/ide.py`), said here before the
#: backend has to refuse it.
MAX_BODY_BYTES = 1024 * 1024


def _parse(words: list[str]) -> dict | None:
    if len(words) != 1:
        return None
    tour = _tour_in(words[0])
    steps = tour.get("steps")
    if not isinstance(steps, list) or not all(isinstance(step, dict) and isinstance(step.get("file"), str)
                                              for step in steps):
        raise SystemExit(f"tabs: the tour in {words[0]} needs a \"steps\" list of objects that each name a \"file\"")
    asked = {"kind": "tour", "args": {**tour, "steps": [{**step, "file": absolute(step["file"])} for step in steps]}}
    # The size the backend reads is the JSON the call sends, in which a quote or a non-ASCII letter weighs more.
    if len(json.dumps(asked).encode()) > MAX_BODY_BYTES:
        raise _too_large(words[0])
    return asked


def _too_large(path: str) -> SystemExit:
    return SystemExit(f"tabs: the tour in {path} is too large to show: the window takes at most 1 MB")


def _tour_in(path: str) -> dict:
    try:
        with open(absolute(path), "rb") as opened:
            content = opened.read(MAX_BODY_BYTES + 1)
    except OSError as refused:
        raise SystemExit(f"tabs: cannot read the tour file {path}: {refused.strerror}") from None
    if len(content) > MAX_BODY_BYTES:
        raise _too_large(path)
    try:
        tour = json.loads(content.decode())
    except UnicodeDecodeError:
        raise SystemExit(f"tabs: the tour file {path} is not UTF-8 text") from None
    except ValueError:
        raise SystemExit(f"tabs: the tour file {path} is not JSON") from None
    if not isinstance(tour, dict):
        raise SystemExit(f"tabs: the tour in {path} must be a JSON object with a \"title\" and \"steps\"")
    return tour


def _show(asked: dict, _body: dict) -> str:
    steps = asked["args"]["steps"]
    return f"tour: {len(steps)} step(s)" if steps else "tour: taken away"


COMMAND = Command(word="tour", usage="tabs ide tour <json file>", door="actions", parse=_parse, show=_show)
