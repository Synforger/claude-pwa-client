"""A tab with no claude is one of two kinds, told apart by the command that reopens its conversation
(`session_resolver.resume_command_for`): one with no conversation to reopen (`is_unstarted_tab`, even when a record that
cannot be reopened is left) and one with a conversation (`is_shell_with_conversation`). Both are tabs a message would
start a claude in (`has_no_claude`), so the hold treats them as it treats a sleeping tab: a message waits while no account
is clear, kept messages and the message to carry on go once one is, and the tab may run on the account that is clear.

The terminal and its processes are replaced as in `test_settle_unstarted_tab.py`, whose fixture this file uses.
"""
from __future__ import annotations

import logging
import time

import pytest

import backend.account_hold.hold_mail as hold_mail
import backend.account_hold.hold_resume as hold_resume
import backend.account_hold.new_conversation_account as unstarted
import backend.terminal.input_ready as input_ready
import backend.terminal.pane_order as pane_order
from backend._common.state import SleepMark
from backend.account_fallback.fallback_sensors import TabBreak
from backend.account_hold.hold_settings import read_rules
from backend.tests.account_hold.conftest import usage_row
from backend.tests.account_hold.test_settle_unstarted_tab import SHELL_PID, tab_env  # noqa: F401  (= the fixture)
from backend.terminal.receipt import Stage
from backend.tests.async_run import run, run_and_settle

REOPEN_COMMAND = "main --resume OLD"


def _holds_a_conversation(monkeypatch) -> None:
    monkeypatch.setattr(unstarted, "resume_command_for", lambda _sid: REOPEN_COMMAND)


def _work_at_line(env) -> None:
    env.rows = [usage_row("work", five=92, seven=10), usage_row("personal", five=10, seven=10)]


def _both_at_lines(env) -> None:
    env.rows = [usage_row("work", five=92, seven=10), usage_row("personal", five=10, seven=95)]


# --- the boundary of the conversation is one ---

def test_the_command_that_reopens_the_conversation_tells_the_two_kinds_apart(tab_env, monkeypatch):
    sid = tab_env.tab_under_test.id
    assert (unstarted.is_unstarted_tab(sid), unstarted.is_shell_with_conversation(sid)) == (True, False)
    _holds_a_conversation(monkeypatch)
    assert (unstarted.is_unstarted_tab(sid), unstarted.is_shell_with_conversation(sid)) == (False, True)
    assert unstarted.has_no_claude(sid) is True


def test_a_record_that_cannot_be_reopened_is_on_the_side_with_no_conversation(tab_env, monkeypatch):
    sid = tab_env.tab_under_test.id
    monkeypatch.setattr(unstarted, "holds_no_conversation", lambda _sid, _meta: False)       # a record is left
    assert unstarted.is_unstarted_tab(sid) is True and unstarted.is_shell_with_conversation(sid) is False
    assert unstarted.has_no_conversation_to_resume(sid) is False         # what the lists show still sees the record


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


@pytest.mark.parametrize("arrange", [_sleeping, _claude_runs, _command_runs_in_the_shell, _launch_starting,
                                     _launch_not_ready, _launch_being_decided])
def test_a_tab_that_sleeps_or_runs_or_starts_something_is_not_a_tab_with_no_claude(tab_env, monkeypatch, arrange):
    _holds_a_conversation(monkeypatch)
    arrange(tab_env, monkeypatch)
    sid = tab_env.tab_under_test.id
    assert unstarted.is_shell_with_conversation(sid) is False and unstarted.has_no_claude(sid) is False


# --- messages to it wait like those to a sleeping tab ---

def test_a_message_to_a_tab_with_a_conversation_and_no_claude_waits_while_no_account_is_clear_for_it(tab_env, monkeypatch):
    _holds_a_conversation(monkeypatch)
    sid = tab_env.tab_under_test.id
    _both_at_lines(tab_env)
    assert hold_mail.must_keep(sid) is True
    _work_at_line(tab_env)                                                # it is reopened on personal
    assert hold_mail.must_keep(sid) is False


def test_a_message_to_a_tab_whose_claude_runs_is_never_kept(tab_env, monkeypatch):
    _holds_a_conversation(monkeypatch)
    _both_at_lines(tab_env)
    tab_env.claude_pid = 777
    assert hold_mail.must_keep(tab_env.tab_under_test.id) is False


def test_the_log_of_a_kept_message_says_which_kind_of_tab_it_waits_for(tab_env, caplog):
    tab = tab_env.tab_under_test
    with caplog.at_level(logging.INFO):
        hold_mail.keep(tab.id, "hello", None, hold_mail.tab_kind(tab.id))
        tab.sleep = SleepMark(claude_sid="c1", record="/record.jsonl", slept_at=1)
        hold_mail.keep(tab.id, "again", None, hold_mail.tab_kind(tab.id))
    kept = [line for line in caplog.text.splitlines() if "account hold: kept a message" in line]
    assert "for a tab with no claude" in kept[0] and "for a sleeping tab" in kept[1]
    tab.sleep = None
    tab_env.unstarted.clear()
    assert hold_mail.tab_kind(tab.id) == "an awake tab"


