"""A conversation the door refused to start again (the operator talked to it while it closed) is taken back to its close
once it has answered: past the working line the ask comes at the first look after the turn that answered, whatever the
gap and the count of asks. The fakes are those of `test_rollover.py`.
"""
from __future__ import annotations

import pytest

from backend.rollover import rollover as watch
from backend.rollover.operator_waiting import OperatorWaiting
from backend.tests.rollover.test_rollover import (  # noqa: F401 (`_fresh_memory` is an autouse fixture)
    CLOSE, Tabs, _asked_long_ago, _fresh_memory, _queued, _write)

LINES = {"working": {"context_pct": 50}}


@pytest.fixture
def tabs(monkeypatch, tmp_path, isolated_state) -> Tabs:
    made = Tabs(monkeypatch, tmp_path, isolated_state)
    made.settings["ses_a"] = LINES
    return made


def _asked_and_refused(tabs: Tabs):
    """ses_a was asked to close, the operator spoke, and the door refused; the tab is still answering."""
    record = tabs.add("ses_a", pct=55, busy=True)
    assert tabs.tick() == "ses_a"
    _write(record, _queued(CLOSE), _queued("wait, look at this first"))
    watch.stop_holding(record)
    return record


def _answers(tabs: Tabs) -> None:
    """ses_a ends its turn with the answer."""
    _write(tabs.records["ses_a"], {"type": "assistant", "message": {
        "model": "claude-opus", "stop_reason": "end_turn", "content": [{"type": "text", "text": "here it is"}]}})
    tabs.busy["ses_a"] = False


def test_it_is_asked_again_at_the_first_look_after_it_answered_without_the_gap(tabs):
    _asked_and_refused(tabs)
    assert tabs.tick() is None                                  # still answering
    _answers(tabs)
    assert tabs.tick() == "ses_a"
    assert len(tabs.asks()) == 2


def test_one_refusal_waives_the_gap_once(tabs):
    record = _asked_and_refused(tabs)
    _answers(tabs)
    assert tabs.tick() == "ses_a"
    _write(record, _queued(CLOSE), _queued("and this"))
    assert tabs.tick() is None
    assert len(tabs.asks()) == 2


def test_an_ask_that_could_not_be_typed_is_tried_at_the_next_look(tabs, monkeypatch):
    _asked_and_refused(tabs)
    _answers(tabs)
    typed = watch.pty_send

    async def refusing(sid, payload, idempotency_key=None, **_):
        return {"ok": False}

    monkeypatch.setattr(watch, "pty_send", refusing)
    tabs.tick()
    monkeypatch.setattr(watch, "pty_send", typed)
    assert tabs.tick() == "ses_a"
    assert len(tabs.asks()) == 2


def test_an_ask_read_after_the_operator_s_words_in_the_same_turn_does_not_hold_the_next_one_back(tabs):
    """The count of asks is 1 when the turn ends: without the mark the next ask would wait for a stalled close."""
    record = tabs.add("ses_a", pct=55, busy=True)
    _write(record, _queued("look at this first"))
    assert tabs.tick() == "ses_a"
    _write(record, _queued(CLOSE))
    watch.stop_holding(record)
    _answers(tabs)
    assert tabs.tick() == "ses_a"
    assert len(tabs.asks()) == 2


def test_an_ask_typed_while_it_still_answers_leaves_the_one_after_the_turn(tabs):
    record = _asked_and_refused(tabs)
    _asked_long_ago(record, watch.REASK_AFTER_SECS + 1)
    assert tabs.tick() == "ses_a"                               # a long answer: asked as before
    _write(record, _queued(CLOSE))
    _answers(tabs)
    assert tabs.tick() == "ses_a"
    assert len(tabs.asks()) == 3


def test_a_turn_that_ended_without_an_answer_is_not_taken_for_one(tabs):
    _asked_and_refused(tabs)
    tabs.busy["ses_a"] = False                                  # e.g. an API error: no end of a turn in the record
    assert tabs.tick() is None


def test_it_is_not_asked_over_words_of_the_operator_that_wait(tabs, monkeypatch):
    _asked_and_refused(tabs)
    _answers(tabs)
    waiting = [OperatorWaiting([], 1, True)]
    monkeypatch.setattr(watch, "operator_waiting", lambda sid, conversation: waiting[0])
    assert tabs.tick() is None
    waiting[0] = OperatorWaiting([], 0, True)
    assert tabs.tick() == "ses_a"


def test_below_the_working_line_nothing_is_typed(tabs):
    record = tabs.add("ses_a", pct=42)
    watch.stop_holding(record)
    assert tabs.tick() is None and tabs.sent == []


def test_a_refused_tab_comes_before_a_quieter_one(tabs):
    _asked_and_refused(tabs)
    tabs.add("ses_b", pct=70, idle_minutes=20)
    _answers(tabs)
    assert tabs.tick() == "ses_a"


def test_the_mark_of_a_refusal_goes_with_its_record(tabs):
    record = _asked_and_refused(tabs)
    assert str(record) in watch._refused
    del tabs.records["ses_a"]
    tabs.tick()
    assert watch._refused == set()
