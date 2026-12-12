"""The forms of `tabs ide decorate | tour | notify | pick` (`cli/ide.py`): what each asks the backend for, with files made
absolute from where it runs, and what it prints for the answer."""
from __future__ import annotations

import json

import pytest

from backend.cli import ide, tabs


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
    answer: tuple[int, object]
    timeouts: list


def _run(*argv: str) -> int:
    return tabs.main(["ide", *argv])


def test_decorate_sends_each_file_with_its_badge_and_its_tooltip_when_it_has_one(asked, tmp_path, capsys):
    assert _run("decorate", "a.py", "M", "--tip", "edited by the tab", "b.py", "🙂") == 0
    root = str(tmp_path.resolve())
    assert asked == [("/sessions/ses_x/ide/actions", {"kind": "decorate", "args": {"files": [
        {"file": f"{root}/a.py", "badge": "M", "tooltip": "edited by the tab"},
        {"file": f"{root}/b.py", "badge": "🙂"}]}})]
    assert capsys.readouterr().out == "decorated: 2 file(s)\n"


def test_tour_reads_the_json_file_and_makes_the_files_of_its_steps_absolute(asked, tmp_path, capsys):
    (tmp_path / "tour.json").write_text(json.dumps({"title": "how it runs", "steps": [
        {"file": "src/a.py", "line": 3, "text": "starts here"}, {"file": "/abs/b.py", "line": 9, "text": "ends"}]}))
    assert _run("tour", "tour.json") == 0
    root = str(tmp_path.resolve())
    assert asked == [("/sessions/ses_x/ide/actions", {"kind": "tour", "args": {"title": "how it runs", "steps": [
        {"file": f"{root}/src/a.py", "line": 3, "text": "starts here"},
        {"file": "/abs/b.py", "line": 9, "text": "ends"}]}})]
    assert capsys.readouterr().out == "tour: 2 step(s)\n"


def test_a_tour_with_no_steps_takes_the_tour_away(asked, tmp_path, capsys):
    (tmp_path / "none.json").write_text('{"title": "", "steps": []}')
    assert _run("tour", "none.json") == 0
    assert capsys.readouterr().out == "tour: taken away\n"


@pytest.mark.parametrize(("argv", "level", "text"), [
    (["notify", "build is done"], "info", "build is done"),
    (["notify", "--warn", "tests", "failed"], "warn", "tests failed"),
    (["notify", "--error", "stopped"], "error", "stopped"),
])
def test_notify_sends_the_text_with_its_level(asked, argv, level, text):
    assert _run(*argv) == 0
    assert asked == [("/sessions/ses_x/ide/actions", {"kind": "notify", "args": {"text": text, "level": level}})]


@pytest.mark.parametrize(("answer", "printed"), [
    ({"picked": ["b"]}, "picked: b\n"),
    ({"picked": ["a", "b"]}, "picked: a\npicked: b\n"),
    ({"picked": []}, "picked: nothing\n"),
    ({"picked": None}, "picked: none (the operator closed the list)\n"),
])
def test_pick_asks_with_the_wait_of_its_row_and_prints_the_choice_or_that_the_list_was_closed(
        asked, capsys, answer, printed):
    asked.answer = (200, {"result": answer})
    assert _run("pick", "which one", "a", "b", "--multi") == 0
    assert asked == [("/sessions/ses_x/ide/queries",
                      {"kind": "pick", "args": {"title": "which one", "options": ["a", "b"], "multi": True}})]
    assert asked.timeouts == [100.0 + ide.ANSWER_GRACE_SEC]
    assert capsys.readouterr().out == printed


@pytest.mark.parametrize("argv", [
    ["decorate"], ["decorate", "a.py"], ["decorate", "a.py", "M", "--tip"], ["decorate", "a.py", "--tip", "x"],
    ["tour"], ["tour", "a", "b"], ["notify"], ["notify", "--warn"],
    ["pick"], ["pick", "only a title"],
])
def test_a_form_the_command_does_not_have_prints_the_usage_and_asks_nothing(asked, capsys, argv):
    assert _run(*argv) == 2
    assert asked == [] and capsys.readouterr().err.startswith("usage: tabs ide ")


@pytest.mark.parametrize(("content", "said"), [
    (None, "cannot read the tour file tour.json"),
    (b"\xff\xfe", "is not UTF-8 text"),
    (b"{not json", "is not JSON"),
    (b"[1]", "must be a JSON object"),
    (b'{"title": "t"}', 'needs a "steps" list'),
    (b'{"title": "t", "steps": [{"line": 1}]}', 'needs a "steps" list'),
    (b'{"title": "t", "steps": [{"file": "/a.py", "line": 1, "text": "' + b"x" * (1024 * 1024) + b'"}]}',
     "too large"),
])
def test_a_tour_file_the_command_cannot_send_ends_it_with_one_line_before_anything_is_asked(
        asked, tmp_path, content, said):
    if content is not None:
        (tmp_path / "tour.json").write_bytes(content)
    with pytest.raises(SystemExit) as refused:
        _run("tour", "tour.json")
    assert str(refused.value).startswith("tabs: ") and said in str(refused.value)
    assert asked == []


def test_the_usage_lists_the_four_forms():
    assert all(word in ide.usage() for word in ("tabs ide decorate", "tabs ide tour", "tabs ide notify", "tabs ide pick"))
