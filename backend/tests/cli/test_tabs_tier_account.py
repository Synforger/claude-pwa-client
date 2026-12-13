"""`tabs tier-account`: the form it sends, what it prints, and that a child tab cannot run it; and what `tabs new` sends
and prints about the account of a child."""
from __future__ import annotations

import pytest

from backend.cli import child_start, tabs, tier_account

APPLIED = {"rewritten": 3, "unchanged": 2, "pinned": 1, "kept": 2, "busy": 0}


class _Calls:
    def __init__(self, status=200, body=None) -> None:
        self.status, self.body, self.made = status, body or {}, []

    def __call__(self, path, form=None, method=None, timeout=None):
        self.made.append((path, form))
        return self.status, self.body


@pytest.fixture(autouse=True)
def _not_a_child(monkeypatch):
    monkeypatch.delenv("AGENT_CHILD", raising=False)


@pytest.mark.parametrize("words, form", [
    (["ses_a", "--label", "Company side", "--parent", "work", "--child", "personal"],
     {"tab": "ses_a", "label": "Company side", "parent": "work", "child": "personal"}),
    (["--child", "personal", "--parent", "work", "--label", "L", "a tab's name"],
     {"tab": "a tab's name", "label": "L", "parent": "work", "child": "personal"}),
    (["ses_a", "--remove"], {"tab": "ses_a", "remove": "true"}),
    (["--hierarchy", "ses_a", "--label", "L", "--parent", "work", "--child", "personal"],
     {"tab": "ses_a", "hierarchy": "true", "label": "L", "parent": "work", "child": "personal"}),
    (["--default", "--parent", "personal", "--child", "personal"],
     {"default": "true", "parent": "personal", "child": "personal"}),
    (["ses_a", "--label", "L", "--parent", "work", "--child", "personal", "--only-child", "work"],
     {"tab": "ses_a", "label": "L", "parent": "work", "child": "personal", "only_child": "work"}),
    (["ses_a", "--only-parent", "none"], {"tab": "ses_a", "only_parent": "none"}),
    (["--only-child", "personal", "ses_a", "--only-parent", "work"],
     {"tab": "ses_a", "only_parent": "work", "only_child": "personal"}),
    (["ses_a", "--hierarchy"], {"tab": "ses_a", "hierarchy": "true"}),
    (["--hierarchy", "ses_a", "--only-child", "none"], {"tab": "ses_a", "hierarchy": "true", "only_child": "none"}),
    (["--default"], {"default": "true"}),
    (["--default", "--only-parent", "personal"], {"default": "true", "only_parent": "personal"}),
])
def test_the_four_forms_are_sent_as_they_are(words, form, capsys):
    calls = _Calls(body={"applied": APPLIED, "parent": "work", "child": "personal", "label": "L"})
    assert tier_account.run(words, calls) == 0
    assert calls.made == [("/tier-accounts", form)]
    assert "3 changed account, 2 already on it, 1 left pinned, 2 left as they are" in capsys.readouterr().out


@pytest.mark.parametrize("words", [
    [], ["ses_a"], ["ses_a", "--parent", "work", "--child", "personal"], ["--label", "L", "--parent", "w", "--child", "p"],
    ["ses_a", "--remove", "--parent", "work"], ["--default", "--parent", "work"], ["ses_a", "ses_b", "--remove"],
    ["ses_a", "--label", "L", "--parent", "work", "--child"], ["ses_a", "--force"],
    ["ses_a", "--hierarchy", "--parent", "work", "--child", "personal"],       # a hierarchy needs its name
    ["ses_a", "--hierarchy", "--remove"], ["--default", "--hierarchy", "--parent", "work", "--child", "work"],
    ["ses_a", "--remove", "--only-child", "work"], ["ses_a", "--only-child"], ["ses_a", "--only-child", "a", "--only-child", "b"],
    ["--default", "--label", "L"], ["--only-child", "work"], ["ses_a", "--parent", "work", "--only-child", "work"],
])
def test_other_words_send_nothing(words, capsys):
    calls = _Calls()
    assert tier_account.run(words, calls) == 2 and calls.made == []
    assert "usage: tabs tier-account" in capsys.readouterr().err


