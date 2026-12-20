"""The account hold patrol: looks over the tabs on the rollover's interval and, while the usage of an account is at a
line (the 7 days at the line of the day, the 5 hours at `five_hour_at_pct`), stops the tabs that run on it (except the
ones the operator pinned to their own account) at a break. A tab the account fallback moved to the account is not
stopped while the account it belongs to is clear of its line: the fallback brings it back (see
`fallback_judgement.returns_over_target_line`), and it is stopped only when both accounts are at their lines. A tab on
an account with a fallback is stopped on it when that account is at its fallback line and the account the fallback
names is at its hold line (`hold_judgement.both_at_lines`: the fallback moves no tab onto an account at its line). A
stopped tab is put to sleep the way the sleep does it (`sleep/sleeper.py`: the same conversation reopens when the tab
is woken) and keeps the mark `held_at`. It stays stopped until the operator continues it, except a tab whose account has
a fallback: that one is continued on whichever of the two accounts is clear first (`hold_resume.py`); a day without a
line does not continue anything (see `docs/reference/account-hold.md`).

What is configured is in `hold_settings.py`, the judgement in `hold_judgement.py`; the break of a tab is read as the
account fallback reads it. A tab that keeps answering is asked once to come to a break (the mark is `hold_asked_at`);
when it does, the next look stops it. A message from another tab to a stopped tab waits while no account is clear for
the tab (`hold_mail.py`) and is handed over once one is; a tab woken all the same (by the operator, or a message while
an account is clear) loses the mark here.
"""
from __future__ import annotations

import asyncio
import logging
import time

from backend._common.state import SessionDef, save_sessions_meta, sessions_meta
from backend.account_fallback import fallback_settings
from backend.account_fallback.fallback_judgement import home_is_limited, pause_overdue, returns_over_target_line
from backend.account_fallback.fallback_sensors import TabBreak, read_tab_break
from backend.account_fallback.fallback_settings import display_name_of
from backend.account_hold.hold_envelope import stop_envelope
from backend.account_hold.hold_judgement import both_at_lines, is_over_line, should_ask_to_hold
from backend.account_hold.hold_resume import carry_on_owed, hand_over_kept, resume_on_home
from backend.account_hold.hold_settings import HoldRule, read_rules
from backend.account_hold.hold_tabs import account_of
from backend.accounts.account_kept import keeps_home
from backend.accounts.client_message import send_to_tab
from backend.accounts.tab_claim import claimed
from backend.rollover.rollover import TICK_SEC
from backend.sleep.sleeper import sleep_at_break
from backend.usage.usage import read_all_rate_limits_tail

logger = logging.getLogger(__name__)

# The reasons a tab that is over the line was last left awake for, so that the same reasons are logged once.
_last_blocked: dict[str, tuple[str, ...]] = {}
# The tabs whose request to come to a break has been waited on for too long, so that it is said once.
_gave_up_on: set[str] = set()


def _clear_ask(session_id: str, meta: SessionDef) -> None:
    """Forget that the tab was asked to come to a break."""
    _gave_up_on.discard(session_id)
    _last_blocked.pop(session_id, None)
    if meta.hold_asked_at is not None:
        meta.hold_asked_at = None
        save_sessions_meta()


def _release_if_woken(session_id: str, meta: SessionDef) -> None:
    """Take the marks off a stopped tab that is awake again (= the operator opened it, or a message woke it): it is
    not stopped any more, and what it does next is up to whoever woke it, so nothing is owed to it either."""
    if meta.held_at is None or meta.sleep is not None:
        return
    meta.held_at = None
    meta.owes_carry_on = False
    save_sessions_meta()
    logger.info("account hold: released session=%s account=%s woken=1", session_id, account_of(meta))


async def _ask(session_id: str, meta: SessionDef, account: str, tab_break: TabBreak, now: float, *, both: bool) -> None:
    """A tab that must be stopped but is not at a break: ask it once to come to one when it keeps answering, and say
    once that the request has gone unanswered for too long."""
    if meta.hold_asked_at is not None:
        if session_id not in _gave_up_on and pause_overdue(meta.hold_asked_at, now):
            _gave_up_on.add(session_id)
            logger.info("account hold: no break after asking to stop session=%s account=%s waited_sec=%d",
                        session_id, account, now - meta.hold_asked_at)
        return
    if meta.owes_carry_on or not should_ask_to_hold(blocked_by=tab_break.blocked_by,
                                                    stopped_by_limit=tab_break.stop is not None,
                                                    asked_at=meta.hold_asked_at):
        return                                   # one request per tab: one it was sent already brings it to a break
    meta.hold_asked_at = now
    save_sessions_meta()
    stage = await send_to_tab(session_id, stop_envelope(account, display_name_of(account), both=both))
    if not stage.counts_as_sent:
        _clear_ask(session_id, meta)                         # nothing was typed: the next look asks again
        return                                               # (a request that may have been typed counts as sent)
    meta.owes_carry_on = True
    save_sessions_meta()
    logger.info("account hold: asked to stop session=%s account=%s", session_id, account)


