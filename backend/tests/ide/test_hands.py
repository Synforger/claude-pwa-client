"""The table of hands (`ide/hands/`): what each row takes and the fields its window gets, which are what the window has
taken since the first hands."""
from __future__ import annotations

import pytest

from backend.ide.hands import HANDS, BadArgs, Hand
from backend.ide.hands.shared_args import HandArgs, Line


@pytest.mark.parametrize(("kind", "args", "checked", "flat"), [
    ("open", {"file": "/a.py", "start": 7}, {"file": "/a.py", "start": 7, "end": 7},
     {"kind": "open", "file": "/a.py", "start": 7, "end": 7, "color": None}),
    ("open", {"file": "/a.py", "start": 7, "end": 9}, {"file": "/a.py", "start": 7, "end": 9},
     {"kind": "open", "file": "/a.py", "start": 7, "end": 9, "color": None}),
    ("mark", {"file": "/a.py", "start": 3, "end": 5}, {"file": "/a.py", "start": 3, "end": 5, "color": "info"},
     {"kind": "mark", "file": "/a.py", "start": 3, "end": 5, "color": "info"}),
    ("mark", {"file": "/a.py", "start": 3, "end": 5, "color": "ok"},
     {"file": "/a.py", "start": 3, "end": 5, "color": "ok"},
     {"kind": "mark", "file": "/a.py", "start": 3, "end": 5, "color": "ok"}),
    ("clear", {"file": "/a.py"}, {"file": "/a.py"},
     {"kind": "clear", "file": "/a.py", "start": None, "end": None, "color": None}),
])
def test_a_row_checks_its_args_and_gives_the_first_protocol_the_flat_frame_it_always_got(kind, args, checked, flat):
    assert HANDS[kind].check(args) == checked
    assert HANDS[kind].flat(checked) == flat


@pytest.mark.parametrize(("kind", "args", "field"), [
    ("open", {"file": "a.py", "start": 1}, "args.file"),
    ("open", {"start": 1}, "args.file"),
    ("open", {"file": "/a.py", "start": 0}, "args.start"),
    ("open", {"file": "/a.py", "start": "3"}, "args.start"),
    ("open", {"file": "/a.py", "start": 3, "end": 2}, "args"),
    ("open", {"file": "/a.py", "start": 3, "color": "ok"}, "args.color"),
    ("mark", {"file": "/a.py", "start": 3}, "args.end"),
    ("mark", {"file": "/a.py", "start": 3, "end": 5, "color": "red"}, "args.color"),
    ("clear", {"file": "/a.py", "start": 1}, "args.start"),
    ("clear", [], "args"),
])
def test_args_that_are_not_the_shape_of_the_row_are_refused_naming_the_field(kind, args, field):
    with pytest.raises(BadArgs) as refused:
        HANDS[kind].check(args)
    assert refused.value.message.startswith(f"{field}: ")


def test_a_hand_of_the_second_protocol_has_no_flat_frame():
    class Args(HandArgs):
        file: str
        line: Line

    probe = Hand(kind="probe", flow="action", args=Args)
    assert probe.check({"file": "/a", "line": 2}) == {"file": "/a", "line": 2}
    assert probe.flat is None
