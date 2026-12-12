"""The rows of the table of hands that ask the window about the debugger, tasks, links, review marks, timelines, files
and notebooks: what each takes, and the refusal of args that are not its shape."""
from __future__ import annotations

import pytest

from backend.ide.hands import HANDS, BadArgs


@pytest.mark.parametrize(("kind", "flow", "args", "checked"), [
    ("breakpoints", "query", {}, {}),
    ("debug-state", "query", {"file": "/w/a.py"}, {"file": "/w/a.py"}),
    ("tasks", "query", {}, {}),
    ("run-task", "action", {"name": "build all"}, {"name": "build all"}),
])
def test_a_row_takes_the_args_of_its_shape_by_its_flow(kind, flow, args, checked):
    assert HANDS[kind].flow == flow
    assert HANDS[kind].check(args) == checked
    assert HANDS[kind].flat is None


@pytest.mark.parametrize(("kind", "args", "field"), [
    ("breakpoints", {"file": "/w/a.py"}, "args.file"),
    ("breakpoints", [], "args"),
    ("debug-state", {}, "args.file"),
    ("debug-state", {"file": "a.py"}, "args.file"),
    ("tasks", {"name": "x"}, "args.name"),
    ("run-task", {}, "args.name"),
    ("run-task", {"name": ""}, "args.name"),
    ("run-task", {"name": "x" * 201}, "args.name"),
    ("run-task", {"name": 3}, "args.name"),
    ("run-task", {"name": "x", "command": "rm -rf /"}, "args.command"),
])
def test_args_that_are_not_the_shape_of_the_row_are_refused_naming_the_field(kind, args, field):
    with pytest.raises(BadArgs) as refused:
        HANDS[kind].check(args)
    assert refused.value.message.startswith(f"{field}: ")
