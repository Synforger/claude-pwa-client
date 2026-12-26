"""The notice ahead of the rollover's line: a conversation that reaches `working.notice_pct` is told once, and the ask
to close still comes at `working.context_pct`. The fakes are those of `test_rollover.py`.
"""
from __future__ import annotations

import re

import pytest

from backend.jsonl.jsonl_predicates import is_client_message
from backend.rollover import ahead_notice, held_notice
from backend.rollover.ahead_envelope import ahead_envelope
from backend.tests.rollover.test_rollover import (  # noqa: F401 (`_fresh_memory` is an autouse fixture)
    CLOSE, ROOT, START, Tabs, _fresh_memory, _queued, _typed, _write)

LINES = {"working": {"notice_pct": 40, "context_pct": 50}}


@pytest.fixture
def tabs(monkeypatch, tmp_path, isolated_state) -> Tabs:
    ahead_notice._told.clear()
    ahead_notice._deferred.clear()
    return Tabs(monkeypatch, tmp_path, isolated_state)


def _add(tabs: Tabs, pct: int, cfg: dict = LINES, **kwargs):
    tabs.settings["ses_a"] = cfg
    return tabs.add("ses_a", pct=pct, **kwargs)


@pytest.mark.parametrize("busy", [True, False])
def test_a_conversation_that_reaches_the_notice_line_is_told_once(tabs, caplog, busy):
    _add(tabs, pct=39, busy=busy)
    tabs.tick()
    assert tabs.sent == []
    tabs.pct["ses_a"] = 42
    with caplog.at_level("INFO", logger=ahead_notice.logger.name):
        assert tabs.tick() is None                              # nothing is asked to close
        tabs.tick()
    (sid, text), = tabs.sent
    assert sid == "ses_a" and is_client_message(text)
    assert '<session-rollover phase="notice" context_pct="42" line="50">' in text
    assert text.endswith("</session-rollover>")
    assert "rollover: noticed session=ses_a context_pct=42 line=50 ok=True" in caplog.text
    tabs.pct["ses_a"] = 50                                      # the ask to close comes as before
    assert tabs.tick() == "ses_a"
    assert len(tabs.notices()) == 1 and len(tabs.asks()) == 1


@pytest.mark.parametrize("pct, working", [
    (45, {"context_pct": 50}),                                  # no notice line
    (45, {"notice_pct": 40}),                                   # no line of the close to name
    (55, {"notice_pct": 50, "context_pct": 50}),                # at the line of the close
    (55, {"notice_pct": 60, "context_pct": 50}),                # above it
    (55, {"notice_pct": 40, "context_pct": 50}),                # past both: only the ask
])
def test_no_notice_without_a_line_below_the_close(tabs, pct, working):
    _add(tabs, pct=pct, cfg={"working": working})
    tabs.tick()
    assert tabs.notices() == []


def test_the_next_conversation_is_told_again_and_a_restart_does_not_tell_twice(tabs):
    record = _add(tabs, pct=42)
    _write(record, _queued(ahead_envelope(41, 50)))             # in the record, not in the backend's memory
    tabs.tick()
    assert tabs.sent == []
    tabs.records["ses_a"] = _write(tabs.tmp / "ses_a-next.jsonl", _typed(START))
    tabs.tick()
    assert len(tabs.notices()) == 1
    assert set(ahead_notice._told) == {str(tabs.records["ses_a"])}


def test_a_conversation_asked_already_is_not_told(tabs):
    record = _add(tabs, pct=42, busy=True)
    _write(record, _typed(CLOSE))
    tabs.tick()
    assert tabs.notices() == []


def test_the_notice_waits_as_the_notice_of_a_held_rollover_does(tabs, monkeypatch):
    _add(tabs, pct=42, busy=True)
    tabs.absent.add("ses_a")
    tabs.tick()
    tabs.absent.clear()
    blocking = {"ses_a": held_notice.LIMIT}
    monkeypatch.setattr(held_notice, "blocker", lambda sid, record: blocking.get(sid))
    tabs.tick()
    assert tabs.sent == []
    blocking.clear()
    tabs.tick()
    assert len(tabs.notices()) == 1


def test_the_screen_reads_the_notice_as_the_client_s():
    source = (ROOT / "frontend/src/features/chat/agentMessage.js").read_text()
    pattern = re.search(r"^const NOTICE = /(.*)/$", source, re.MULTILINE).group(1).replace(r"\/", "/")
    found = re.match(pattern, ahead_envelope(42, 50).split("\n", 1)[1])
    assert found and found.group(1) == "session-rollover"


def test_the_notice_asks_the_tab_to_close_itself_at_the_end_of_the_work_in_hand():
    words = ahead_envelope(42, 50)
    assert 'phase="notice" context_pct="42" line="50"' in words
    assert "close this session yourself" in words
    assert "If you are already at a stopping point and nothing is asked of you, close now." in words
    assert "At 50% the ask to close comes" in words and "one-word" not in words


def test_the_notice_leaves_the_call_to_close_to_the_tab():
    words = ahead_envelope(42, 50)
    assert "Whether to close now is yours to decide" in words
    assert "could the next session go on from the handover you write alone" in words
    assert "back-and-forth of fixes with the operator" in words and "needs this conversation's context" in words
    assert "close yourself once it could, without waiting for the operator's word" in words
    assert words.index("Whether to close") < words.index("At 50% the ask to close comes")
    assert "unless the operator is talking to you, stop without waiting for a stopping point" in words


def test_the_notice_tells_a_report_that_asks_nothing_from_a_hand_back_the_operator_answers():
    words = ahead_envelope(42, 50)
    handed_back = words.index("From the time you hand back something the operator asked to see or judge")
    report = words.index("also right after a progress report that asks the operator nothing")
    assert handed_back < words.index("it is not a stopping point, even when you also wait on a child tab") < report
    assert "close in that same turn (write the handover, `tabs rollover continue`) instead of ending it" in words
