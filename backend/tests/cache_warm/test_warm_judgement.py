"""The warm's judgement (`cache_warm/warm_judgement.py`): one case per row of the table in
`docs/reference/cache-warm.md`, each changing one fact of a tab that is warmed."""
from __future__ import annotations

import dataclasses

import pytest

from backend.account_fallback.fallback_settings import WEEKDAYS, FallbackRule
from backend.account_hold.hold_settings import HoldRule
from backend.cache_warm import warm_judgement as j
from backend.cache_warm.warm_settings import WarmConfig
from backend.sleep import sleep_judgement as sleep
from backend.sleep.record_facts import ErrorStop, LimitStop, RecordFacts

CONFIG = WarmConfig(minutes=55, times=4, min_context_pct=10)
CLEAN = RecordFacts(last_turn_clean=True)
READY = j.WarmFacts(config=CONFIG, sleep_minutes=60, answered_since_wake=True, record=CLEAN, warms=0,
                    cache_age_minutes=56, context_pct=25, working_line_pct=40, account_clear=True, input_box="")
STOP = LimitStop(uuid="u", at=0.0)


def test_a_quiet_tab_whose_cache_is_old_enough_is_warmed():
    assert j.is_due(READY) and j.reasons(READY) == ()


@pytest.mark.parametrize("age, due", [(54.9, False), (55, True), (59.9, True)])
def test_the_warm_is_due_from_minutes_on(age, due):
    assert j.is_due(dataclasses.replace(READY, cache_age_minutes=age)) is due


@pytest.mark.parametrize("change, reason", [
    ({"cache_age_minutes": 60}, j.CACHE_GONE),                                # the cache is gone: a warm would rewrite it
    ({"cache_age_minutes": None}, j.CACHE_GONE),                              # the conversation never called the API
    ({"answered_since_wake": False}, j.NOT_ANSWERED_SINCE_WAKE),              # woken and nothing answered yet
    ({"context_pct": 40}, j.OVER_WORKING_LINE),                               # the rollover's
    ({"context_pct": 9.9}, j.SMALL_CONTEXT),                                  # a conversation that is cheap to rewrite
    ({"context_pct": None}, j.SMALL_CONTEXT),
    ({"warms": 4}, j.SPENT),
    ({"record": dataclasses.replace(CLEAN, warm_broken=True)}, j.BROKEN),
    ({"record": dataclasses.replace(CLEAN, warm_stopped=True)}, j.STOPPED),   # a warm's turn a limit or an error ended
    ({"asleep": True}, j.ASLEEP),                                             # asleep, being put to sleep, no claude
    ({"short_of_memory": True}, j.SHORT_OF_MEMORY),
    ({"sleep_minutes": 56}, j.SLEEPS_FIRST),                                  # under the warm's minutes and two looks
    ({"close_asks": 1}, j.CLOSE_ASKED),                                       # closing, lapsed asks too
    ({"break_reasons": (sleep.ACCOUNT_PENDING,)}, sleep.ACCOUNT_PENDING),     # an account's ask or debt
    ({"account_clear": False}, j.ACCOUNT_NOT_CLEAR),
    ({"pinned": True}, j.PINNED),
    ({"moved": True}, j.MOVED),                                               # on the fallback: let it cool and return
    ({"record": dataclasses.replace(CLEAN, limit_stop=STOP)}, j.LIMIT_STOP),
    ({"record": dataclasses.replace(CLEAN, continuation_owed=STOP)}, j.LIMIT_STOP),
    ({"record": RecordFacts(last_turn_clean=False)}, j.TURN_NOT_CLEAN),       # interrupted, cut by an error, max tokens
    ({"record": dataclasses.replace(CLEAN, error_stop=ErrorStop("u", 0.0, "e", "c", "w"))}, j.TURN_NOT_CLEAN),
    ({"is_child": True}, j.CHILD),
    ({"is_ask_tab": True}, j.ASK_TAB),
    ({"break_reasons": (sleep.PROCESSES_RUNNING,)}, sleep.PROCESSES_RUNNING), # not at a break: background command
    ({"break_reasons": (sleep.WAKEUP_SCHEDULED,)}, sleep.WAKEUP_SCHEDULED),
    ({"break_reasons": (sleep.CRON_SCHEDULED,)}, sleep.CRON_SCHEDULED),
    ({"break_reasons": (sleep.AWAITING_TOOL_RESULT,)}, sleep.AWAITING_TOOL_RESULT),
    ({"break_reasons": (sleep.VOICE_CALL,)}, sleep.VOICE_CALL),
    ({"break_reasons": (sleep.PERMISSION_OPEN,)}, sleep.PERMISSION_OPEN),     # a warm would answer the window
    ({"break_reasons": (sleep.TURN_OPEN,)}, sleep.TURN_OPEN),
    ({"break_reasons": (sleep.STARTING,)}, sleep.STARTING),
    ({"voice_open": True}, j.VOICE_OPEN),                                     # the answer would be read out
    ({"input_box": "half a sentence"}, j.TYPING),                             # typing would wipe the operator's words
    ({"input_box": None}, j.TYPING),                                          # the input box could not be read
    ({"mail_waiting": True}, j.MAIL_WAITING),                                 # kept messages, a held launch, an answer
    ({"minutes_since_typed": 3}, j.TYPED_RECENTLY),                           # typed, not in the record yet
])
def test_each_thing_that_holds_a_warm_back_is_named(change, reason):
    assert j.reasons(dataclasses.replace(READY, **change)) == (reason,)


def test_an_agent_that_does_not_sleep_is_warmed():
    assert j.reasons(dataclasses.replace(READY, sleep_minutes=None)) == ()


def test_the_operator_s_draft_on_the_screen_does_not_hold_a_warm_back():
    """A draft in the screen's input box never reaches the terminal: the terminal's box is what is read."""
    assert j.reasons(dataclasses.replace(READY, input_box="  ")) == ()


def test_a_warm_typed_long_enough_ago_that_never_reached_the_record_does_not_hold_the_next_back():
    assert j.reasons(dataclasses.replace(READY, minutes_since_typed=55, warms=1)) == ()


def test_the_reasons_that_end_the_warms_of_the_spell():
    assert j.ENDING == {j.CACHE_GONE, j.SPENT, j.STOPPED, j.BROKEN}


# --- whether the account is clear ----------------------------------------------------------------------------------

NOW = 1_800_000_000.0


def _row(five, seven, account="personal"):
    return {"timestamp": NOW - 5, "account_id": account, "five_hour_pct": five, "five_hour_resets_at": NOW + 3600,
            "seven_day_pct": seven, "seven_day_resets_at": NOW + 86400}


@pytest.mark.parametrize("rows, hold, fallback, clear", [
    ([_row(10, 20)], None, None, True),
    ([], None, None, False),                                                       # nothing known of the account
    ([_row(100, 20)], None, None, False),                                          # the 5 hours are spent
    ([_row(10, 100)], None, None, False),                                          # the 7 days are spent
    ([_row(10, 96)], HoldRule(account="personal", seven_day_at_pct={day: 95 for day in WEEKDAYS}), None,
     False),                                                                       # at the hold line
    ([_row(90, 20)], None, FallbackRule(from_account="personal", to_account="w", at_pct=95, ahead_pct=10), False),
    ([_row(80, 20)], None, FallbackRule(from_account="personal", to_account="w", at_pct=95, ahead_pct=10), True),
])
def test_an_account_is_clear_under_100_and_under_its_lines_and_margin(rows, hold, fallback, clear):
    assert j.account_is_clear(rows, "personal", hold, fallback, NOW) is clear
