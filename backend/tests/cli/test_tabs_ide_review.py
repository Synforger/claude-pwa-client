"""`tabs ide review|lens|hint|hover` (`cli/ide_commands/`): what each form asks the backend for, with files made absolute from where it runs."""
from __future__ import annotations

import json

import pytest

from backend.cli import tabs


@pytest.fixture
def asked(monkeypatch, tmp_path) -> list[tuple]:
    """The calls the command made, from inside `tmp_path`."""
    monkeypatch.setenv("PWA_SID", "ses_x")
    monkeypatch.chdir(tmp_path)
    calls: list[tuple] = []

    def call(path, form=None, method=None, timeout=None, body=None):
        calls.append((path, body))
        return 200, {"ok": True}

    monkeypatch.setattr(tabs, "call", call)
    return calls


def _run(*argv: str) -> int:
    return tabs.main(["ide", *argv])


def _action(kind: str, args: dict) -> tuple:
    return "/sessions/ses_x/ide/actions", {"kind": kind, "args": args}


def test_review_sends_the_problems_of_the_json_file(asked, tmp_path, capsys):
    items = [{"start": 3, "end": 5, "severity": "error", "message": "no check"}]
    (tmp_path / "found.json").write_text(json.dumps(items), encoding="utf-8")

    assert _run("review", "src/a.py", "found.json") == 0

    assert asked == [_action("review", {"file": str(tmp_path.resolve() / "src" / "a.py"), "items": items})]
    assert capsys.readouterr().out == f"reviewed: {tmp_path.resolve() / 'src' / 'a.py'} (1 problems)\n"


def test_an_empty_json_list_asks_for_the_problems_of_the_file_to_go(asked, tmp_path):
    (tmp_path / "none.json").write_text("[]", encoding="utf-8")
    assert _run("review", "a.py", "none.json") == 0
    assert asked == [_action("review", {"file": str(tmp_path.resolve() / "a.py"), "items": []})]


@pytest.mark.parametrize(("content", "reason"), [
    pytest.param(b"{not json", "is not JSON", id="not-json"),
    pytest.param(b'{"start": 1}', "must hold a JSON list of problems", id="not-a-list"),
    pytest.param(b"[\xff]", "is not UTF-8 text", id="not-utf8"),
    pytest.param(b"[" + b'"x",' * 300_000 + b'"x"]', "are too many to show", id="over-1-mb"),
])
def test_a_json_file_that_holds_no_list_of_problems_asks_nothing_and_says_why(asked, tmp_path, content, reason):
    (tmp_path / "bad.json").write_bytes(content)
    with pytest.raises(SystemExit) as refused:
        _run("review", "a.py", "bad.json")
    assert str(refused.value).startswith("tabs: ") and reason in str(refused.value)
    assert asked == []


def test_a_json_file_that_is_not_there_asks_nothing_and_says_so(asked):
    with pytest.raises(SystemExit) as refused:
        _run("review", "a.py", "gone.json")
    assert str(refused.value).startswith("tabs: cannot read the problems file gone.json")
    assert asked == []


def test_review_clear_names_a_file_or_none(asked, tmp_path, capsys):
    assert _run("review", "--clear", "src/a.py") == 0
    assert _run("review", "--clear") == 0
    assert asked == [
        _action("review-clear", {"file": str(tmp_path.resolve() / "src" / "a.py")}),
        _action("review-clear", {}),
    ]
    assert capsys.readouterr().out.splitlines()[-1] == "review cleared: every file"


@pytest.mark.parametrize(("argv", "kind", "args"), [
    (["lens", "src/a.py:12", "check this"], "lens", {"line": 12, "text": "check this"}),
    (["hint", "src/a.py:12:5", "int"], "hint", {"line": 12, "column": 5, "text": "int"}),
    (["hover", "src/a.py:3-8", "why"], "hover", {"start": 3, "end": 8, "text": "why"}),
    (["hover", "src/a.py:3-3", "one line"], "hover", {"start": 3, "end": 3, "text": "one line"}),
])
def test_a_note_is_sent_with_the_file_made_absolute(asked, tmp_path, argv, kind, args):
    assert _run(*argv) == 0
    assert asked == [_action(kind, {"file": str(tmp_path.resolve() / "src" / "a.py"), **args})]


@pytest.mark.parametrize("argv", [
    ["review"], ["review", "a.py"], ["review", "--clear", "a.py", "b.py"], ["review", "a.py", "b.json", "c"],
    ["lens"], ["lens", "a.py:3"], ["lens", "a.py", "text"], ["lens", "a.py:0", "text"], ["lens", ":3", "text"],
    ["lens", "a.py:3", "one", "two"],
    ["hint", "a.py:3", "text"], ["hint", "a.py:3:0", "text"], ["hint", "a.py:3:x", "text"],
    ["hover", "a.py:3", "text"], ["hover", "a.py:5-3", "text"], ["hover", "a.py:3-5"],
])
def test_a_form_the_command_does_not_have_prints_the_usage_and_asks_nothing(asked, capsys, argv):
    assert _run(*argv) == 2
    assert asked == []
    usage = capsys.readouterr().err.splitlines()[-1]
    assert usage.startswith("usage: tabs ide ")
    for form in ("tabs ide review <file> <JSON file> | tabs ide review --clear [<file>]",
                 "tabs ide lens <file>:<line> <text>", "tabs ide hint <file>:<line>:<column> <text>",
                 "tabs ide hover <file>:<start>-<end> <text>"):
        assert form in usage