def test_the_kept_messages_stay_when_the_tab_does_not_take_them_and_go_in_order_when_it_does(tab_env, monkeypatch):
    _holds_a_conversation(monkeypatch)
    tab = tab_env.tab_under_test
    tab.kept_messages = ["first", "second"]
    _work_at_line(tab_env)
    tab_env.deliver = False                                  # the opening was refused: it was not moved, or not started
    assert run(hold_resume.hand_over_kept()) == []
    assert tab.kept_messages == ["first", "second"]
    tab_env.deliver = True
    assert run(hold_resume.hand_over_kept()) == [tab.id]
    assert [text for _sid, text in tab_env.sent[-2:]] == ["first", "second"] and tab.kept_messages == []


def test_the_kept_messages_are_not_handed_over_while_no_account_is_clear(tab_env, monkeypatch):
    _holds_a_conversation(monkeypatch)
    tab = tab_env.tab_under_test
    tab.kept_messages = ["first"]
    _both_at_lines(tab_env)
    assert run(hold_resume.hand_over_kept()) == []
    assert tab.kept_messages == ["first"]


# --- it may run where an account is clear ---

@pytest.mark.parametrize("claude_runs, expected", [(False, "personal"), (True, None)])
def test_a_tab_with_no_claude_may_run_on_the_account_that_is_clear_though_its_own_is_at_its_line(
        tab_env, monkeypatch, claude_runs, expected):
    _holds_a_conversation(monkeypatch)
    tab = tab_env.tab_under_test
    _work_at_line(tab_env)
    tab_env.claude_pid = 777 if claude_runs else None
    assert hold_mail.account_to_run_on(tab, tab_env.rows, read_rules(), time.time()) == expected
    assert hold_mail.may_run(tab, tab_env.rows, read_rules(), time.time()) is (expected is not None)


def test_a_tab_with_no_claude_may_not_run_while_no_account_is_clear(tab_env, monkeypatch):
    _holds_a_conversation(monkeypatch)
    _both_at_lines(tab_env)
    assert hold_mail.may_run(tab_env.tab_under_test, tab_env.rows, read_rules(), time.time()) is False


def test_the_message_to_carry_on_is_sent_to_a_tab_with_no_claude_naming_the_account_it_is_opened_on(
        tab_env, monkeypatch):
    _holds_a_conversation(monkeypatch)
    tab = tab_env.tab_under_test
    tab.owes_carry_on = True
    _work_at_line(tab_env)
    monkeypatch.setattr(hold_resume, "read_tab_break", lambda _sid: TabBreak(None, ()))
    assert run(hold_resume.carry_on_owed(tab_env.rows, read_rules(), 0.0)) == [tab.id]
    assert len(tab_env.sent) == 1 and 'account="personal"' in tab_env.sent[0][1]
    assert tab.owes_carry_on is False


def test_the_message_to_carry_on_waits_for_a_tab_with_no_claude_while_no_account_is_clear(tab_env, monkeypatch):
    _holds_a_conversation(monkeypatch)
    tab = tab_env.tab_under_test
    tab.owes_carry_on = True
    _both_at_lines(tab_env)
    monkeypatch.setattr(hold_resume, "read_tab_break", lambda _sid: TabBreak(None, ()))
    assert run(hold_resume.carry_on_owed(tab_env.rows, read_rules(), 0.0)) == []
    assert tab_env.sent == [] and tab.owes_carry_on is True


def test_a_fact_of_the_clients_is_kept_for_a_tab_with_no_claude_while_no_account_is_clear_and_sent_when_one_is(
        tab_env, monkeypatch):
    _holds_a_conversation(monkeypatch)
    told = []

    async def send_to_tab(session_id, text, **_kwargs):
        told.append((session_id, text))
        return Stage.DELIVERED
    monkeypatch.setattr(hold_resume, "send_to_tab", send_to_tab)
    tab = tab_env.tab_under_test
    _both_at_lines(tab_env)
    assert run_and_settle(hold_mail.keep_and_deliver(tab.id, "a child stopped", None)) == {"ok": True, "kept": True}
    assert told == [] and tab.kept_messages == ["a child stopped"]
    _work_at_line(tab_env)
    assert run_and_settle(hold_mail.keep_and_deliver(tab.id, "another child stopped", None)) == {"ok": True, "queued": True}
    assert told == [(tab.id, "a child stopped"), (tab.id, "another child stopped")] and tab.kept_messages == []
