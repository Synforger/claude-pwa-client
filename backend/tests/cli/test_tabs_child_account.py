"""`tabs child-account`: the question it sends, the one line it prints, and the exit codes a program goes by."""
from __future__ import annotations

import pytest

from backend.cli import child_account, tabs

ANSWER = {"account": "personal", "home": "work", "pinned": False}


class _Calls:
    def __init__(self, status=200, body=None) -> None:
        self.status, self.body, self.made = status, ANSWER if body is None else body, []

    def __call__(self, path, form=None, method=None, timeout=None):
        self.made.append((path, form, method))
        return self.status, self.body


@pytest.fixture(autouse=True)
def _in_a_tab(monkeypatch):
    monkeypatch.setenv("PWA_SID", "ses_p")
    monkeypatch.delenv("AGENT_CHILD", raising=False)


@pytest.mark.parametrize("words, query", [([], ""), (["--account", "work"], "?account=work")])
def test_it_asks_about_its_own_tab_and_prints_the_name_alone(words, query, capsys):
    calls = _Calls()
    assert child_account.run(words, calls) == 0
    assert calls.made == [(f"/sessions/ses_p/child-account{query}", None, None)]
    assert capsys.readouterr() == ("personal\n", "")


def test_a_child_tab_is_answered_too(monkeypatch, capsys):
    monkeypatch.setenv("AGENT_CHILD", "1")
    assert child_account.run([], _Calls()) == 0
    assert capsys.readouterr().out == "personal\n"


@pytest.mark.parametrize("status, body", [
    (0, {"detail": {"message": "backend に繋がりません", "may_have_arrived": False}}),
    (404, {"detail": "Not Found"}),                              # a backend without the door
    (500, {}),
    (200, {"account": None, "home": None, "pinned": False}),     # no account is the default one
])
def test_no_account_to_go_by_ends_with_3_and_one_line(status, body, capsys):
    assert child_account.run([], _Calls(status, body)) == 3
    out, err = capsys.readouterr()
    assert out == "" and err.startswith("tabs: no account for a child") and err.count("\n") == 1


def test_a_refusal_ends_with_1_and_its_code(capsys):
    body = {"detail": {"code": "child_account_unknown", "message": "no such account"}}
    assert child_account.run(["--account", "wrok"], _Calls(400, body)) == 1
    assert capsys.readouterr() == ("", "tabs: no account for a child [child_account_unknown]: no such account\n")


@pytest.mark.parametrize("words", [["work"], ["--account"], ["--account", " "], ["--account", "work", "more"]])
def test_other_words_send_nothing(words, capsys):
    calls = _Calls()
    assert child_account.run(words, calls) == 2 and calls.made == []
    assert "usage: tabs child-account" in capsys.readouterr().err


def test_outside_a_tab_nothing_is_asked(monkeypatch, capsys):
    monkeypatch.delenv("PWA_SID")
    calls = _Calls()
    assert child_account.run([], calls) == 1 and calls.made == []
    assert "PWA_SID" in capsys.readouterr().err


def test_tabs_hands_the_words_to_it(monkeypatch, capsys):
    calls = _Calls()
    monkeypatch.setattr(tabs, "call", calls)
    assert tabs.main(["child-account", "--account", "work"]) == 0
    assert calls.made == [("/sessions/ses_p/child-account?account=work", None, None)]
