"""`tabs ide` (`cli/ide.py`): what each form asks the backend for, with a file made absolute from where it runs, and
the one line it prints when the backend refuses."""
from __future__ import annotations

import pytest

from backend.cli import ide, tabs


@pytest.fixture
def asked(monkeypatch, tmp_path) -> list[tuple]:
    """The calls the command made. `answer` is what the backend answers."""
    monkeypatch.setenv("PWA_SID", "ses_x")
    monkeypatch.chdir(tmp_path)
    calls = _Calls()
    calls.answer = (200, {"ok": True})

    def call(path, form=None, method=None):
        calls.append((path, form))
        return calls.answer

    monkeypatch.setattr(tabs, "call", call)
    return calls


class _Calls(list):
    answer: tuple[int, dict]


def _run(*argv: str) -> int:
    return tabs.main(["ide", *argv])


def test_where_reads_the_window_and_prints_the_file_and_lines(asked, capsys):
    asked.answer = (200, {"window": "w", "name": "app", "folder": "/work/app", "file": "/work/app/a.py",
                          "selection": None, "visible": {"start": 1, "end": 40}, "at": 1.0})
    assert _run("where") == 0
    assert asked == [("/sessions/ses_x/ide", None)]
    assert capsys.readouterr().out.splitlines() == [
        "window:    app", "folder:    /work/app", "file:      /work/app/a.py", "selection: none", "visible:   1-40"]


@pytest.mark.parametrize(("argv", "form"), [
    (["open", "src/a.py:12"], {"kind": "open", "start": 12, "end": 12}),
    (["mark", "src/a.py", "3-5"], {"kind": "mark", "start": 3, "end": 5, "color": "info"}),
    (["mark", "src/a.py", "3-5", "--color", "ok"], {"kind": "mark", "start": 3, "end": 5, "color": "ok"}),
    (["clear", "src/a.py"], {"kind": "clear"}),
])
def test_an_action_is_sent_with_the_file_made_absolute(asked, tmp_path, argv, form):
    assert _run(*argv) == 0
    assert asked == [("/sessions/ses_x/ide/actions", {**form, "file": str(tmp_path.resolve() / "src" / "a.py")})]


@pytest.mark.parametrize("argv", [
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
