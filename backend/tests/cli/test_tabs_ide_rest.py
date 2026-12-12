"""The commands of `tabs ide` that ask the window about the debugger, tasks, links, review marks, timelines, files and
notebooks: what each form asks of the backend, what it prints, and that a path this tab may not read is left out."""
from __future__ import annotations

import json

import pytest

from backend.cli import ide, tabs
from backend.cli.ide_commands import guard

REFUSES_SECRET = """import sys
refused = [path for path in sys.argv[2:] if "secret" in path]
for path in refused:
    print(path, file=sys.stderr)
sys.exit(1 if refused else 0)
"""


@pytest.fixture
def asked(monkeypatch, tmp_path) -> list[dict]:
    """The calls the command made: path, body and timeout. `answer` is what the backend answers."""
    monkeypatch.setenv("PWA_SID", "ses_x")
    monkeypatch.setenv("AGENT_ROOT", str(tmp_path / "agent"))
    monkeypatch.setenv("AGENT_TIER", "tiers/A")
    monkeypatch.chdir(tmp_path)
    script = tmp_path / "area-guard.py"
    script.write_text(REFUSES_SECRET)
    monkeypatch.setattr(guard, "GUARD_SCRIPT", script)
    calls = _Calls()
    calls.answer = (200, {"ok": True})

    def call(path, form=None, method=None, timeout=None, body=None):
        calls.append({"path": path, "body": body, "timeout": timeout})
        return calls.answer

    monkeypatch.setattr(tabs, "call", call)
    return calls


class _Calls(list):
    answer: tuple[int, dict]


def _run(*argv: str) -> int:
    return tabs.main(["ide", *argv])


def test_breakpoints_asks_the_query_door_and_leaves_out_and_counts_the_files_the_guard_refuses(asked, capsys):
    asked.answer = (200, {"result": {"dropped": 1, "breakpoints": [
        {"file": "/w/a.py", "line": 3, "condition": None, "enabled": True},
        {"file": "/w/secret/b.py", "line": 9, "condition": "x > 1", "enabled": True},
        {"file": "/w/c.py", "line": 7, "condition": "n\n== 2", "enabled": False}]}})

    assert _run("breakpoints") == 0

    assert asked[0]["path"] == "/sessions/ses_x/ide/queries"
    assert asked[0]["body"] == {"kind": "breakpoints", "args": {}}
    assert asked[0]["timeout"] == ide.COMMANDS["breakpoints"].wait_sec + ide.ANSWER_GRACE_SEC
    assert capsys.readouterr().out.splitlines() == ["/w/a.py:3", "/w/c.py:7  if n\\n== 2  (disabled)", "dropped: 2 (more than the answer holds, not a file on disk, or a file this tab may not read)"]


