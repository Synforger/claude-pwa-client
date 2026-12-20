"""The rows of the hands that show the operator something (`decorate`, `tour`, `notify`) and ask them to choose
(`pick`): what each takes, what the window gets, and what is refused naming the field."""
from __future__ import annotations

import pytest

from backend.ide.hands import HANDS, BadArgs


@pytest.mark.parametrize(("kind", "args", "checked"), [
    ("decorate", {"files": [{"file": "/a.py", "badge": "M"}, {"file": "/b.py", "badge": "🙂🙂", "tooltip": "edited"}]},
     {"files": [{"file": "/a.py", "badge": "M", "tooltip": None},
                {"file": "/b.py", "badge": "🙂🙂", "tooltip": "edited"}]}),
    ("decorate", {"files": []}, {"files": []}),
    ("tour", {"title": "t", "steps": [{"file": "/a.py", "line": 3, "text": "here"}]},
     {"title": "t", "steps": [{"file": "/a.py", "line": 3, "text": "here"}]}),
    ("tour", {"title": "", "steps": []}, {"title": "", "steps": []}),
    ("notify", {"text": "done"}, {"text": "done", "level": "info"}),
    ("notify", {"text": "x", "level": "error"}, {"text": "x", "level": "error"}),
    ("pick", {"title": "which", "options": ["a", "b"]}, {"title": "which", "options": ["a", "b"], "multi": False}),
    ("pick", {"title": "which", "options": ["a"], "multi": True}, {"title": "which", "options": ["a"], "multi": True}),
])
def test_a_row_gives_the_window_the_args_with_their_defaults(kind, args, checked):
    assert HANDS[kind].check(args) == checked


@pytest.mark.parametrize(("kind", "args", "field"), [
    ("decorate", {"files": [{"file": "a.py", "badge": "M"}]}, "args.files.0.file"),
    ("decorate", {"files": [{"file": "/a.py", "badge": ""}]}, "args.files.0.badge"),
    ("decorate", {"files": [{"file": "/a.py", "badge": "MMM"}]}, "args.files.0.badge"),
    ("decorate", {"files": [{"file": "/a.py", "badge": "M", "color": "red"}]}, "args.files.0.color"),
    ("decorate", {}, "args.files"),
    ("tour", {"title": "t", "steps": [{"file": "/a.py", "line": 0, "text": "x"}]}, "args.steps.0.line"),
    ("tour", {"title": "t", "steps": [{"file": "/a.py", "line": 1}]}, "args.steps.0.text"),
    ("tour", {"steps": []}, "args.title"),
    ("notify", {"text": ""}, "args.text"),
    ("notify", {"text": "x", "level": "fatal"}, "args.level"),
    ("pick", {"title": "t", "options": []}, "args.options"),
    ("pick", {"title": "t", "options": [str(n) for n in range(51)]}, "args.options"),
    ("pick", {"title": "t", "options": [""]}, "args.options.0"),
    ("pick", {"title": "t", "options": ["a"], "multi": "yes"}, "args.multi"),
])
def test_args_that_are_not_the_shape_of_the_row_are_refused_naming_the_field(kind, args, field):
    with pytest.raises(BadArgs) as refused:
        HANDS[kind].check(args)
    assert refused.value.message.startswith(f"{field}: ")


def test_fifty_options_are_taken_and_only_pick_waits_longer_than_the_others():
    assert HANDS["pick"].check({"title": "t", "options": [str(n) for n in range(50)]})["multi"] is False
    assert HANDS["pick"].wait_sec == 100.0
    assert HANDS["pick"].flow == "query"
    assert {kind: HANDS[kind].flow for kind in ("decorate", "tour", "notify")} == {
        "decorate": "action", "tour": "action", "notify": "action"}


def test_the_talker_is_no_hand_a_tab_can_send():
    assert "talker" not in HANDS
