"""The hands `note` and `note-clear` (`ide/hands/add_note.py`, `clear_notes.py`): the args a tab writes, the id a note
gets from its place, and the tab that the backend adds to the note the window receives."""
from __future__ import annotations

import pytest

from backend.ide import tell_window, window_table
from backend.ide.hands import HANDS, BadArgs
from backend.ide.window_table import Place


@pytest.fixture(autouse=True)
def no_windows(monkeypatch):
    monkeypatch.setattr(window_table, "_rows", {})
    monkeypatch.setattr(window_table, "_window_of_tab", {})


def test_a_note_gets_the_id_of_its_place_and_the_same_place_gets_the_same_id():
    first = HANDS["note"].check({"file": "/a.py", "line": 3, "text": "why this?"})
    again = HANDS["note"].check({"file": "/a.py", "line": 3, "text": "another words"})
    elsewhere = HANDS["note"].check({"file": "/a.py", "line": 4, "text": "why this?"})
    other_file = HANDS["note"].check({"file": "/b.py", "line": 3, "text": "why this?"})
    assert set(first) == {"file", "line", "text", "id"}
    assert len(first["id"]) == 12
    assert first["id"] == again["id"]
    assert len({first["id"], elsewhere["id"], other_file["id"]}) == 3


@pytest.mark.parametrize(("kind", "args", "field"), [
    ("note", {"file": "a.py", "line": 1, "text": "x"}, "args.file"),
    ("note", {"file": "/a.py", "line": 0, "text": "x"}, "args.line"),
    ("note", {"file": "/a.py", "line": 1, "text": ""}, "args.text"),
    ("note", {"file": "/a.py", "text": "x"}, "args.line"),
    ("note", {"file": "/a.py", "line": 1, "text": "x", "id": "abc"}, "args.id"),
    ("note", {"file": "/a.py", "line": 1, "text": "x", "tab": "ses_other"}, "args.tab"),
    ("note-clear", {"file": "a.py"}, "args.file"),
    ("note-clear", {"line": 1}, "args.line"),
])
def test_a_note_that_is_not_the_shape_of_its_row_is_refused_naming_the_field(kind, args, field):
    with pytest.raises(BadArgs) as refused:
        HANDS[kind].check(args)
    assert refused.value.message.startswith(f"{field}: ")


def test_a_clear_names_a_file_or_none():
    assert HANDS["note-clear"].check({}) == {"file": None}
    assert HANDS["note-clear"].check({"file": "/a.py"}) == {"file": "/a.py"}


def test_the_window_gets_the_tab_that_wrote_the_note_and_no_other_hand_gets_one():
    actions = window_table.connect("win-1")
    window_table.save_place("win-1", Place("app", "/w", "/w/a.py", None, None, window_table.CURRENT_PROTOCOL))
    window_table.speak("ses_x", "win-1")
    assert actions.get_nowait() == window_table.TALKER_CHANGED
    note = HANDS["note"].check({"file": "/a.py", "line": 3, "text": "why?"})

    tell_window.tell("ses_x", HANDS["note"], note)
    tell_window.tell("ses_x", HANDS["note-clear"], {"file": None})

    assert actions.get_nowait() == {"kind": "note", "args": {**note, "tab": "ses_x"}}
    assert actions.get_nowait() == {"kind": "note-clear", "args": {"file": None}}


def test_a_window_of_the_first_protocol_is_refused_a_note():
    window_table.connect("win-1")
    window_table.save_place("win-1", Place("app", "/w", "/w/a.py", None, None, None))
    window_table.speak("ses_x", "win-1")
    with pytest.raises(window_table.ExtensionOld):
        tell_window.tell("ses_x", HANDS["note"], HANDS["note"].check({"file": "/a.py", "line": 1, "text": "x"}))