def test_a_hierarchy_and_the_default_say_how_many_single_rows_they_removed(capsys):
    body = {"applied": APPLIED, "parent": "work", "child": "personal", "label": "L", "removed_rows": 2,
            "only": {"child": "work"}, "resolved": {"parent": "work", "child": "work"}}
    gives = "only(parent=-, child=work)  resolved(parent=work, child=work)"
    assert tier_account.run(["ses_a", "--hierarchy", "--label", "L", "--parent", "work", "--child", "personal"],
                            _Calls(body={**body, "hierarchy": True})) == 0
    assert f"written: L (hierarchy)  parent=work  child=personal  {gives}  (rows of single tiers inside removed: 2)" in capsys.readouterr().out
    assert tier_account.run(["--default", "--parent", "work", "--child", "personal"],
                            _Calls(body={**body, "default": True})) == 0
    assert f"written: default  parent=work  child=personal  {gives}  (rows of single tiers inside removed: 2)" in capsys.readouterr().out
    assert tier_account.run(["ses_a", "--label", "L", "--parent", "work", "--child", "personal"],
                            _Calls(body=body)) == 0
    assert "removed" not in capsys.readouterr().out.splitlines()[0]


def test_a_child_tab_cannot_change_the_accounts_of_a_tier(monkeypatch, capsys):
    monkeypatch.setenv("AGENT_CHILD", "1")
    calls = _Calls()
    assert tier_account.run(["ses_a", "--remove"], calls) == 1 and calls.made == []
    assert "child tab" in capsys.readouterr().err


def test_a_refusal_prints_its_code_and_its_reasons(capsys):
    calls = _Calls(400, {"detail": {"code": "settings_rejected", "message": "m",
                                    "params": {"reasons": ["tier_accounts.tiers.x: `parent` must be one of …"]}}})
    assert tier_account.run(["ses_a", "--remove"], calls) == 1
    error = capsys.readouterr().err
    assert "settings_rejected" in error and "`parent` must be one of" in error


def test_a_tab_being_moved_is_said_with_what_to_do(capsys):
    calls = _Calls(body={"removed": True, "label": "L", "applied": {**APPLIED, "busy": 2}})
    assert tier_account.run(["ses_a", "--remove"], calls) == 0
    printed = capsys.readouterr().out
    assert "removed: L" in printed and "2 being moved right now" in printed


def test_tabs_hands_the_command_word_to_it(monkeypatch):
    calls = _Calls(body={"applied": APPLIED, "removed": True, "label": "L"})
    monkeypatch.setattr(tabs, "call", calls)
    assert tabs.main(["tier-account", "ses_a", "--remove"]) == 0
    assert calls.made == [("/tier-accounts", {"tab": "ses_a", "remove": "true"})]


def test_new_takes_an_account_that_is_not_written_into_the_block():
    asked = child_start.parse_new(["t", "f", "--account", "work", "--model", "haiku"])
    assert asked.account == "work" and asked.settings == {"model": "haiku"}
    assert "account" not in child_start.child_start_text("normal", asked.settings, "x")
    assert child_start.parse_new(["t", "f", "--account", "work", "--account", "personal"]) is None
    assert isinstance(child_start.parse_new(["t", "f", "--account", "a b"]), str)


def test_new_prints_the_account_the_child_runs_on():
    assert child_start.account_lines({"account_id": "work", "account_pinned": True}) == "\n  口座=work (固定)"
    assert child_start.account_lines({"account_id": "personal", "stops_at_once": None}) == "\n  口座=personal"


def test_new_warns_that_a_child_over_the_hold_line_stops_at_once():
    printed = child_start.account_lines({"account_id": "personal", "stops_at_once": {
        "account": "personal", "name": "個人", "instead": [{"id": "work", "name": "会社"}]}})
    assert "個人 の口座が止める線の上なので、この子はすぐ止まります。会社 の口座で立てるなら `--account work`" in printed
