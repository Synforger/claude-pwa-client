"""The commands of `tabs ide` that ask the editor's language servers (`cli/ide_commands/`): what each form asks, what is
printed for the answer, and that the answers which carry paths of other files leave out the paths the guard refuses and
count them."""
from __future__ import annotations

import pytest

from backend.cli import ide, tabs
from backend.cli.ide_commands import guard

REFUSES_SECRET = """import sys
refused = [path for path in sys.argv[2:] if "secret" in path]
for path in refused:
    print(path, file=sys.stderr)
sys.exit(1 if refused else 0)
"""


class _Calls(list):
    answer: tuple[int, dict]


@pytest.fixture
def asked(monkeypatch, tmp_path) -> _Calls:
    """The calls the command made; `answer` is what the backend answers. The guard refuses every path with `secret`."""
    monkeypatch.setenv("PWA_SID", "ses_x")
    monkeypatch.setenv("AGENT_ROOT", str(tmp_path / "agent"))
    monkeypatch.setenv("AGENT_TIER", "tiers/A")
    monkeypatch.chdir(tmp_path)
    script = tmp_path / "area-guard.py"
    script.write_text(REFUSES_SECRET)
    monkeypatch.setattr(guard, "GUARD_SCRIPT", script)
    calls = _Calls()
    calls.answer = (200, {"result": {}})

    def call(path, form=None, method=None, timeout=None, body=None):
        calls.append((path, body))
        return calls.answer

    monkeypatch.setattr(tabs, "call", call)
    return calls


def _run(*argv: str) -> int:
    return tabs.main(["ide", *argv])


@pytest.mark.parametrize(("argv", "kind", "args"), [
    (["def", "a.py:12:5"], "definition", {"line": 12, "column": 5}),
    (["refs", "a.py:12"], "references", {"line": 12, "column": None}),
    (["impl", "a.py:3:1"], "implementation", {"line": 3, "column": 1}),
    (["type", "a.py:3"], "type-definition", {"line": 3, "column": None}),
    (["calls", "a.py:7:2"], "calls", {"line": 7, "column": 2, "direction": "in"}),
    (["calls", "a.py:7", "--out"], "calls", {"line": 7, "column": None, "direction": "out"}),
])
def test_a_form_asks_the_query_door_with_the_file_made_absolute(asked, tmp_path, argv, kind, args):
    asked.answer = (200, {"result": {"locations": [], "calls": [], "dropped": 0}})

    assert _run(*argv) == 0

    assert asked == [("/sessions/ses_x/ide/queries", {"kind": kind, "args": {"file": str(tmp_path / "a.py"), **args}})]


@pytest.mark.parametrize(("argv", "kind"), [(["symbols", "a.py"], "symbols"), (["problems", "a.py"], "problems")])
def test_a_file_form_asks_for_the_file_alone(asked, tmp_path, argv, kind):
    asked.answer = (200, {"result": {"symbols": [], "problems": []}})

    assert _run(*argv) == 0

    assert asked == [("/sessions/ses_x/ide/queries", {"kind": kind, "args": {"file": str(tmp_path / "a.py")}})]


@pytest.mark.parametrize("argv", [
    ["def"], ["def", "a.py"], ["def", "a.py:0"], ["refs", "a.py:1", "b.py:2"], ["calls", "a.py:1", "--in"], ["calls", "--out"],
    ["symbols"], ["symbols", "a.py", "b.py"], ["problems", "--help"], ["def", "--help"],
])
def test_a_form_the_command_does_not_have_prints_the_usage_of_every_command_and_asks_nothing(asked, capsys, argv):
    assert _run(*argv) == 2
    printed = capsys.readouterr().err
    for form in ("tabs ide def <file>:<line>[:<column>]", "tabs ide calls <file>:<line>[:<column>] [--out]",
                 "tabs ide symbols <file>", "tabs ide problems <file>"):
        assert form in printed
    assert asked == []


@pytest.mark.parametrize("word", ["def", "refs", "impl", "type"])
def test_the_places_the_guard_refuses_are_left_out_and_counted_with_what_the_window_left_out(asked, capsys, word):
    asked.answer = (200, {"result": {"dropped": 2, "locations": [
        {"file": "/w/a.py", "start": 3, "end": 3},
        {"file": "/w/secret/key.py", "start": 1, "end": 4},
        {"file": "/w/b.py", "start": 10, "end": 12},
    ]}})

    assert _run(word, "/w/a.py:1") == 0

    assert capsys.readouterr().out.splitlines() == [
        "2 places", "/w/a.py:3", "/w/b.py:10-12",
        "dropped: 3 (more than the answer holds, not a file on disk, or a file this tab may not read)",
    ]


def test_calls_leave_out_the_functions_in_files_the_guard_refuses(asked, capsys):
    asked.answer = (200, {"result": {"dropped": 0, "calls": [
        {"name": "main", "file": "/w/m.py", "start": 5, "end": 5},
        {"name": "leak", "file": "/w/secret/l.py", "start": 1, "end": 1},
    ]}})

    assert _run("calls", "/w/a.py:1", "--out") == 0

    assert capsys.readouterr().out.splitlines() == [
        "calls 1", "main  /w/m.py:5",
        "dropped: 1 (more than the answer holds, not a file on disk, or a file this tab may not read)",
    ]


def test_every_place_is_left_out_when_the_guard_cannot_be_asked(asked, monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(guard, "GUARD_SCRIPT", tmp_path / "missing.py")
    asked.answer = (200, {"result": {"dropped": 0, "locations": [{"file": "/w/a.py", "start": 1, "end": 1}]}})

    assert _run("refs", "/w/a.py:1") == 0

    assert capsys.readouterr().out.splitlines()[:2] == ["0 places", "dropped: 1 (more than the answer holds, not a file on disk, or a file this tab may not read)"]


def test_symbols_and_problems_print_one_row_each_and_do_not_ask_the_guard(asked, monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(guard, "GUARD_SCRIPT", tmp_path / "missing.py")
    asked.answer = (200, {"result": {"symbols": [
        {"name": "Box", "kind": "Class", "start": 1, "end": 9, "parent": None},
        {"name": "open", "kind": "Method", "start": 3, "end": 5, "parent": "Box"},
    ]}})
    assert _run("symbols", "/w/secret/a.py") == 0
    assert capsys.readouterr().out.splitlines() == ["2 symbols", "1-9  Class  Box", "3-5  Method  open  (in Box)"]

    asked.answer = (200, {"result": {"problems": [
        {"start": 2, "end": 2, "severity": "error", "message": "bad name", "source": "ruff"},
        {"start": 5, "end": 6, "severity": "hint", "message": "unused", "source": None},
    ]}})
    assert _run("problems", "/w/secret/a.py") == 0
    assert capsys.readouterr().out.splitlines() == ["2 problems", "2-2  error  [ruff] bad name", "5-6  hint  unused"]


def test_a_query_asks_with_a_wait_longer_than_the_one_the_backend_holds(monkeypatch, asked):
    timeouts = []
    monkeypatch.setattr(tabs, "call", lambda path, **kw: timeouts.append(kw["timeout"]) or (200, {"result": {"symbols": []}}))

    assert _run("symbols", "a.py") == 0

    assert timeouts == [10.0 + ide.ANSWER_GRACE_SEC]
