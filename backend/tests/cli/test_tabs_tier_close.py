"""`tabs tier-close`, `tabs tier-reopen` and `tabs tier-closed`: the form each sends, what it prints (no path), and what it
refuses before it calls the backend: no `--operator-said`, a child tab, a malformed line."""
from __future__ import annotations

import pytest

from backend.cli import tabs, tier_close

CARD = {"dry_run": True, "tabs": 4, "hidden": 3, "permanent": 1, "assigned_elsewhere": ["work#12"], "closed_below": 1, "stops_first": 2,
        "lines_naming_old_path": 2, "destination": "agents/a/tiers/AP/_archive/Deck", "mark": None, "notice": "none_needed"}


class _Calls:
    def __init__(self, status=200, body=None) -> None:
        self.status, self.body, self.made = status, body or {}, []

    def __call__(self, path, form=None, method=None, timeout=None):
        self.made.append((path, form))
        return self.status, self.body


@pytest.fixture(autouse=True)
def _tab(monkeypatch):
    monkeypatch.delenv("AGENT_CHILD", raising=False)
    monkeypatch.setenv("PWA_SID", "ses_me")


def test_close_sends_the_tab_the_evidence_and_who_asks_and_prints_the_card_without_a_path(capsys):
    calls = _Calls(body={**CARD, "dry_run": False, "mark": "abc123def456", "notice": "sent"})
    assert tier_close.run("tier-close", ["Deck", "--operator-said"], calls) == 0
    assert calls.made == [("/tiers/close", {"tab": "Deck", "evidence": "operator-said", "dry_run": "false", "sender": "ses_me"})]
    out = capsys.readouterr().out
    assert "tabs to stop: 4" in out and "1 tiers below it, closed earlier" in out and "claudes running now (stopped when the tier closes): 2" in out and "tabs tier-reopen abc123def456 --operator-said" in out and "work#12" in out
    assert "agents/" not in out and "_archive" not in out


@pytest.mark.parametrize("state, said", [("archived", "already set aside"), ("missing", "no such folder")])
def test_a_close_that_moves_no_folder_says_why_and_a_reopening_of_it_says_no_folder_was_put_back(state, said, capsys):
    card = {**CARD, "dry_run": False, "mark": "abc123def456", "destination": None, "folder_state": state, "move_skipped": True}
    assert tier_close.run("tier-close", ["Deck", "--operator-said"], _Calls(body=card)) == 0
    out = capsys.readouterr().out
    assert f"the folder is not moved: " in out and said in out and "agents/" not in out
    reopened = _Calls(body={"mark": "m", "tabs": 4, "rows": 3, "folder_put_back": False})
    assert tier_close.run("tier-reopen", ["m", "--operator-said"], reopened) == 0
    assert "no folder was put back" in capsys.readouterr().out


def test_dry_run_sends_the_flag_and_says_nothing_was_changed(capsys):
    calls = _Calls(body=CARD)
    assert tier_close.run("tier-close", ["--dry-run", "ses_a", "--operator-said"], calls) == 0
    assert calls.made[0][1]["dry_run"] == "true" and "dry run: nothing was changed" in capsys.readouterr().out


def test_reopen_and_the_list(capsys):
    calls = _Calls(body={"mark": "m", "tabs": 4, "rows": 3})
    assert tier_close.run("tier-reopen", ["m", "--operator-said"], calls) == 0
    assert calls.made == [("/tiers/reopen", {"mark": "m", "evidence": "operator-said", "sender": "ses_me"})]
    assert "4 tabs are in the list again" in capsys.readouterr().out
    below = _Calls(body={"mark": "m", "tabs": 4, "rows": 3, "still_closed_below": 2})
    assert tier_close.run("tier-reopen", ["m", "--operator-said"], below) == 0
    assert "2 tiers below it, closed earlier, stay closed" in capsys.readouterr().out
    listing = _Calls(body={"closed": [{"mark": "m", "title": "Deck", "closed_at": 0, "tabs": 4, "folder_restored": False}]})
    assert tier_close.run("tier-closed", [], listing) == 0 and listing.made == [("/tiers/closed", None)]
    assert "m  " in capsys.readouterr().out


@pytest.mark.parametrize("command, words", [("tier-close", ["Deck"]), ("tier-close", ["Deck", "--dry-run"]),
                                            ("tier-reopen", ["m"])])
def test_without_the_operators_words_nothing_is_sent(command, words, capsys):
    calls = _Calls()
    assert tier_close.run(command, words, calls) == 1 and calls.made == []
    assert "--operator-said" in capsys.readouterr().err


def test_a_child_tab_is_refused_before_the_backend_is_called(monkeypatch, capsys):
    monkeypatch.setenv("AGENT_CHILD", "1")
    calls = _Calls()
    assert tier_close.run("tier-close", ["Deck", "--operator-said"], calls) == 1 and calls.made == []
    assert "child tab" in capsys.readouterr().err


@pytest.mark.parametrize("command, words", [("tier-close", []), ("tier-close", ["a", "b", "--operator-said"]),
                                            ("tier-reopen", ["--force", "--operator-said"]), ("tier-closed", ["x"])])
def test_other_words_send_nothing(command, words, capsys):
    calls = _Calls()
    assert tier_close.run(command, words, calls) == 2 and calls.made == []
    assert "usage: tabs tier-close" in capsys.readouterr().err


def test_a_refusal_is_printed_with_its_code_and_the_command_fails(capsys):
    calls = _Calls(status=409, body={"detail": {"code": "tier_close_refused", "message": "guard が断りました: uncommitted"}})
    assert tier_close.run("tier-close", ["Deck", "--operator-said"], calls) == 1
    assert "[tier_close_refused]" in capsys.readouterr().err


def test_tabs_hands_the_three_words_to_the_command(monkeypatch):
    seen = []
    monkeypatch.setattr(tier_close, "run", lambda command, argv, call: seen.append((command, argv)) or 0)
    for word in ("tier-close", "tier-reopen", "tier-closed"):
        assert tabs.main([word, "x"]) == 0
    assert [command for command, _ in seen] == ["tier-close", "tier-reopen", "tier-closed"]
