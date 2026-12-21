"""`tabs deck work` and `tabs deck log`: the call each word makes, the words that are refused, and the commands run against the real doors (a test client
stands in for the connection) with the folder they make, what `show` and `record` print of it, and the entry a `done` adds."""
from __future__ import annotations

import pytest

from backend.cli import deck
from backend.cli.deck_plan import BadWords, plan_of
from backend.deck.doors import tier_folders
from backend.tests.deck.deck_env import AGENT, DECK_TIER, deck_env, make_tree  # noqa: F401


def _plan(*words: str):
    made = plan_of(words[0], list(words[1:]), "ses_a", "conv-1")
    return made.method, made.path, made.body


def test_work_and_log_make_the_calls_of_their_doors() -> None:
    assert _plan("work", "245") == ("POST", "/deck/items/{book}/245/work", {"tab": "ses_a"})
    assert _plan("work", "personal#245", "--name", "c1-c2") == ("POST", "/deck/items/personal/245/work", {"tab": "ses_a", "name": "c1-c2"})
    assert _plan("log", "7", "--what", "made it", "--decided", "one file", "--next", "test it") == (
        "POST", "/deck/items/{book}/7/log", {"tab": "ses_a", "what": "made it", "decided": "one file", "next": "test it"})
    assert _plan("log", "7", "--what", "x", "--name", "short", "--book", "company")[1:] == (
        "/deck/items/company/7/log", {"tab": "ses_a", "what": "x", "name": "short"})


@pytest.mark.parametrize("words", [["work"], ["work", "1", "2"], ["work", "1", "--what", "x"], ["log", "1"], ["log", "--what", "x"], ["log", "1", "--what", " "],
                                   ["log", "1", "--what", "x", "--set", "y"]])
def test_words_that_are_not_a_form_of_work_or_log_are_refused(words) -> None:
    with pytest.raises(BadWords):
        plan_of(words[0], words[1:], "ses_a", None)


def test_a_value_written_at_a_file_is_the_text_of_the_file(tmp_path) -> None:
    body = tmp_path / "what.txt"
    body.write_text("line one\nline two\n")
    assert _plan("log", "7", "--what", f"@{body}")[2]["what"] == "line one\nline two"


def _through(env, monkeypatch):
    monkeypatch.setenv("PWA_SID", "ses_deck")
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", "conv-ses_deck")

    def call(path, form=None, method=None, timeout=None, body=None):
        answer = env.client.request(method or "GET", path, json=body)
        return answer.status_code, answer.json()

    return call


def _run(call, capsys, *words: str) -> tuple[int, str, str]:
    code = deck.run(list(words), call)
    out, err = capsys.readouterr()
    return code, out, err


def test_a_tab_makes_the_folder_of_a_task_writes_in_its_log_and_closes_it_with_the_words(deck_env, monkeypatch, capsys) -> None:
    folder = deck_env.root / "agents" / AGENT
    (folder / DECK_TIER).mkdir(parents=True)
    monkeypatch.setattr(tier_folders, "tier_agents", lambda: {AGENT: {"cwd": str(folder)}})
    task = make_tree(deck_env)["task"]
    call = _through(deck_env, monkeypatch)
    path = f"{DECK_TIER}/work/{task}-task/"
    code, out, err = _run(call, capsys, "work", str(task))
    assert (code, err) == (0, "") and out.startswith(f"置き場を用意しました: {path}")
    assert _run(call, capsys, "work", str(task))[1].startswith(f"置き場を用意しました: {path}") and len(list((folder / DECK_TIER / "work").iterdir())) == 1
    assert f"work_path: {path}" in _run(call, capsys, "show", str(task))[1]
    code, out, err = _run(call, capsys, "log", str(task), "--what", "made the door", "--decided", "one file", "--next", "test it")
    assert (code, err) == (0, "") and out.startswith("経緯に 1 件足しました")
    record = _run(call, capsys, "record", str(task))[1]
    assert "log.md  起きた事: made the door / 決め: one file / 次の 1 手: test it" in record
    code, out, err = _run(call, capsys, "done", str(task), "--evidence", "commit abc\nmore https://example.test/proof")
    assert (code, err) == (0, "") and "置き場の log.md に「済」の 1 件を足しました" in out
    assert "起きた事: 済: commit abc" in _run(call, capsys, "record", str(task))[1]


def test_the_work_written_before_the_folder_is_written_into_its_log_oldest_first_and_is_read_in_the_history(deck_env, monkeypatch, capsys) -> None:
    folder = deck_env.root / "agents" / AGENT
    (folder / DECK_TIER).mkdir(parents=True)
    monkeypatch.setattr(tier_folders, "tier_agents", lambda: {AGENT: {"cwd": str(folder)}})
    task = make_tree(deck_env)["task"]
    call = _through(deck_env, monkeypatch)
    assert _run(call, capsys, "log", str(task), "--what", "read the code", "--next", "write the test")[0] == 0
    assert _run(call, capsys, "log", str(task), "--what", "wrote the test", "--decided", "keep it small")[0] == 0
    assert not (folder / DECK_TIER / "work").exists()
    assert _run(call, capsys, "work", str(task))[0] == 0
    written = (folder / DECK_TIER / "work" / f"{task}-task" / "log.md").read_text()
    assert written.count("## ") == 2
    assert written.index("- 起きた事: read the code") < written.index("- 起きた事: wrote the test")
    assert "- 次の 1 手: write the test" in written and "- 決め: keep it small" in written
    record = _run(call, capsys, "record", str(task))[1]
    assert "log.md  起きた事: read the code / 次の 1 手: write the test" in record and "log.md  起きた事: wrote the test / 決め: keep it small" in record
    _run(call, capsys, "work", str(task), "--name", "renamed")
    assert (folder / DECK_TIER / "work" / f"{task}-renamed" / "log.md").read_text().count("## ") == 2


def test_a_name_given_again_moves_the_folder_and_says_so(deck_env, monkeypatch, capsys) -> None:
    folder = deck_env.root / "agents" / AGENT
    (folder / DECK_TIER).mkdir(parents=True)
    monkeypatch.setattr(tier_folders, "tier_agents", lambda: {AGENT: {"cwd": str(folder)}})
    task = make_tree(deck_env)["task"]
    call = _through(deck_env, monkeypatch)
    _run(call, capsys, "work", str(task), "--name", "typo")
    code, out, err = _run(call, capsys, "work", str(task), "--name", "right")
    assert (code, err) == (0, "") and out.startswith(f"置き場の名前を直しました: {DECK_TIER}/work/{task}-typo/ → {DECK_TIER}/work/{task}-right/")
    assert [path.name for path in (folder / DECK_TIER / "work").iterdir()] == [f"{task}-right"]


def test_a_refusal_of_the_folder_is_said_with_its_code_and_what_to_do(deck_env, monkeypatch, capsys) -> None:
    ids = make_tree(deck_env)
    call = _through(deck_env, monkeypatch)
    code, _out, err = _run(call, capsys, "work", str(ids["goal"]))
    assert code == 1 and "[deck_refused]" in err and "work_not_for_level" in err and "プロジェクトとタスクだけ" in err
