"""A tab with no claude that has a conversation to reopen is moved before it is reopened, by the move a sleeping tab gets
when it is woken (`new_conversation_account.move_before_reopen` → `fallback_patrol.move_before_wake`): once, and the
move reopens the tab itself. The answer says whether the tab is where it is to be opened; the log says `no_claude=1`
for such a tab and `asleep=1` for a sleeping one.

The tab of the fixture has a record, no claude and no terminal; the stop and the reopening of its claude are recorded in
`env.events`, and the move itself is the real one.
"""
from __future__ import annotations

import logging
import time
from types import SimpleNamespace

import pytest

import backend.account_fallback.fallback_patrol as patrol
import backend.account_hold.new_conversation_account as unstarted
import backend.accounts.tab_claim as tab_claim
import backend.accounts.tab_restart as tab_restart
from backend._common.state import SleepMark
from backend.tests.account_fallback.conftest import env, usage_row  # noqa: F401  (= the fixture of these tests)
from backend.tests.async_run import run

REOPEN_COMMAND = "main --resume OLD"


@pytest.fixture
def shell_tab(env, monkeypatch):  # noqa: F811
    """`env.tab` (on work, fallback to personal at 95 % of the 5 hours) with a conversation to reopen, and no claude, no
    command in its shell and no terminal."""
    monkeypatch.setattr(unstarted, "resume_command_for", lambda _sid: REOPEN_COMMAND)
    monkeypatch.setattr(unstarted, "claude_pid_in_pane", lambda _sid: None)
    monkeypatch.setattr(unstarted, "tmux_pane_pids", lambda _sid: [])
    monkeypatch.setattr(unstarted, "kill_tmux_session", lambda _sid: False)
    monkeypatch.setattr(unstarted, "read_all_rate_limits_tail", lambda: env.rows)
    return env


def _reopen(env) -> bool:
    return run(unstarted.move_before_reopen(env.tab.id))


def test_a_tab_at_its_line_is_moved_once_and_reopened_once_and_the_log_says_it_had_no_claude(shell_tab, caplog):
    env = shell_tab
    env.rows = [usage_row(five=100)]
    with caplog.at_level(logging.INFO):
        assert _reopen(env) is True
    assert (env.tab.account_id, env.tab.fallback_from) == ("personal", "work")
    assert env.events == [f"kill {env.tab.id}", f"spawn {env.tab.id}"]            # one stop, one reopening
    assert f"moved session={env.tab.id} from=work to=personal no_claude=1" in caplog.text
    assert "asleep=1" not in caplog.text


def test_a_tab_whose_account_is_clear_is_left_and_the_answer_is_yes(shell_tab):
    env = shell_tab
    env.rows = [usage_row(five=50)]
    assert _reopen(env) is True
    assert (env.tab.account_id, env.tab.fallback_from, env.events) == ("work", None, [])


def test_a_tab_on_the_fallback_is_brought_back_before_it_is_reopened(shell_tab, caplog):
    env = shell_tab
    env.tab.account_id, env.tab.fallback_from = "personal", "work"
    env.rows = [usage_row(five=50)]
    with caplog.at_level(logging.INFO):
        assert _reopen(env) is True
    assert (env.tab.account_id, env.tab.fallback_from) == ("work", None)
    assert f"returned session={env.tab.id} from=personal to=work no_claude=1" in caplog.text


def test_a_sleeping_tab_is_moved_the_same_way_and_the_log_keeps_its_own_field(shell_tab, caplog):
    env = shell_tab
    env.tab.sleep = SleepMark(claude_sid="OLD", record=str(env.src), slept_at=int(time.time()), account_id="work")
    env.rows = [usage_row(five=100)]
    with caplog.at_level(logging.INFO):
        assert _reopen(env) is True
    assert env.tab.account_id == "personal"
    assert f"moved session={env.tab.id} from=work to=personal asleep=1" in caplog.text
    assert "no_claude=1" not in caplog.text


def test_a_tab_another_move_holds_is_not_moved_and_the_answer_is_no(shell_tab):
    env = shell_tab
    env.rows = [usage_row(five=100)]
    with tab_claim.claimed(env.tab.id):
        assert _reopen(env) is False
    assert (env.tab.account_id, env.events) == ("work", [])


def test_a_move_that_fails_leaves_the_tab_where_it_was_and_the_answer_is_no(shell_tab, monkeypatch, caplog):
    env = shell_tab
    env.rows = [usage_row(five=100)]

    async def cannot_stop(_sid):
        return False
    monkeypatch.setattr(tab_restart, "stop_tab", cannot_stop)
    with caplog.at_level(logging.WARNING):
        assert _reopen(env) is False
    assert (env.tab.account_id, env.tab.fallback_from) == ("work", None)
    assert "a tab with no claude stays on its account" in caplog.text


def test_a_sleeping_tab_that_cannot_be_moved_is_answered_no_too(shell_tab):
    env = shell_tab
    env.tab.sleep = SleepMark(claude_sid="OLD", record=str(env.src), slept_at=int(time.time()), account_id="work")
    env.rows = [usage_row(five=100)]
    with tab_claim.claimed(env.tab.id):
        assert _reopen(env) is False


@pytest.mark.parametrize("what", ["a claude runs", "a command runs in the shell"])
def test_a_tab_that_runs_something_is_not_moved(shell_tab, monkeypatch, what):
    env = shell_tab
    env.rows = [usage_row(five=100)]
    if what == "a claude runs":
        monkeypatch.setattr(unstarted, "claude_pid_in_pane", lambda _sid: 777)
    else:
        monkeypatch.setattr(unstarted, "tmux_pane_pids", lambda _sid: [4242])
        monkeypatch.setattr(unstarted.psutil, "Process", lambda _pid: SimpleNamespace(children=lambda: [object()]))
    assert _reopen(env) is True and (env.tab.account_id, env.events) == ("work", [])


def test_a_tab_with_no_conversation_to_reopen_is_not_moved_by_the_reopening(shell_tab, monkeypatch):
    env = shell_tab
    env.rows = [usage_row(five=100)]
    monkeypatch.setattr(unstarted, "resume_command_for", lambda _sid: None)
    assert _reopen(env) is True and (env.tab.account_id, env.events) == ("work", [])


# --- the boundary: a record that cannot be reopened is no conversation ---

def test_a_tab_whose_record_cannot_be_reopened_gets_its_account_written_and_nothing_is_carried_over(shell_tab, monkeypatch):
    env = shell_tab
    monkeypatch.setattr(unstarted, "resume_command_for", lambda _sid: None)       # the record is left, but too old
    env.rows = [usage_row(five=100)]
    before = sorted(path.name for path in env.src.parent.glob("*.jsonl"))
    assert run(unstarted.settle_account_of_unstarted_tab(env.tab.id)) is True
    assert (env.tab.account_id, env.tab.fallback_from) == ("personal", "work")
    assert env.events == []                                                      # no stop, no reopening
    assert list(env.work_dir.glob("*.jsonl")) == []                              # no record written into the other account
    assert sorted(path.name for path in env.src.parent.glob("*.jsonl")) == before
