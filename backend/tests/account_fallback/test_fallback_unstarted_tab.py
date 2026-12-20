"""A tab with no claude and no conversation is settled by the patrol's look at it and shown on the account it will start
on (`fallback_patrol._look`, `accounts_on_wake`), instead of waiting for a claude that is not there.

The tab of the fixture is made unstarted: its record is not found, no claude runs and no terminal exists.
"""
from __future__ import annotations

import pytest

import backend.account_fallback.fallback_patrol as patrol
import backend.account_hold.new_conversation_account as unstarted
import backend.accounts.account_move as account_move
from backend.tests.account_fallback.conftest import env, usage_row  # noqa: F401  (= the fixture of these tests)
from backend.tests.async_run import run


@pytest.fixture
def unstarted_tab(env, monkeypatch):  # noqa: F811
    """`env.tab` (on work, fallback to personal at 95 % of the 5 hours) without a conversation, a claude or a terminal."""
    for module in (unstarted, account_move):
        monkeypatch.setattr(module, "holds_no_conversation", lambda _sid, _meta: True)
    monkeypatch.setattr(unstarted, "claude_pid_in_pane", lambda _sid: None)
    monkeypatch.setattr(unstarted, "tmux_pane_pids", lambda _sid: [])
    monkeypatch.setattr(unstarted, "kill_tmux_session", lambda _sid: False)
    monkeypatch.setattr(unstarted, "read_all_rate_limits_tail", lambda: env.rows)
    monkeypatch.setattr(account_move, "save_sessions_meta", lambda: None)

    def _no_break_read(_sid):
        raise AssertionError("an unstarted tab has no break to read")
    monkeypatch.setattr(patrol, "read_tab_break", _no_break_read)
    return env


def test_the_look_writes_the_account_of_an_unstarted_tab_at_the_line_without_reading_a_break(unstarted_tab):
    env = unstarted_tab
    env.rows = [usage_row(five=100)]
    assert run(patrol.tick()) == [env.tab.id]
    assert (env.tab.account_id, env.tab.fallback_from) == ("personal", "work")
    assert env.events == [] and env.sent == []                       # nothing was stopped, started or said


def test_the_look_brings_an_unstarted_tab_back_to_its_own_account_once_that_is_clear(unstarted_tab):
    env = unstarted_tab
    env.tab.account_id, env.tab.fallback_from = "personal", "work"
    env.rows = [usage_row(five=50)]
    assert run(patrol.tick()) == [env.tab.id]
    assert (env.tab.account_id, env.tab.fallback_from) == ("work", None)


def test_the_look_leaves_an_unstarted_tab_whose_account_is_clear(unstarted_tab):
    env = unstarted_tab
    env.rows = [usage_row(five=50)]
    assert run(patrol.tick()) == [] and env.tab.account_id == "work"


def test_an_unstarted_tab_is_shown_on_the_account_it_will_start_on_without_a_look_at_the_process_table(
        unstarted_tab, monkeypatch):
    env = unstarted_tab
    env.rows = [usage_row(five=100)]

    def _no_process_look(_sid):
        raise AssertionError("the lists must not look at the process table")
    monkeypatch.setattr(unstarted, "claude_pid_in_pane", _no_process_look)
    assert patrol.accounts_on_wake(lambda: env.rows) == {env.tab.id: "personal"}
    assert (env.tab.account_id, env.tab.fallback_from) == ("work", None)          # showing it writes nothing


def test_a_tab_that_holds_a_conversation_is_not_shown_by_the_list_of_woken_accounts(env):  # noqa: F811
    env.rows = [usage_row(five=100)]
    assert patrol.accounts_on_wake(lambda: env.rows) == {}