def test_without_the_guard_every_breakpoint_is_left_out(asked, monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(guard, "GUARD_SCRIPT", tmp_path / "missing.py")
    asked.answer = (200, {"result": {"dropped": 0, "breakpoints": [
        {"file": "/w/a.py", "line": 3, "condition": None, "enabled": True}]}})
    assert _run("breakpoints") == 0
    assert capsys.readouterr().out.splitlines() == ["no breakpoints", "dropped: 1 (more than the answer holds, not a file on disk, or a file this tab may not read)"]


def test_debug_asks_for_the_file_made_absolute_and_prints_the_frames_the_guard_lets_through_and_the_variables(
        asked, tmp_path, capsys):
    asked.answer = (200, {"result": {"stopped": True, "dropped": 2, "frames": [
        {"name": "run", "file": "/w/a.py", "line": 5},
        {"name": "load", "file": "/w/secret/key.py", "line": 1}],
        "variables": [{"name": "count", "value": "3", "type": "int"}, {"name": "text", "value": "a\nb", "type": None}]}})

    assert _run("debug", "src/a.py") == 0

    assert asked[0]["body"] == {"kind": "debug-state", "args": {"file": str(tmp_path.resolve() / "src" / "a.py")}}
    assert capsys.readouterr().out.splitlines() == [
        "stopped: yes", "frames:", "  run  /w/a.py:5", "variables:", "  count = 3 (int)", "  text = a\\nb",
        "dropped: 3 (more than the answer holds, not a file on disk, or a file this tab may not read)"]


def test_debug_says_so_when_the_debugger_is_not_stopped(asked, capsys):
    asked.answer = (200, {"result": {"stopped": False, "frames": [], "variables": [], "dropped": 0}})
    assert _run("debug", "a.py") == 0
    assert capsys.readouterr().out == "stopped: no\n"


def test_tasks_lists_what_the_window_can_run_and_says_when_it_is_not_trusted(asked, capsys):
    asked.answer = (200, {"result": {"trusted": True, "tasks": [{"name": "build", "source": "npm"}]}})
    assert _run("tasks") == 0
    assert asked[0]["path"] == "/sessions/ses_x/ide/queries"
    assert capsys.readouterr().out == "build  (npm)\n"
    asked.answer = (200, {"result": {"trusted": False, "tasks": []}})
    assert _run("tasks") == 0
    assert "not trusted" in capsys.readouterr().out


def test_tasks_run_asks_the_action_door_without_a_wait_and_says_it_depends_on_the_operator(asked, capsys):
    assert _run("tasks", "--run", "build all") == 0
    assert asked[0]["path"] == "/sessions/ses_x/ide/actions"
    assert asked[0]["body"] == {"kind": "run-task", "args": {"name": "build all"}}
    assert asked[0]["timeout"] is None
    assert "only if the operator accepts" in capsys.readouterr().out


def test_find_asks_with_the_default_or_the_max_given_and_leaves_out_and_counts_the_files_the_guard_refuses(
        asked, capsys):
    asked.answer = (200, {"result": {"dropped": 1, "files": ["/w/a.py", "/w/secret/b.py", "/w/c.py"]}})

    assert _run("find", "**/*.py") == 0
    assert _run("find", "src/*.md", "--max", "5") == 0

    assert [call["body"] for call in asked] == [
        {"kind": "find-files", "args": {"glob": "**/*.py", "max": 100}},
        {"kind": "find-files", "args": {"glob": "src/*.md", "max": 5}}]
    assert asked[0]["path"] == "/sessions/ses_x/ide/queries"
    assert capsys.readouterr().out.splitlines()[:3] == ["/w/a.py", "/w/c.py", (
        "dropped: 2 (more than the answer holds, not a file on disk, or a file this tab may not read)")]


def test_notebook_asks_for_the_file_made_absolute_and_prints_each_cell(asked, tmp_path, capsys):
    asked.answer = (200, {"result": {"cells": [
        {"index": 0, "kind": "markup", "language": "markdown", "text": "# Title"},
        {"index": 1, "kind": "code", "language": "python", "text": "x = 1\nprint(x)"}]}})

    assert _run("notebook", "n.ipynb") == 0

    assert asked[0]["body"] == {"kind": "notebook", "args": {"file": str(tmp_path.resolve() / "n.ipynb")}}
    assert capsys.readouterr().out == (
        "--- cell 0 (markup, markdown)\n# Title\n--- cell 1 (code, python)\nx = 1\nprint(x)\n")


def test_open_url_asks_the_action_door_and_says_it_depends_on_the_operator(asked, capsys):
    assert _run("open-url", "https://example.com/a?b=1") == 0
    assert asked[0]["path"] == "/sessions/ses_x/ide/actions"
    assert asked[0]["body"] == {"kind": "open-url", "args": {"url": "https://example.com/a?b=1"}}
    assert "only if the operator accepts" in capsys.readouterr().out


def test_scm_sends_the_rows_of_the_json_file_with_their_files_made_absolute(asked, tmp_path, capsys):
    (tmp_path / "rows.json").write_text(json.dumps([{"file": "src/a.py", "note": "check the loop"}]))

    assert _run("scm", "rows.json") == 0

    assert asked[0]["path"] == "/sessions/ses_x/ide/actions"
    assert asked[0]["body"] == {"kind": "scm-review", "args": {
        "files": [{"file": str(tmp_path.resolve() / "src" / "a.py"), "note": "check the loop"}]}}
    assert capsys.readouterr().out == "set: 1 file waiting for review\n"


def test_timeline_sends_the_rows_of_the_json_file_for_the_file_made_absolute(asked, tmp_path, capsys):
    rows = [{"at": "2026-12-12T18:30:00+09:00", "label": "edited", "detail": "two lines changed"}]
    (tmp_path / "rows.json").write_text(json.dumps(rows))

    assert _run("timeline", "a.py", "rows.json") == 0

    assert asked[0]["body"] == {"kind": "timeline", "args": {"file": str(tmp_path.resolve() / "a.py"), "items": rows}}
    assert "1 row(s)" in capsys.readouterr().out


@pytest.mark.parametrize(("content", "line"), [
    (None, "cannot read the file rows.json"),
    (b"\xff\xfe", "is not UTF-8 text"),
    (b"[{", "is not JSON"),
    (b'{"file": "a"}', "must hold a JSON list of objects"),
    (b"[1]", "must hold a JSON list of objects"),
    (b"[" + b" " * (1024 * 1024) + b"]", "is too large"),
])
@pytest.mark.parametrize("argv", [["scm", "rows.json"], ["timeline", "a.py", "rows.json"]])
def test_a_json_file_that_cannot_be_used_ends_the_command_with_one_line_before_it_asks(
        asked, tmp_path, argv, content, line):
    if content is not None:
        (tmp_path / "rows.json").write_bytes(content)

    with pytest.raises(SystemExit) as ended:
        _run(*argv)

    assert str(ended.value).startswith("tabs: ") and line in str(ended.value) and "\n" not in str(ended.value)
    assert asked == []


@pytest.mark.parametrize("argv", [
    ["breakpoints", "a.py"], ["debug"], ["debug", "a.py", "b.py"], ["tasks", "build"], ["tasks", "--run"],
    ["tasks", "--run", "a", "b"], ["open-url"], ["open-url", "a", "b"], ["scm"], ["scm", "a.json", "b.json"],
    ["timeline", "a.py"], ["timeline", "a.py", "r.json", "x"], ["find"], ["find", "a", "--max"],
    ["find", "a", "--max", "0"], ["find", "a", "--max", "201"], ["find", "a", "--max", "x"], ["find", "a", "b"],
    ["notebook"], ["notebook", "a", "b"],
])
def test_a_form_the_command_does_not_have_prints_the_usage_and_asks_nothing(asked, capsys, argv):
    assert _run(*argv) == 2
    assert asked == [] and capsys.readouterr().err.startswith("usage: tabs ide ")
