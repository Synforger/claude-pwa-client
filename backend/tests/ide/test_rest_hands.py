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
    ("open-url", "action", {"url": "https://example.com/a?b=1#c"}, {"url": "https://example.com/a?b=1#c"}),
    ("open-url", "action", {"url": "http://localhost:8080"}, {"url": "http://localhost:8080"}),
    ("scm-review", "action", {"files": [{"file": "/w/a.py", "note": "check the loop"}]},
     {"files": [{"file": "/w/a.py", "note": "check the loop"}]}),
    ("scm-review", "action", {"files": []}, {"files": []}),
    ("timeline", "action", {"file": "/w/a.py", "items": [{"at": "2026-12-12T18:30:00+09:00", "label": "edited"}]},
     {"file": "/w/a.py", "items": [{"at": "2026-12-12T18:30:00+09:00", "label": "edited", "detail": ""}]}),
    ("timeline", "action", {"file": "/w/a.py", "items": []}, {"file": "/w/a.py", "items": []}),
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
    ("open-url", {}, "args.url"),
    ("open-url", {"url": "file:///etc/passwd"}, "args.url"),
    ("open-url", {"url": "javascript:alert(1)"}, "args.url"),
    ("open-url", {"url": "ftp://example.com/a"}, "args.url"),
    ("open-url", {"url": "https:///no-host"}, "args.url"),
    ("open-url", {"url": "https://example.com/a b"}, "args.url"),
    ("open-url", {"url": "https://example.com/\nHost: evil"}, "args.url"),
    ("open-url", {"url": "https://example.com/" + "a" * 2048}, "args.url"),
    ("scm-review", {}, "args.files"),
    ("scm-review", {"files": [{"file": "a.py", "note": "x"}]}, "args.files.0.file"),
    ("scm-review", {"files": [{"file": "/w/a.py"}]}, "args.files.0.note"),
    ("scm-review", {"files": [{"file": "/w/a.py", "note": "x" * 501}]}, "args.files.0.note"),
    ("scm-review", {"files": [{"file": "/w/a.py", "note": "x"}] * 501}, "args.files"),
    ("timeline", {"file": "/w/a.py"}, "args.items"),
    ("timeline", {"file": "/w/a.py", "items": [{"at": "yesterday", "label": "x"}]}, "args.items.0.at"),
    ("timeline", {"file": "/w/a.py", "items": [{"at": "2026-12-12T18:30:00", "label": "x"}]}, "args.items.0.at"),
    ("timeline", {"file": "/w/a.py", "items": [{"at": "2026-12-12T18:30:00Z", "label": ""}]}, "args.items.0.label"),
    ("timeline", {"file": "/w/a.py", "items": [{"at": "2026-12-12T18:30:00Z", "label": "x"}] * 201}, "args.items"),
])
def test_args_that_are_not_the_shape_of_the_row_are_refused_naming_the_field(kind, args, field):
    with pytest.raises(BadArgs) as refused:
        HANDS[kind].check(args)
    assert refused.value.message.startswith(f"{field}: ")
