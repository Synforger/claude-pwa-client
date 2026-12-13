"""A tab its tier keeps on the account it belongs to (`only`) is offered that account alone: the hold line of the account
still stops it, but no fallback moves it, no wake-up or message sends it to the fallback, and a new conversation starts
on the account it belongs to. `keeps_home` is replaced here; its own reading of the table is in `tests/accounts`.
"""
from __future__ import annotations

import time

import pytest

import backend.account_hold.hold_mail as hold_mail
import backend.account_hold.hold_patrol as hold_patrol
import backend.account_hold.new_conversation_account as new_conversation
from backend.account_hold.hold_settings import read_rules
from backend.tests.account_hold.conftest import accounts, usage_row
from backend.tests.limit_samples import use_accounts

WORK_LINE_PCT = 90


@pytest.fixture
def work(env, monkeypatch):
    """`env.other` runs on `work`, whose fallback is `personal` from 90 %; `personal` holds at 70 % of the 7 days."""
    use_accounts(monkeypatch, accounts(work_fallback=WORK_LINE_PCT))
    monkeypatch.setattr(new_conversation, "read_all_rate_limits_tail", lambda: env.rows)
    monkeypatch.setattr(new_conversation, "save_sessions_meta", lambda: None)
    return env.other


def keep(monkeypatch, value: bool = True) -> None:
    for module in (hold_mail, hold_patrol, new_conversation):
        monkeypatch.setattr(module, "keeps_home", lambda meta: value)


def usage(env, *, work: int, personal: int) -> None:
    env.rows = [usage_row("work", five=work, seven=10), usage_row("personal", five=10, seven=personal)]


def clear_for(tab, env, *, for_messages: bool = True) -> str | None:
    return hold_mail.clear_account_for(tab, env.rows, read_rules(), time.time(), for_messages=for_messages)


def test_a_kept_tab_whose_account_is_at_its_fallback_line_is_offered_no_account_and_not_the_fallback(env, work, monkeypatch):
    usage(env, work=WORK_LINE_PCT + 5, personal=10)
    assert clear_for(work, env) == "personal"
    keep(monkeypatch)
    assert clear_for(work, env) is None                      # it waits for the line, as a tab both lines hold does
    usage(env, work=WORK_LINE_PCT - 5, personal=95)
    assert clear_for(work, env) == "work"                    # the account it belongs to is clear: it goes on there


def test_a_kept_tab_that_runs_elsewhere_is_offered_the_account_it_belongs_to_once_that_is_under_its_line(env, work, monkeypatch):
    work.account_id, work.fallback_from = "personal", "work"
    keep(monkeypatch)
    usage(env, work=WORK_LINE_PCT + 5, personal=10)
    assert clear_for(work, env) is None
    usage(env, work=20, personal=10)
    assert clear_for(work, env) == "work"


def test_a_kept_tab_on_an_account_over_its_hold_line_is_offered_none_and_a_stopped_tab_is_left_to_the_operator(env, monkeypatch):
    usage(env, work=10, personal=95)
    keep(monkeypatch)
    assert clear_for(env.tab, env) is None
    usage(env, work=10, personal=10)
    assert clear_for(env.tab, env) == "personal" and clear_for(env.tab, env, for_messages=False) is None


def test_a_pinned_kept_tab_on_its_account_runs_there(env, work, monkeypatch):
    work.account_pinned = True
    keep(monkeypatch)
    usage(env, work=WORK_LINE_PCT + 5, personal=95)
    assert clear_for(work, env) == "work"


def test_an_awake_kept_tab_may_not_run_on_at_its_fallback_line_and_runs_where_it_is_under_it(env, work, monkeypatch):
    keep(monkeypatch)
    usage(env, work=WORK_LINE_PCT + 5, personal=10)
    assert hold_mail.account_to_run_on(work, env.rows, read_rules(), time.time()) is None
    usage(env, work=WORK_LINE_PCT - 5, personal=95)
    assert hold_mail.account_to_run_on(work, env.rows, read_rules(), time.time()) == "work"


def test_a_kept_tab_at_its_fallback_line_is_stopped_there_whatever_the_fallback_account_does(env, work, monkeypatch):
    """A tab both lines hold is stopped on its account because the fallback cannot take it; a kept tab is stopped there
    because the fallback never takes it, also while the account it would fall back to is clear."""
    rules = read_rules()
    usage(env, work=WORK_LINE_PCT + 5, personal=10)
    assert hold_patrol._both_at_lines(work, "work", env.rows, rules, time.time()) is False
    keep(monkeypatch)
    assert hold_patrol._both_at_lines(work, "work", env.rows, rules, time.time()) is True
    usage(env, work=WORK_LINE_PCT - 5, personal=95)
    assert hold_patrol._both_at_lines(work, "work", env.rows, rules, time.time()) is False


def test_a_kept_tab_starts_its_new_conversation_on_the_account_it_is_on_not_on_the_fallback(env, work, monkeypatch):
    usage(env, work=WORK_LINE_PCT + 5, personal=10)
    assert new_conversation.account_to_start_on(work) == "personal"
    keep(monkeypatch)
    assert new_conversation.account_to_start_on(work) == "work"             # it stays where it is: the line stops it there


def test_a_kept_tab_that_runs_elsewhere_starts_its_new_conversation_on_its_account_once_that_is_under_its_line(
        env, work, monkeypatch):
    work.account_id, work.fallback_from = "personal", "work"
    keep(monkeypatch)
    usage(env, work=WORK_LINE_PCT + 5, personal=10)
    assert new_conversation.choose_account_for_new_conversation(work.id) is None
    usage(env, work=20, personal=10)
    assert new_conversation.choose_account_for_new_conversation(work.id) == "work"
    assert (work.account_id, work.fallback_from) == ("work", None)


def test_a_tab_whose_account_has_no_fallback_starts_its_new_conversation_there_when_it_runs_elsewhere(env, work):
    """A rewrite of the table that gives a tab to the personal account moves it at its next new conversation: it costs
    nothing then, and no fallback of the account would take it back."""
    work.account_id, work.fallback_from = "work", "personal"
    usage(env, work=10, personal=10)
    assert new_conversation.account_to_start_on(work) == "personal"
    assert new_conversation.choose_account_for_new_conversation(work.id) == "personal"
    assert (work.account_id, work.fallback_from) == ("personal", None)


def test_it_does_not_start_on_the_account_it_belongs_to_while_that_is_over_its_hold_line(env, work):
    work.account_id, work.fallback_from = "work", "personal"
    usage(env, work=10, personal=95)
    assert new_conversation.account_to_start_on(work) == "work"


def test_the_hold_of_a_kept_tab_names_no_account_to_start_on_instead(env, work, monkeypatch):
    usage(env, work=10, personal=95)
    assert new_conversation.stops_at_once(env.tab.id)["only"] is False
    keep(monkeypatch)
    assert new_conversation.stops_at_once(env.tab.id) == {"account": "personal", "name": "Personal", "instead": [],
                                                          "only": True}


def test_a_child_the_table_keeps_on_personal_is_offered_no_account_while_personal_is_over_its_hold_line(
        env, work, monkeypatch):
    """The table is read for real: the tier of the tab keeps its children on `personal`, and the tab is such a child."""
    from backend.tests.account_fallback.test_fallback_keep import keep_children_on_work  # noqa: PLC0415
    keep_children_on_work(monkeypatch, env.tab, account="personal")
    usage(env, work=10, personal=95)
    assert clear_for(env.tab, env) is None
    usage(env, work=10, personal=10)
    assert clear_for(env.tab, env) == "personal"
