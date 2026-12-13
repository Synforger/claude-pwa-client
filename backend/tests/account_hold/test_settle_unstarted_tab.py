"""The account of a tab with no claude and no conversation (`account_hold/new_conversation_account.py`): it is the account
its first start would run on, written only while nothing runs or starts in the tab, and the terminal it had, made for the
account it left, is ended. What the tab borrowed or was asked is never touched.

The terminal and its processes are replaced: `env.claude_pid` is the claude in the pane, `env.shell_children` the commands
under its shell, `env.panes` the shells of the terminal (none = no terminal), `env.killed` the terminals ended.
"""
from __future__ import annotations

import asyncio
import logging
from types import SimpleNamespace

import pytest

import backend.account_hold.hold_mail as hold_mail
import backend.account_hold.hold_resume as hold_resume
import backend.account_hold.new_conversation_account as unstarted
import backend.accounts.account_move as account_move
import backend.terminal.input_ready as input_ready
import backend.terminal.pane_order as pane_order
import backend.terminal.session_resolver as resolver
from backend._common.state import SleepMark
from backend.account_hold.hold_settings import read_rules
from backend.accounts.tab_claim import claimed
from backend.tests.account_hold.conftest import accounts, usage_row
from backend.tests.async_run import run
from backend.tests.limit_samples import use_accounts

WORK_LINE = 90
SHELL_PID = 4242

# the real judgement, which the fixture of the hold's tests replaces with a list of ids
REAL_IS_UNSTARTED_TAB = unstarted.is_unstarted_tab
REAL_HAS_NO_CLAUDE = unstarted.has_no_claude


@pytest.fixture
def tab_env(env, monkeypatch):
    """`env.other` is a tab of `work` (fallback to `personal` from 90 % of the 5 hours) with no claude, no conversation
    and no terminal; `env.rows` is the usage log (work clear, personal clear)."""
    use_accounts(monkeypatch, accounts(work_fallback=WORK_LINE))
    env.tab_under_test = env.other
    env.claude_pid = None
    env.shell_children = []
    env.panes = []
    env.killed = []
    env.terminal_alive = False
    env.ended = []
    env.rows = [usage_row("work", five=20, seven=10), usage_row("personal", five=10, seven=10)]
    monkeypatch.setattr(unstarted, "is_unstarted_tab", REAL_IS_UNSTARTED_TAB)
    monkeypatch.setattr(unstarted, "has_no_claude", REAL_HAS_NO_CLAUDE)
    monkeypatch.setattr(hold_resume, "has_no_claude", REAL_HAS_NO_CLAUDE)
    monkeypatch.setattr(unstarted, "claude_pid_in_pane", lambda _sid: env.claude_pid)
    monkeypatch.setattr(unstarted, "tmux_pane_pids", lambda _sid: env.panes)
    monkeypatch.setattr(unstarted.psutil, "Process",
                        lambda _pid: SimpleNamespace(children=lambda: list(env.shell_children)))

    def _kill(session_id):
        env.killed.append(session_id)
        return env.terminal_alive
    monkeypatch.setattr(unstarted, "kill_tmux_session", _kill)


    async def _terminate(session):
        env.ended.append(session)
    monkeypatch.setattr(unstarted, "terminate_pty_session", _terminate)
    monkeypatch.setattr(unstarted, "read_all_rate_limits_tail", lambda: env.rows)
    monkeypatch.setattr(hold_mail, "read_all_rate_limits_tail", lambda: env.rows)
    monkeypatch.setattr(account_move, "save_sessions_meta", lambda: None)
    monkeypatch.setattr(input_ready, "launching", lambda _sid: False)
    monkeypatch.setattr(resolver, "_spawn_locks", {})
    return env


def _work_at_line(env) -> None:
    env.rows = [usage_row("work", five=WORK_LINE + 2, seven=10), usage_row("personal", five=10, seven=10)]


def _both_at_lines(env) -> None:
    env.rows = [usage_row("work", five=WORK_LINE + 2, seven=10), usage_row("personal", five=10, seven=95)]


def _settle(env) -> bool:
    return run(unstarted.settle_account_of_unstarted_tab(env.tab_under_test.id))


# --- what it writes ---

def test_an_unstarted_tab_whose_account_is_at_its_line_is_written_onto_the_fallback_and_its_terminal_is_ended(tab_env):
    tab = tab_env.tab_under_test
    tab_env.panes, tab_env.terminal_alive = [SHELL_PID], True
    _work_at_line(tab_env)
    assert _settle(tab_env) is True
    assert (tab.account_id, tab.fallback_from) == ("personal", "work")
    assert tab_env.killed == [tab.id]