async def _hold(session_id: str, account: str, tab_break: TabBreak, now: float) -> bool:
    """Put the tab to sleep and mark it stopped. True when it slept; the tab that stays awake is looked at again."""
    reasons = await sleep_at_break(session_id, stopped_by_limit=tab_break.stop is not None)
    if reasons:
        logger.info("account hold: not now session=%s account=%s reasons=%s", session_id, account, ",".join(reasons))
        return False
    meta = sessions_meta.get(session_id)
    if meta is None:
        return False
    meta.held_at = now
    if tab_break.stop is not None or tab_break.owed is not None:
        meta.owes_carry_on = True                                        # a usage limit cut its work short
    _clear_ask(session_id, meta)
    save_sessions_meta()
    logger.info("account hold: held session=%s account=%s stopped_by_limit=%s", session_id, account,
                tab_break.stop is not None)
    return True


def _goes_back_instead(meta: SessionDef, account: str, rows: list[dict], now: float) -> bool:
    """Whether the tab, which runs on `account` over its line, is brought back by the account fallback instead of being
    stopped: it was moved here from an account of which the fallback says it is clear of its line."""
    home = meta.fallback_from
    if home is None or home == account:
        return False
    rule = fallback_settings.read_rules().get(home)
    return returns_over_target_line(current=account, home=home, rule=rule,
                                    limited=home_is_limited(rows, rule, now) if rule is not None else None,
                                    target_over_line=True)


def _both_at_lines(meta: SessionDef, account: str, rows: list[dict], rules: dict[str, HoldRule], now: float) -> bool:
    """Whether the tab, on its own `account`, is stopped there because that account is at its fallback line and the
    account the fallback names is at its hold line."""
    rule = fallback_settings.read_rules().get(account)
    if rule is None:
        return False
    # a tab the tier keeps on its account is moved by no fallback, so its own line stops it whatever the fallback's
    # account is doing
    fallback_over = True if keeps_home(meta) else is_over_line(rows, rules.get(rule.to_account), now)
    return both_at_lines(current=account, home=meta.fallback_from or account, rule=rule,
                         limited=home_is_limited(rows, rule, now), fallback_over=fallback_over)


async def _look(session_id: str, rows: list[dict], rules: dict[str, HoldRule], now: float) -> bool:
    """Look at one tab and stop it if it must. True when it was stopped."""
    meta = sessions_meta.get(session_id)
    if meta is None:
        return False
    _release_if_woken(session_id, meta)
    account = account_of(meta)
    both = account is not None and _both_at_lines(meta, account, rows, rules, now)
    over = True if both else is_over_line(rows, rules.get(account) if account else None, now)
    if over is not True or meta.account_pinned or meta.sleep is not None or _goes_back_instead(meta, account, rows, now):
        _clear_ask(session_id, meta)             # under the line, kept where it is, asleep, or brought back
        return False
    with claimed(session_id) as mine:
        if not mine:
            return False
        tab_break = await asyncio.to_thread(read_tab_break, session_id)
        if _last_blocked.get(session_id) != tab_break.blocked_by:
            _last_blocked[session_id] = tab_break.blocked_by
            if tab_break.blocked_by:
                logger.info("account hold: waits session=%s account=%s reasons=%s", session_id, account,
                            ",".join(tab_break.blocked_by))
        if tab_break.at_break:
            return await _hold(session_id, account, tab_break, now)
        await _ask(session_id, meta, account, tab_break, now,
                   both=both or fallback_settings.read_rules().get(meta.fallback_from or account) is not None)
        return False


async def tick() -> list[str]:
    """Look over every tab once, then resume the stopped tabs that have an account clear to carry on on, and hand over
    the messages kept for the tabs that may take them now. → the tabs that were stopped."""
    rules = read_rules()
    if not rules and not any(meta.held_at is not None or meta.hold_asked_at is not None or meta.kept_messages
                             or meta.owes_carry_on for meta in sessions_meta.values()):
        return []
    rows = await asyncio.to_thread(read_all_rate_limits_tail)
    now = time.time()
    stopped = [session_id for session_id in list(sessions_meta) if await _look(session_id, rows, rules, now)]
    await resume_on_home(rows, rules, now)
    await carry_on_owed(rows, rules, now)
    await hand_over_kept()
    return stopped


async def hold_loop(interval_sec: float = TICK_SEC) -> None:
    """Look over the tabs every `interval_sec` (= the rollover's interval)."""
    logger.info("hold_loop started (interval=%ds)", interval_sec)
    try:
        while True:
            await asyncio.sleep(interval_sec)
            try:
                await tick()
            except asyncio.CancelledError:
                raise
            except Exception:
                logger.exception("hold_loop iteration failed")
    except asyncio.CancelledError:
        logger.info("hold_loop cancelled")
        raise
