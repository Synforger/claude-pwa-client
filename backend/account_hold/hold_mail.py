"""Whether a tab may run now, and the messages kept for a sleeping tab that may not, so that nothing the client or
another tab sends wakes a tab on an account at its line. `hold_resume.hand_over_kept` hands the kept messages over once
the tab may run, or is awake.

`clear_account_for` is the account a sleeping tab, or a tab with no claude, may run on: the one it wakes or is opened
again on (the fallback's wake-up move takes it there) and the one a stopped tab is continued on (`hold_resume.py`).
`may_run` is the same question for any tab, asleep, with no claude or awake, which the limit resume asks before it sends
its message.

Used by `routes/agent_messages.py`, `child_watch/watch_patrol.py` and `limit_resume/resume_patrol.py` (which import it
where they call it: this package imports the fallback, which sends its messages through the message route) and
`hold_resume.py`.
"""
from __future__ import annotations

import asyncio
import logging
import time

from backend._common.state import SessionDef, save_sessions_meta, sessions_meta
from backend.account_fallback import fallback_settings
from backend.account_fallback.fallback_judgement import home_is_limited, home_is_near
from backend.account_hold import kept_queue
from backend.account_hold.hold_judgement import carry_on_account, is_over_line, runs_where_it_is
from backend.account_hold.hold_settings import HoldRule, read_rules
from backend.account_hold.hold_tabs import account_of
from backend.accounts.account_kept import keeps_home
from backend.usage.usage import read_all_rate_limits_tail

logger = logging.getLogger(__name__)


def clear_account_for(meta: SessionDef, rows: list[dict], hold_rules: dict[str, HoldRule], now: float, *,
                      for_messages: bool) -> str | None:
    """The account a sleeping tab may run on now, None when there is none. A pinned tab on its own account runs there.
    For a tab
    whose account has a fallback, the account it belongs to or the one its fallback names, whichever is clear
    (`hold_judgement.carry_on_account`). For a tab whose account has none, its own account once that is clear of its
    hold line. A tab its tier keeps on the account it belongs to (`account_kept`) is offered that account alone, once
    it is clear of its hold line and of its fallback line."""
    current = account_of(meta)
    if current is None:
        return None
    home = meta.fallback_from or current
    if meta.account_pinned and current == home:
        return current
    rule = fallback_settings.read_rules().get(home)
    if keeps_home(meta):
        # the tier keeps the tab on its own account: it runs there, once that is clear of its hold line and of its
        # fallback line (which stops it there as it stops a tab both lines hold), and goes nowhere else
        under_line = rule is None or home_is_limited(rows, rule, now) is False
        clear = for_messages and under_line and is_over_line(rows, hold_rules.get(home), now) is False
        return home if clear else None
    if rule is None:
        clear = for_messages and is_over_line(rows, hold_rules.get(current), now) is False
        return current if clear else None
    return carry_on_account(current=current, home=home, rule=rule, limited=home_is_limited(rows, rule, now),
                            near=home_is_near(rows, rule, now),
                            current_over=is_over_line(rows, hold_rules.get(current), now),
                            fallback_over=is_over_line(rows, hold_rules.get(rule.to_account), now),
                            pinned=meta.account_pinned)


def account_to_run_on(meta: SessionDef, rows: list[dict], hold_rules: dict[str, HoldRule], now: float) -> str | None:
    """The account the tab runs on if it may run now, None when it may not. A sleeping tab, and a tab with no claude (it
    is started again), run on the account that is clear for them (`clear_account_for`: it is where they are opened); an
    awake one on the account it is on, when it may stay there (`hold_judgement.runs_where_it_is`). Blocking (the
    process table)."""
    from backend.account_hold.new_conversation_account import has_no_claude  # noqa: PLC0415 (= imports this module)
    if meta.sleep is not None or has_no_claude(meta.id):
        return clear_account_for(meta, rows, hold_rules, now, for_messages=True)
    current = account_of(meta)
    if current is None:
        return None
    home = meta.fallback_from or current
    rule = fallback_settings.read_rules().get(home)
    runs = runs_where_it_is(current=current, home=home, rule=rule,
                            limited=home_is_limited(rows, rule, now) if rule is not None else None,
                            current_over=is_over_line(rows, hold_rules.get(current), now),
                            pinned=meta.account_pinned)
    return current if runs else None