def test_the_terminal_the_backend_held_for_the_tab_is_forgotten_and_ended(tab_env, monkeypatch):
    held = object()
    monkeypatch.setitem(unstarted.pty_sessions, tab_env.tab_under_test.id, held)
    _work_at_line(tab_env)
    assert _settle(tab_env) is True
    assert tab_env.tab_under_test.id not in unstarted.pty_sessions and tab_env.ended == [held]


def test_an_unstarted_tab_on_the_fallback_goes_back_to_its_own_account_once_that_is_clear(tab_env):
    tab = tab_env.tab_under_test
    tab.account_id, tab.fallback_from = "personal", "work"
    assert _settle(tab_env) is True
    assert (tab.account_id, tab.fallback_from) == ("work", None)


def test_a_tab_without_a_terminal_is_written_and_nothing_is_said_to_have_been_ended(tab_env, caplog):
    _work_at_line(tab_env)
    with caplog.at_level(logging.INFO):
        assert _settle(tab_env) is True
    assert "moved an unstarted tab" in caplog.text and "killed_tmux=0" in caplog.text


def test_what_the_tab_borrowed_or_was_asked_is_left_as_it_was(tab_env):
    tab = tab_env.tab_under_test
    tab.owes_carry_on, tab.pause_asked_at, tab.hold_asked_at, tab.fallback_copy = True, 123.0, 456.0, "/copy.jsonl"
    _work_at_line(tab_env)
    assert _settle(tab_env) is True
    assert (tab.owes_carry_on, tab.pause_asked_at, tab.hold_asked_at, tab.fallback_copy) == (True, 123.0, 456.0,
                                                                                            "/copy.jsonl")
    assert tab_env.sent == []                                    # nothing is said to a tab that has run nothing


# --- when it stays ---

def test_a_tab_no_account_is_clear_for_stays_and_its_terminal_is_left(tab_env, caplog):
    tab = tab_env.tab_under_test
    tab_env.panes, tab_env.terminal_alive = [SHELL_PID], True
    _both_at_lines(tab_env)
    with caplog.at_level(logging.INFO):
        assert _settle(tab_env) is False
        assert _settle(tab_env) is False
    assert (tab.account_id, tab.fallback_from, tab_env.killed) == ("work", None, [])
    assert caplog.text.count("an unstarted tab stays") == 1       # said once while it stays


def test_a_tab_on_an_account_that_is_clear_stays(tab_env):
    assert _settle(tab_env) is False and tab_env.tab_under_test.account_id == "work" and tab_env.killed == []


def test_a_pinned_tab_on_its_own_account_stays_though_it_is_at_its_line(tab_env):
    tab_env.tab_under_test.account_pinned = True
    _work_at_line(tab_env)
    assert _settle(tab_env) is False and tab_env.tab_under_test.account_id == "work"


def test_a_pinned_tab_on_the_fallback_goes_home_whatever_the_usage_of_its_own_account(tab_env):
    tab = tab_env.tab_under_test
    tab.account_pinned = True
    tab.account_id, tab.fallback_from = "personal", "work"
    _work_at_line(tab_env)
    assert _settle(tab_env) is True
    assert (tab.account_id, tab.fallback_from) == ("work", None)


# --- what keeps it from writing ---

def _sleeping(env, _monkeypatch):
    env.tab_under_test.sleep = SleepMark(claude_sid="c1", record="/record.jsonl", slept_at=1)


def _claude_runs(env, _monkeypatch):
    env.claude_pid = 777


def _command_runs_in_the_shell(env, _monkeypatch):
    env.panes, env.shell_children = [SHELL_PID], [object()]


def _launch_starting(_env, monkeypatch):
    monkeypatch.setattr(input_ready, "launching", lambda _sid: True)


def _launch_not_ready(_env, monkeypatch):
    monkeypatch.setattr(input_ready, "is_ready", lambda _sid: False)


def _launch_being_decided(_env, monkeypatch):
    monkeypatch.setattr(pane_order, "is_deciding_launch", lambda _sid: True)


def _forked(env, _monkeypatch):
    env.tab_under_test.resume_session_id = "forked-from"


def _bindings_name_a_conversation(_env, monkeypatch):
    monkeypatch.setattr(resolver, "last_resumable_claude_sid", lambda _sid: "old-sid")
    monkeypatch.setattr(resolver._config, "CLAUDE_PATH", "/bin/claude")


