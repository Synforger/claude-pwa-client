"""Tests of the rollover watch for a tab asked to close that the operator typed to afterwards (= its count of asks is
back to 0 while the ask waits in its queue): it still holds up the asks to other tabs while in its turn, and as the one
tab held for it may itself be asked again and told of its background commands. Uses the fake tabs of test_rollover."""
from __future__ import annotations

from pathlib import Path

import backend.rollover.rollover as watch
from backend.sleep.sleep_judgement import STALL_MINUTES
from backend.tests.rollover.test_rollover import R94, Tabs, _asked_long_ago, _asked_once, _queued, _write, tabs  # noqa: F401


def _asked_then_typed_to(tabs: Tabs) -> Path:
    """11-30 04:33: ses_first was asked in its turn, and the operator typed to it twice after the ask (= the count is 0)."""
    tabs.add("ses_first", pct=50, idle_minutes=58)
    tabs.add("ses_second", pct=50, idle_minutes=52)
    assert tabs.tick() == "ses_first"
    record = _write(tabs.records["ses_first"], _queued(tabs.sent[0][1]), _queued("go on"), _queued("fine"))
    assert watch.close_requests(record) == 0
    return record


def test_a_tab_typed_to_after_its_ask_holds_the_next_ask_while_in_its_turn(tabs):
    _asked_then_typed_to(tabs)
    tabs.busy["ses_first"] = True
    assert tabs.tick() is None
    assert [sid for sid, _ in tabs.asks()] == ["ses_first"]


def test_a_tab_typed_to_after_its_ask_and_out_of_its_turn_holds_nothing(tabs):
    _asked_then_typed_to(tabs)
    assert tabs.tick() == "ses_second"


def test_a_tab_typed_to_after_its_ask_holds_nothing_past_the_stall_minutes(tabs):
    record = _asked_then_typed_to(tabs)
    tabs.busy["ses_first"] = True
    _asked_long_ago(record, STALL_MINUTES * 60 + 1)
    assert tabs.tick() == "ses_second"


def test_the_one_tab_held_for_is_asked_again_after_the_gap_and_told_of_its_shells(tabs):
    record = _asked_then_typed_to(tabs)
    tabs.busy["ses_first"] = True
    tabs.shells["ses_first"] = [R94]
    _asked_long_ago(record, watch.REASK_AFTER_SECS + 1)
    assert tabs.tick() is None                                   # held for its shell, and the second tab still waits
    assert [sid for sid, _ in tabs.notices()] == ["ses_first"]
    tabs.shells["ses_first"] = []
    assert tabs.tick() == "ses_first"
    assert [sid for sid, _ in tabs.asks()] == ["ses_first", "ses_first"]


def test_two_tabs_held_for_ask_no_one(tabs):
    record = _asked_then_typed_to(tabs)
    tabs.busy["ses_first"] = True
    _asked_long_ago(record, watch.REASK_AFTER_SECS + 1)
    _asked_once(tabs, "ses_third", quiet=1, pct=70)
    tabs.busy["ses_third"] = True
    assert tabs.tick() is None
    assert [sid for sid, _ in tabs.asks()] == ["ses_first"]


def test_an_asked_tab_with_an_old_record_holds_the_others_within_the_stall_minutes_of_the_ask(tabs):
    tabs.add("ses_first", pct=50, idle_minutes=58)
    tabs.add("ses_second", pct=50, idle_minutes=52)
    assert tabs.tick() == "ses_first"
    _write(tabs.records["ses_first"], _queued(tabs.sent[0][1]))
    tabs.busy["ses_first"] = True
    tabs.quiet_for("ses_first", STALL_MINUTES + 5)               # in a turn whose record has not moved (= a hung tool)
    assert tabs.tick() is None
    _asked_long_ago(tabs.records["ses_first"], STALL_MINUTES * 60 + 1)
    assert tabs.tick() == "ses_second"


def test_a_tab_asked_again_and_again_holds_the_others_for_the_stall_minutes_of_its_first_ask(tabs):
    record = _asked_then_typed_to(tabs)
    tabs.busy["ses_first"] = True
    gap = watch.REASK_AFTER_SECS + 1
    for _ in range(int(STALL_MINUTES * 60 // gap)):           # the hold began less than STALL_MINUTES ago
        _asked_long_ago(record, gap)
        assert tabs.tick() == "ses_first"
        _write(record, _queued(tabs.sent[-1][1]), _queued("one more thing"))
    _asked_long_ago(record, gap)                                # past STALL_MINUTES since the first ask
    assert tabs.tick() == "ses_second"


def test_a_tab_past_its_line_that_waits_behind_a_close_is_logged_once(tabs, caplog):
    _asked_then_typed_to(tabs)
    tabs.busy["ses_first"] = True
    caplog.set_level("INFO", logger=watch.logger.name)
    assert tabs.tick() is None and tabs.tick() is None
    queued = [r.getMessage() for r in caplog.records if r.getMessage().startswith("rollover: queued")]
    assert queued == ["rollover: queued session=ses_second context_pct=50 behind=ses_first"]