def may_run(meta: SessionDef, rows: list[dict], hold_rules: dict[str, HoldRule], now: float) -> bool:
    """Whether the tab may run now (`account_to_run_on`). Blocking (the process table)."""
    return account_to_run_on(meta, rows, hold_rules, now) is not None


def no_account_clear(session_id: str) -> bool:
    """Whether the tab sleeps (stopped by the hold or not), or has no claude (with a conversation to reopen or none:
    `new_conversation_account.has_no_claude`, the message would start its claude), and no account is clear for it to run
    on. A usage that is not known counts as no account clear (as for the kept messages of another tab). A pinned tab runs
    on its own account, so it has one. Blocking (the process table, the usage rows)."""
    from backend.account_hold.new_conversation_account import has_no_claude  # noqa: PLC0415 (= imports this module)
    meta = sessions_meta.get(session_id)
    if meta is None or (meta.sleep is None and not has_no_claude(session_id)):
        return False
    return clear_account_for(meta, read_all_rate_limits_tail(), read_rules(), time.time(), for_messages=True) is None


def must_keep(session_id: str) -> bool:
    """Whether a message to the tab waits behind the kept ones instead of being typed now: `no_account_clear`, or a
    message already kept for the tab (also an awake one, so that a new message does not pass the ones kept before it).
    Blocking."""
    meta = sessions_meta.get(session_id)
    return meta is not None and (bool(meta.kept_messages) or no_account_clear(session_id))


def tab_kind(session_id: str) -> str:
    """What a message kept for the tab waits for, in the words of the log: a sleeping tab, a tab with no claude, or an
    awake tab (the messages kept before it come first). Blocking (the process table)."""
    from backend.account_hold.new_conversation_account import has_no_claude  # noqa: PLC0415 (= imports this module)
    meta = sessions_meta[session_id]
    if meta.sleep is not None:
        return "a sleeping tab"
    return "a tab with no claude" if has_no_claude(session_id) else "an awake tab"


async def keep_and_deliver(session_id: str, text: str, sender: str | None) -> dict:
    """Put `text` (a message in its envelope) after the messages kept for the tab, and start the hand-over of the queue
    at once, without waiting for it: the hand-over takes as long as the queue is long. → `{"ok": True, "kept": True}`
    when the message stays kept (no account is clear for the tab), `{"ok": True, "queued": True}` when it only waits for
    the ones before it (the tab may run: it is typed in a moment). `sender` is the tab to tell when it never arrives
    (None for the client's own notice). `{"ok": False}` when there is no such tab."""
    from backend.account_hold import hold_resume  # noqa: PLC0415 (= imports this module)
    if session_id not in sessions_meta:
        return {"ok": False}
    kind, is_gated = await asyncio.to_thread(lambda: (tab_kind(session_id), no_account_clear(session_id)))
    keep(session_id, text, sender, kind)
    hold_resume.start_delivering(session_id)
    return {"ok": True, "kept": True} if is_gated else {"ok": True, "queued": True}


def keep(session_id: str, text: str, sender: str | None, kind: str) -> None:
    """Keep `text` (= a message already in its envelope) for the tab, after the ones kept before it. `kind` is
    `tab_kind` of the tab, read by the caller off the event loop."""
    meta = sessions_meta[session_id]
    kept_queue.append(meta, text, sender, time.time())
    save_sessions_meta()
    logger.info("account hold: kept a message for %s session=%s account=%s kept=%d",
                kind, session_id, account_of(meta),
                len(meta.kept_messages))