@pytest.mark.parametrize("arrange", [_sleeping, _claude_runs, _command_runs_in_the_shell, _launch_starting,
                                     _launch_not_ready, _launch_being_decided, _forked,
                                     _bindings_name_a_conversation])
def test_a_tab_that_runs_or_starts_something_or_holds_a_conversation_is_not_written(tab_env, monkeypatch, arrange):
    tab = tab_env.tab_under_test
    arrange(tab_env, monkeypatch)
    _work_at_line(tab_env)
    assert _settle(tab_env) is False
    assert (tab.account_id, tab.fallback_from, tab_env.killed) == ("work", None, [])


def test_a_tab_another_move_holds_is_not_written(tab_env):
    _work_at_line(tab_env)
    with claimed(tab_env.tab_under_test.id):
        assert _settle(tab_env) is False
    assert tab_env.tab_under_test.account_id == "work"


def test_a_shell_that_cannot_be_read_counts_as_running_a_command(tab_env, monkeypatch):
    def _unreadable(_pid):
        raise unstarted.psutil.AccessDenied(_pid)
    monkeypatch.setattr(unstarted.psutil, "Process", _unreadable)
    tab_env.panes = [SHELL_PID]
    assert unstarted.is_unstarted_tab(tab_env.tab_under_test.id) is False


def test_a_shell_that_has_just_ended_is_no_command(tab_env, monkeypatch):
    def _gone(_pid):
        raise unstarted.psutil.NoSuchProcess(_pid)
    monkeypatch.setattr(unstarted.psutil, "Process", _gone)
    tab_env.panes = [SHELL_PID]
    assert unstarted.is_unstarted_tab(tab_env.tab_under_test.id) is True


# --- the lock it works under ---

def test_the_settle_of_the_patrol_waits_for_a_start_that_holds_the_spawn_lock(tab_env):
    tab = tab_env.tab_under_test
    _work_at_line(tab_env)

    async def scenario() -> tuple[bool, str]:
        async with resolver.spawn_lock(tab.id):
            patrol = asyncio.create_task(unstarted.settle_account_of_unstarted_tab(tab.id))
            await asyncio.sleep(0.05)
            waiting, before = not patrol.done(), tab.account_id
        await asyncio.wait_for(patrol, timeout=2)
        return waiting, before

    assert run(scenario()) == (True, "work")
    assert (tab.account_id, tab.fallback_from) == ("personal", "work")


def test_the_settle_a_start_asks_for_does_not_take_the_spawn_lock_it_is_called_under(tab_env):
    tab = tab_env.tab_under_test
    _work_at_line(tab_env)

    async def scenario() -> None:
        async with resolver.spawn_lock(tab.id):
            await asyncio.wait_for(unstarted.settle_before_spawn(tab.id), timeout=2)

    run(scenario())
    assert (tab.account_id, tab.fallback_from) == ("personal", "work")


def test_a_start_whose_tab_is_claimed_goes_on_without_settling(tab_env):
    _work_at_line(tab_env)
    with claimed(tab_env.tab_under_test.id):
        run(unstarted.settle_before_spawn(tab_env.tab_under_test.id))
    assert tab_env.tab_under_test.account_id == "work"


# --- messages to it wait while no account is clear ---

def test_a_message_to_an_unstarted_tab_waits_while_no_account_is_clear_for_it(tab_env):
    _both_at_lines(tab_env)
    assert hold_mail.must_keep(tab_env.tab_under_test.id) is True


def test_a_message_to_an_unstarted_tab_goes_in_when_an_account_is_clear_for_it(tab_env):
    _work_at_line(tab_env)
    assert hold_mail.must_keep(tab_env.tab_under_test.id) is False


def test_a_message_to_a_tab_whose_claude_runs_is_never_kept(tab_env):
    _both_at_lines(tab_env)
    tab_env.claude_pid = 777
    assert hold_mail.must_keep(tab_env.tab_under_test.id) is False


def test_the_kept_messages_of_an_unstarted_tab_are_handed_over_once_an_account_is_clear_for_it(tab_env):
    tab = tab_env.tab_under_test
    tab.kept_messages = ["hello"]
    _both_at_lines(tab_env)
    assert run(hold_resume.hand_over_kept(tab_env.rows, read_rules(), 0.0)) == []
    assert tab.kept_messages == ["hello"] and tab_env.sent == []
    _work_at_line(tab_env)
    assert run(hold_resume.hand_over_kept(tab_env.rows, read_rules(), 0.0)) == [tab.id]
    assert tab.kept_messages == [] and tab_env.sent == [(tab.id, "hello")]
