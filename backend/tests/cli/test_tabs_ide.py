"""`tabs ide` (`cli/ide.py`): what each form asks the backend for, with a file made absolute from where it runs, and
the one line it prints when the backend refuses."""
from __future__ import annotations

import pytest

from backend.cli import ide, tabs
from backend.cli.ide_commands import Command


@pytest.fixture
def asked(monkeypatch, tmp_path) -> list[tuple]:
    """The calls the command made. `answer` is what the backend answers."""
    monkeypatch.setenv("PWA_SID", "ses_x")
    monkeypatch.chdir(tmp_path)
    calls = _Calls()
    calls.answer = (200, {"ok": True})
    calls.timeouts = []

    def call(path, form=None, method=None, timeout=None, body=None):
        calls.append((path, body))
        calls.timeouts.append(timeout)
        return calls.answer

    monkeypatch.setattr(tabs, "call", call)
    return calls


class _Calls(list):
    answer: tuple[int, dict]
    timeouts: list


def _run(*argv: str) -> int:
    return tabs.main(["ide", *argv])


def test_where_reads_the_window_and_prints_the_file_and_lines(asked, capsys):
    asked.answer = (200, {"window": "w", "name": "app", "folder": "/work/app", "file": "/work/app/a.py",
                          "selection": None, "visible": {"start": 1, "end": 40}, "at": 1.0})
    assert _run("where") == 0
    assert asked == [("/sessions/ses_x/ide", None)]
    assert capsys.readouterr().out.splitlines() == [
        "window:    app", "folder:    /work/app", "file:      /work/app/a.py", "selection: none", "visible:   1-40"]


def test_where_says_when_the_file_is_the_source_of_a_preview(asked, capsys):
    asked.answer = (200, {"window": "w", "name": "app", "folder": "/work/app", "file": "/work/app/a.md",
                          "selection": None, "visible": None, "preview": True, "at": 1.0})
    assert _run("where") == 0
    assert capsys.readouterr().out.splitlines()[2] == "file:      /work/app/a.md (preview)"


@pytest.mark.parametrize(("argv", "kind", "args"), [
    (["open", "src/a.py:12"], "open", {"start": 12, "end": 12}),
    (["mark", "src/a.py", "3-5"], "mark", {"start": 3, "end": 5, "color": "info"}),
    (["mark", "src/a.py", "3-5", "--color", "ok"], "mark", {"start": 3, "end": 5, "color": "ok"}),
    (["clear", "src/a.py"], "clear", {}),
    (["note", "src/a.py:12", "why", "this?"], "note", {"line": 12, "text": "why this?"}),
    (["note", "src/a.py:12", "why this?"], "note", {"line": 12, "text": "why this?"}),
    (["note", "--clear", "src/a.py"], "note-clear", {}),
])
def test_an_action_is_sent_with_the_file_made_absolute(asked, tmp_path, argv, kind, args):
    assert _run(*argv) == 0
    file = str(tmp_path.resolve() / "src" / "a.py")
    assert asked == [("/sessions/ses_x/ide/actions", {"kind": kind, "args": {"file": file, **args}})]


def test_clearing_the_notes_with_no_file_clears_every_file(asked, capsys):
    assert _run("note", "--clear") == 0
    assert asked == [("/sessions/ses_x/ide/actions", {"kind": "note-clear", "args": {}})]
    assert capsys.readouterr().out == "notes cleared: every file\n"


def test_the_usage_of_a_wrong_form_names_both_forms_of_note(asked, capsys):
    assert _run("note", "--help") == 2
    assert "tabs ide note <file>:<line> <text> | --clear [<file>]" in capsys.readouterr().err


@pytest.mark.parametrize("argv", [
    ["note"], ["note", "a.py:3"], ["note", "a.py", "text"], ["note", "a.py:0", "text"], ["note", "--clear", "a", "b"], ["note", "--help"],
    [], ["open", "a.py"], ["open", "a.py:0"], ["open", ":3"], ["mark", "a.py", "5-3"], ["mark", "a.py", "5"],
    ["mark", "a.py", "3-5", "--color", "red"], ["clear"], ["where", "x"],
])
def test_a_form_the_command_does_not_have_prints_the_usage_and_asks_nothing(asked, capsys, argv):
    assert _run(*argv) == 2
    assert asked == [] and capsys.readouterr().err.startswith("usage: tabs ide ")


@pytest.mark.parametrize("code", ["ide_not_from_vscode", "ide_window_gone"])
@pytest.mark.parametrize("argv", [["where"], ["clear", "a.py"]])
def test_a_refusal_prints_its_one_line(asked, capsys, code, argv):
    asked.answer = (409, {"detail": {"code": code, "message": "x"}})
    assert _run(*argv) == 1
    assert capsys.readouterr().err == f"tabs: [{code}] {ide.REFUSALS[code]}\n"


def test_any_other_failure_prints_what_the_backend_said(asked, capsys):
    asked.answer = (0, {"detail": {"message": "backend に繋がりません"}})
    assert _run("where") == 1
    assert "backend に繋がりません" in capsys.readouterr().err


def test_outside_a_tab_it_does_nothing(asked, monkeypatch, capsys):
    monkeypatch.delenv("PWA_SID")
    assert _run("where") == 1
    assert asked == [] and "PWA_SID" in capsys.readouterr().err


def test_where_also_prints_the_last_hand_the_window_could_not_carry_out(asked, capsys):
    asked.answer = (200, {"window": "w", "name": "app", "folder": "/work/app", "file": None, "selection": None,
                          "visible": None, "at": 1.0, "last_error": {"kind": "diff", "message": "no such file"}})
    assert _run("where") == 0
    assert capsys.readouterr().out.splitlines()[-1] == "last error: diff: no such file"


def test_a_command_of_the_queries_door_asks_with_a_wait_longer_than_the_backends_and_prints_the_result(
        asked, monkeypatch, capsys):
    monkeypatch.setitem(ide.COMMANDS, "probe", Command(
        word="probe", usage="tabs ide probe", door="queries", wait_sec=100.0,
        parse=lambda words: {"kind": "probe", "args": {}} if not words else None,
        show=lambda _asked, body: f"found {body['result']['n']}"))
    asked.answer = (200, {"result": {"n": 3}})

    assert _run("probe") == 0

    assert capsys.readouterr().out == "found 3\n"
    assert asked == [("/sessions/ses_x/ide/queries", {"kind": "probe", "args": {}})]
    assert asked.timeouts == [100.0 + ide.ANSWER_GRACE_SEC]
