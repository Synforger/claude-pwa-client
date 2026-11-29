"""Whether a quiet tab is warmed now. Pure: it takes the facts the sensors read (`warm_sensors.py`) and answers with
the reasons it is not; it reads no file, no process and no state.

A tab is warmed when its cache is old enough but not gone (`minutes` ≤ age < `CACHE_LIFETIME_MINUTES`), it has warms
left in this quiet spell, it is at a break as the sleep reads one, and nothing in `reasons` holds it back. Each reason
is returned, so the log can say why a tab that was due got no warm. The cases, and why each holds a warm back, are the
table of `docs/reference/cache-warm.md`.

Used by the warm patrol (`warm_patrol.py`), once on its look and once more just before it types.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

from backend.account_fallback.fallback_judgement import home_is_near
from backend.account_fallback.fallback_settings import FallbackRule
from backend.account_hold.hold_judgement import is_over_line
from backend.account_hold.hold_settings import HoldRule
from backend.cache_warm.warm_settings import CACHE_LIFETIME_MINUTES, SLEEP_MARGIN_MINUTES, WarmConfig
from backend.sleep.record_facts import RecordFacts
from backend.usage.limit_state import limit_state

# The reasons a due tab is not warmed (= logged as they are).
CHILD = "child"
ASK_TAB = "ask_tab"
SLEEPS_FIRST = "sleeps_first"
ASLEEP = "asleep"
NOT_ANSWERED_SINCE_WAKE = "not_answered_since_wake"
CLOSE_ASKED = "close_asked"
CACHE_GONE = "cache_gone"
SPENT = "spent"
STOPPED = "warm_stopped"
BROKEN = "warm_broken"
SMALL_CONTEXT = "small_context"
OVER_WORKING_LINE = "over_working_line"
ACCOUNT_NOT_CLEAR = "account_not_clear"
PINNED = "pinned"
MOVED = "moved"
LIMIT_STOP = "limit_stop"
TURN_NOT_CLEAN = "turn_not_clean"
SHORT_OF_MEMORY = "short_of_memory"
VOICE_OPEN = "voice_open"
TYPING = "typing"
MAIL_WAITING = "mail_waiting"
TYPED_RECENTLY = "typed_recently"
# The reasons that end the warms of this quiet spell (= logged once as spent, not as "not sent" on every look).
ENDING = frozenset({CACHE_GONE, SPENT, STOPPED, BROKEN})
# A usage figure from which an account takes no more (= a window at 100% stops every answer).
FULL_PCT = 100


@dataclass(frozen=True)
class WarmFacts:
    """What was read about one tab for its warm.

    break_reasons:  what keeps the tab from a break, as the sleep judges it after no quiet minutes
                    (`sleep_judgement.judge`), all read
    answered_since_wake: it answered something since its claude last started or woke (None = not known)
    close_asks:     how many times the rollover asked the conversation to close (lapsed asks too)
    warms:          the warms of this quiet spell, those typed that the record does not show yet included
    cache_age_minutes: minutes since the conversation last called the API (None = never)
    minutes_since_typed: minutes since the patrol last typed a warm the record does not show yet (None = none)
    input_box:      the words in claude's input box (None = it could not be read)
    """
    config: WarmConfig
    is_child: bool = False
    is_ask_tab: bool = False
    sleep_minutes: int | None = None
    asleep: bool = False
    break_reasons: tuple[str, ...] = ()
    answered_since_wake: bool | None = None
    close_asks: int = 0
    record: RecordFacts | None = None
    warms: int = 0
    cache_age_minutes: float | None = None
    minutes_since_typed: float | None = None
    context_pct: float | None = None
    working_line_pct: float | None = None
    account_clear: bool = False
    pinned: bool = False
    moved: bool = False
    short_of_memory: bool = False
    voice_open: bool = False
    input_box: str | None = ""
    mail_waiting: bool = False


def is_due(facts: WarmFacts) -> bool:
    """Whether the cache is old enough for a warm (= the log names why a due tab got none)."""
    return facts.cache_age_minutes is not None and facts.cache_age_minutes >= facts.config.minutes


def reasons(facts: WarmFacts) -> tuple[str, ...]:
    """Every reason the tab is not warmed now, besides its cache being too young (`is_due`). Empty = warm it."""
    found: list[str] = []
    record = facts.record or RecordFacts()
    checks = (
        (facts.is_child, CHILD),
        (facts.is_ask_tab, ASK_TAB),
        (facts.sleep_minutes is not None and facts.config.minutes > facts.sleep_minutes - SLEEP_MARGIN_MINUTES,
         SLEEPS_FIRST),
        (facts.asleep, ASLEEP),
        (facts.answered_since_wake is False, NOT_ANSWERED_SINCE_WAKE),
        (facts.close_asks > 0, CLOSE_ASKED),
        (facts.cache_age_minutes is None or facts.cache_age_minutes >= CACHE_LIFETIME_MINUTES, CACHE_GONE),
        (facts.warms >= facts.config.times, SPENT),
        (record.warm_stopped, STOPPED),
        (record.warm_broken, BROKEN),
        (facts.context_pct is None or facts.context_pct < facts.config.min_context_pct, SMALL_CONTEXT),
        (facts.context_pct is not None and facts.working_line_pct is not None
         and facts.context_pct >= facts.working_line_pct, OVER_WORKING_LINE),
        (not facts.account_clear, ACCOUNT_NOT_CLEAR),
        (facts.pinned, PINNED),
        (facts.moved, MOVED),
        (record.limit_stop is not None or record.continuation_owed is not None, LIMIT_STOP),
        (not record.last_turn_clean or record.error_stop is not None, TURN_NOT_CLEAN),
        (facts.short_of_memory, SHORT_OF_MEMORY),
        (facts.voice_open, VOICE_OPEN),
        (facts.input_box is None or facts.input_box.strip() != "", TYPING),
        (facts.mail_waiting, MAIL_WAITING),
        (facts.minutes_since_typed is not None and facts.minutes_since_typed < facts.config.minutes, TYPED_RECENTLY),
    )
    found.extend(reason for held, reason in checks if held)
    found.extend(facts.break_reasons)
    return tuple(found)


def account_is_clear(rows: Iterable[dict], account: str, hold_rule: HoldRule | None,
                     fallback_rule: FallbackRule | None, now: float) -> bool:
    """Whether a tab may spend on `account` for a warm: the usage log has a figure of the account, both windows are
    under 100%, and it is under the account's lines (`hold_rule`, and `fallback_rule` with its margin ahead of the
    line). An account the log says nothing about is not clear."""
    rows = list(rows)
    state = limit_state(rows, account, FULL_PCT, now, seven_day_line_pct=FULL_PCT)
    if state is None or state.at_limit:
        return False
    if is_over_line(rows, hold_rule, now) is not False:
        return False
    return fallback_rule is None or home_is_near(rows, fallback_rule, now) is False
