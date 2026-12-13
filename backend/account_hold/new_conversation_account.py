"""The account a tab's new conversation starts on, when the tab is started again with a new conversation (the rollover,
or the operator's restart). A new conversation has no cache to lose, so this is where a tab moves most cheaply: it
starts on the account it may run on now, the same one a sleeping tab wakes on (`hold_mail.clear_account_for`). A tab
no account is clear for starts where it is; the account hold stops it at its next break. A sleeping or stopped tab is
not started this way, and is left alone.

The marks the account features keep for the conversation that ended are dropped: the mark of the record the client
wrote into the fallback account (`fallback_copy`; the file stays, as the record of that conversation, opened from the
history, and must not be deleted by a later move), the "carry on" owed (the rollover's first message hands the work
over) and the requests for a break or a stop (the patrols ask the new conversation again when it still needs it).

Used by `routes/sessions.py::restart_session`, between the end of the claude and the start of the new one, and by
`routes/child_sessions.py`, which chooses the account of a new child tab the same way and asks `stops_at_once` for its
answer. It also asks `account_to_start_on`, which writes nothing, to say which account a child would run on before one
is opened.
"""
from __future__ import annotations

import logging
import time

from backend._common.state import SessionDef, save_sessions_meta, sessions_meta
from backend.account_fallback import fallback_settings
from backend.account_hold.hold_judgement import is_over_line
from backend.account_hold.hold_mail import clear_account_for
from backend.account_hold.hold_settings import read_rules
from backend.account_hold.hold_tabs import account_of
from backend.usage.usage import read_all_rate_limits_tail

logger = logging.getLogger(__name__)


def account_to_start_on(meta: SessionDef) -> str | None:
    """The account a new conversation of the tab `meta` runs on: the one it may run on now, else the one the tab is on
    (the default account for a tab that names none). None when the tab names none and no account is the default.
    `meta` need not be a registered tab. Writes nothing. Blocking (the usage rows, the settings)."""
    current = account_of(meta)
    if current is None:
        return None
    target = clear_account_for(meta, read_all_rate_limits_tail(), read_rules(), time.time(), for_messages=True)
    return current if target is None else target


def choose_account_for_new_conversation(session_id: str) -> str | None:
    """Set the account the tab's new conversation starts on, and drop the marks of the conversation that ended.
    → the account it was moved to; None when it stays. Blocking (the usage rows, the settings)."""
    meta = sessions_meta.get(session_id)
    current = account_of(meta) if meta is not None else None
    if meta is None or current is None or meta.sleep is not None or meta.held_at is not None:
        return None
    meta.fallback_copy = None
    meta.owes_carry_on = False
    meta.pause_asked_at = None
    meta.hold_asked_at = None
    target = account_to_start_on(meta)
    moved = target != current
    if moved:
        home = meta.fallback_from or current
        meta.account_id = target
        meta.fallback_from = home if target != home else None
        logger.info("new conversation: account session=%s from=%s to=%s", session_id, current, target)
    save_sessions_meta()
    return target if moved else None


def stops_at_once(session_id: str) -> dict | None:
    """For a tab just opened: the account it runs on when that account is at its hold line, so that the tab is stopped
    at its first break, with the accounts that move their tabs to it (naming one of those keeps a tab off the line).
    → `{"account": id, "name": …, "instead": [{"id": …, "name": …}]}`; None when the tab runs on (= or is pinned).
    Blocking (the usage rows, the settings)."""
    meta = sessions_meta.get(session_id)
    account = account_of(meta) if meta is not None else None
    if meta is None or account is None or meta.account_pinned:
        return None
    if is_over_line(read_all_rate_limits_tail(), read_rules().get(account), time.time()) is not True:
        return None
    instead = [{"id": name, "name": fallback_settings.display_name_of(name)}
               for name, rule in fallback_settings.read_rules().items() if rule.to_account == account]
    return {"account": account, "name": fallback_settings.display_name_of(account), "instead": instead}
