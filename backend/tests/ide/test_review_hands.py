"""The hands `review`, `lens`, `hint`, `hover` and `review-clear` in the table of hands: what each takes, and that the window gets them as `{kind, args}` only."""
from __future__ import annotations

import pytest

from backend.ide.hands import HANDS, BadArgs

ITEM = {"start": 3, "end": 5, "severity": "error", "message": "no check"}


@pytest.mark.parametrize(("kind", "args", "checked"), [
    ("review", {"file": "/a.py", "items": [ITEM]}, {"file": "/a.py", "items": [ITEM]}),
    ("review", {"file": "/a.py", "items": []}, {"file": "/a.py", "items": []}),
    ("lens", {"file": "/a.py", "line": 4, "text": "x"}, {"file": "/a.py", "line": 4, "text": "x"}),
    ("hint", {"file": "/a.py", "line": 4, "column": 9, "text": "x"},
     {"file": "/a.py", "line": 4, "column": 9, "text": "x"}),
    ("hover", {"file": "/a.py", "start": 2, "end": 2, "text": "x"},
     {"file": "/a.py", "start": 2, "end": 2, "text": "x"}),
    ("review-clear", {"file": "/a.py"}, {"file": "/a.py"}),
    ("review-clear", {}, {"file": None}),
])
def test_a_row_takes_the_args_of_its_shape(kind, args, checked):
    assert HANDS[kind].flow == "action"
    assert HANDS[kind].check(args) == checked
    assert HANDS[kind].flat is None


@pytest.mark.parametrize("severity", ["error", "warning", "info", "hint"])
def test_a_problem_takes_the_four_severities_by_their_names(severity):
    args = {"file": "/a.py", "items": [{**ITEM, "severity": severity}]}
    assert HANDS["review"].check(args)["items"][0]["severity"] == severity


@pytest.mark.parametrize(("kind", "args", "field"), [
    ("review", {"items": []}, "args.file"),
    ("review", {"file": "a.py", "items": []}, "args.file"),
    ("review", {"file": "/a.py"}, "args.items"),
    ("review", {"file": "/a.py", "items": {}}, "args.items"),
    ("review", {"file": "/a.py", "items": [{**ITEM, "severity": 2}]}, "args.items.0.severity"),
    ("review", {"file": "/a.py", "items": [{**ITEM, "severity": "note"}]}, "args.items.0.severity"),
    ("review", {"file": "/a.py", "items": [{**ITEM, "start": 0}]}, "args.items.0.start"),
    ("review", {"file": "/a.py", "items": [{**ITEM, "start": 6}]}, "args.items.0"),
    ("review", {"file": "/a.py", "items": [{"start": 1, "end": 1, "severity": "info"}]}, "args.items.0.message"),
    ("review", {"file": "/a.py", "items": [{**ITEM, "color": "ok"}]}, "args.items.0.color"),
    ("lens", {"file": "/a.py", "line": 0, "text": "x"}, "args.line"),
    ("lens", {"file": "/a.py", "line": "4", "text": "x"}, "args.line"),
    ("lens", {"file": "/a.py", "line": 4}, "args.text"),
    ("hint", {"file": "/a.py", "line": 4, "text": "x"}, "args.column"),
    ("hint", {"file": "/a.py", "line": 4, "column": 0, "text": "x"}, "args.column"),
    ("hover", {"file": "/a.py", "start": 5, "end": 4, "text": "x"}, "args"),
    ("hover", {"file": "/a.py", "start": 1, "text": "x"}, "args.end"),
    ("hover", {"file": "/a.py", "start": 1, "end": 1}, "args.text"),
    ("review-clear", {"file": "a.py"}, "args.file"),
    ("review-clear", {"file": "/a.py", "line": 1}, "args.line"),
])
def test_args_that_are_not_the_shape_of_the_row_are_refused_naming_the_field(kind, args, field):
    with pytest.raises(BadArgs) as refused:
        HANDS[kind].check(args)
    assert refused.value.message.startswith(f"{field}: ")
