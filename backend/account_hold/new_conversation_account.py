"""The account a tab's new conversation starts on, when the tab is started again with a new conversation (the rollover,
or the operator's restart). A new conversation has no cache to lose, so this is where a tab moves most cheaply: it
starts on the account it may run on now, the same one a sleeping tab wakes on (`hold_mail.clear_account_for`). A tab
no account is clear for starts where it is; the account hold stops it at its next break. A sleeping or stopped tab is
not started this way, and is left alone.

The marks the account features keep for the conversation that ended are dropped: the mark of the record the client
wrote into the fallback account (`fallback_copy`; the file stays, as the record of that conversation, opened from the
history, and must not be deleted by a later move), the "carry on" owed (the rollover's first message hands the work
over) and the requests for a break or a stop (the patrols ask the new conversation again when it still needs it).

A tab with no claude and no conversation (`is_unstarted_tab`: one nobody has written to yet, or whose claude never
came up) is settled the same way (`settle_account_of_unstarted_tab`): its account is the one a sleeping tab would wake
on, whenever it is looked at and just before its terminal is created, since a terminal fixes the environment of the
account it was made for. Its marks of borrowing and asking are not touched: it has run nothing.

A tab with no claude that has a conversation to reopen (`is_shell_with_conversation`: the command that reopens it exists)
is not written to by the patrol: the reopening would look for the record in another account. The doors that reopen it
(a message, the first message, the terminal's start, the screen's terminal) call `move_before_reopen` before their locks,
which moves it the way a sleeping tab is moved when it wakes. The boundary between the two kinds is that command, and
only that.

Used by `routes/sessions.py::restart_session`, between the end of the claude and the start of the new one, and by
`routes/child_sessions.py`, which chooses the account of a new child tab the same way and asks `stops_at_once` for its
answer. It also asks `account_to_start_on`, which writes nothing, to say which account a child would run on before one
is opened. The account fallback's patrol (`account_fallback/fallback_patrol.py`), the message hold (`hold_mail.py`) and
the terminal's start (`main.py` registers `settle_before_spawn` with `terminal/session_resolver.py`) ask about unstarted
tabs.
"""
from __future__ import annotations

import asyncio
import logging
import time

import psutil

from backend._common.state import SessionDef, save_sessions_meta, sessions_meta
from backend.account_fallback import fallback_settings
from backend.account_fallback.fallback_judgement import Move, decide
from backend.account_fallback.fallback_patrol import move_before_wake
from backend.account_hold.hold_judgement import is_over_line
from backend.account_hold.hold_mail import clear_account_for
from backend.account_hold.hold_settings import read_rules
from backend.account_hold.hold_tabs import account_of
from backend.accounts.account_kept import keeps_home
from backend.accounts.account_move import holds_no_conversation, write_account_only
from backend.accounts.tab_claim import claimed
from backend.terminal import input_ready, pane_order
from backend.terminal.pty_discover import claude_pid_in_pane, tmux_pane_pids
from backend.terminal.runner import kill_tmux_session, pty_sessions, terminate_pty_session
from backend.terminal.session_resolver import resume_command_for, spawn_lock
from backend.usage.usage import read_all_rate_limits_tail

logger = logging.getLogger(__name__)

# What was last said about a tab left on its account, so that the same thing is said once, not on every look.
_last_stay: dict[str, str] = {}


def account_to_start_on(meta: SessionDef, rows: list[dict] | None = None) -> str | None:
    """The account a new conversation of the tab `meta` runs on: the one it may run on now, else the one the tab is on
    (the default account for a tab that names none). None when the tab names none and no account is the default.
    `meta` need not be a registered tab. `rows` is the usage log, read when not given. Writes nothing. Blocking (the
    usage rows, the settings). A tab that runs on another account than the one it belongs to starts on the one it
    belongs to when that has no fallback (a new conversation costs nothing to move), and a tab its tier keeps on the
    account it belongs to starts on it, once it is clear of its hold line (`hold_mail.clear_account_for`)."""
    current = account_of(meta)
    if current is None:
        return None
    home = meta.fallback_from or current
    if current != home and fallback_settings.read_rules().get(home) is None:
        # the account it belongs to has no fallback to move it, and a new conversation has no cache to lose: it starts
        # on the account it belongs to, unless that is known to be at its hold line
        if is_over_line(read_all_rate_limits_tail() if rows is None else rows, read_rules().get(home),
                        time.time()) is not True:
            return home
    target = clear_account_for(meta, read_all_rate_limits_tail() if rows is None else rows, read_rules(), time.time(),
                               for_messages=True)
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
    at its first break, with the accounts that move their tabs to it (naming one of those keeps a tab off the line; none
    when the tier keeps the tab on this account, `only` true: it stays stopped until the usage is under the line).
    → `{"account": id, "name": …, "instead": [{"id": …, "name": …}], "only": bool}`; None when the tab runs on (= or is
    pinned).
    Blocking (the usage rows, the settings)."""
    meta = sessions_meta.get(session_id)
    account = account_of(meta) if meta is not None else None
    if meta is None or account is None or meta.account_pinned:
        return None
    if is_over_line(read_all_rate_limits_tail(), read_rules().get(account), time.time()) is not True:
        return None
    only = keeps_home(meta)
    instead = [] if only else [{"id": name, "name": fallback_settings.display_name_of(name)}
                               for name, rule in fallback_settings.read_rules().items() if rule.to_account == account]
    return {"account": account, "name": fallback_settings.display_name_of(account), "instead": instead, "only": only}


def _shell_runs_command(session_id: str) -> bool:
    """Whether a command runs in the shell of the tab's terminal (= a process under the shell: a launch on its way, a
    command someone typed). A process that cannot be read counts as a command. Blocking."""
    for shell_pid in tmux_pane_pids(session_id):
        try:
            if psutil.Process(shell_pid).children():
                return True
        except psutil.NoSuchProcess:
            continue
        except psutil.Error:
            return True
    return False


def _is_idle(session_id: str, meta: SessionDef | None) -> bool:
    """The part of the judgements below that costs no process look (memory): the tab is a tab with an account, does not
    sleep, and no launch is starting or being decided in it."""
    if meta is None or account_of(meta) is None or meta.sleep is not None:
        return False
    return not (input_ready.launching(session_id) or not input_ready.is_ready(session_id)
                or pane_order.is_deciding_launch(session_id))


def _runs_no_claude_and_no_command(session_id: str) -> bool:
    """Whether no claude runs in the tab's terminal, which runs no command either (a launch on its way, one someone
    typed). Blocking (the process table, tmux)."""
    return claude_pid_in_pane(session_id) is None and not _shell_runs_command(session_id)


def has_no_conversation_to_resume(session_id: str) -> bool:
    """The part of `is_unstarted_tab` that costs no process look (memory, and at most the stat of one record): the tab
    does not sleep, no launch is starting or being decided in it and it holds no conversation at all, no record either.
    A claude that has just started and is not bound to its record yet passes it too, which is why what shows only the
    account the tab will settle on (the lists) may use it alone, and nothing that writes may."""
    meta = sessions_meta.get(session_id)
    return _is_idle(session_id, meta) and holds_no_conversation(session_id, meta)


def has_no_claude(session_id: str) -> bool:
    """Whether the tab has no claude, whether it holds a conversation or not (`is_unstarted_tab` or
    `is_shell_with_conversation`): it does not sleep, no launch is starting or being decided in it, and no claude runs
    in its terminal, which runs no command either. A message to it would start a claude. Blocking (the process table,
    tmux)."""
    return _is_idle(session_id, sessions_meta.get(session_id)) and _runs_no_claude_and_no_command(session_id)


def is_unstarted_tab(session_id: str) -> bool:
    """Whether the tab has no claude and no conversation to reopen, and nothing is on its way to start one
    (`has_no_claude`). The boundary of the conversation is one: whether the command that reopens it exists
    (`session_resolver.resume_command_for`); a tab that has a record that cannot be reopened (older than the
    autoresume allows, or not confirmed) is on this side, and only its account is written. Its account may then be
    settled without losing anything. Blocking (the process table, tmux, files)."""
    return (_is_idle(session_id, sessions_meta.get(session_id)) and resume_command_for(session_id) is None
            and _runs_no_claude_and_no_command(session_id))


def is_shell_with_conversation(session_id: str) -> bool:
    """Whether the tab has no claude but a conversation to reopen (`session_resolver.resume_command_for`): a shell is
    left in its terminal, or it has no terminal. It does not sleep, no launch is starting or being decided in it, and
    its terminal runs no command. What opens it again (`move_before_reopen`) must put its account right first, for the
    claude is started again in the account's environment. Blocking (the process table, tmux, files)."""
    return (_is_idle(session_id, sessions_meta.get(session_id)) and resume_command_for(session_id) is not None
            and _runs_no_claude_and_no_command(session_id))


async def move_before_reopen(session_id: str) -> bool:
    """Called before a tab that is to be reopened is: a sleeping tab, and a tab with no claude and a conversation to
    reopen (`is_shell_with_conversation`) are moved to the account they may run on (`move_before_wake`, the same
    judgement for both); any other tab is left. Called outside the locks of the openers (`spawn_lock`,
    `deciding_launch`), since the move opens the tab again itself. → False when the tab was to be moved and was not
    (it is claimed by another move, or the move failed): an opener that must not open it on the account it has
    refuses; True otherwise. Blocking calls run in a thread."""
    meta = sessions_meta.get(session_id)
    if meta is None:
        return True
    if meta.sleeping_claude_sid() is None and not await asyncio.to_thread(is_shell_with_conversation, session_id):
        return True
    return await move_before_wake(session_id)


def account_to_settle_on(meta: SessionDef, rows: list[dict] | None = None) -> str | None:
    """The account an unstarted tab runs on: the one its new conversation would start on (`account_to_start_on`), which
    is where it is when no account is clear. A pinned tab follows the fallback's own judgement (`decide`: it goes back
    to the account it belongs to, whatever the usage there). None when the tab names no account. Writes nothing.
    Blocking (the usage rows, the settings)."""
    current = account_of(meta)
    if current is not None and meta.account_pinned:
        home = meta.fallback_from or current
        rule = fallback_settings.read_rules().get(home)
        brought_back = decide(current=current, home=home, rule=rule, limited=None, at_break=True, pinned=True)
        return home if brought_back is Move.RETURN else current
    return account_to_start_on(meta, rows)


def _say_stays(session_id: str, current: str) -> None:
    """Log that an unstarted tab stays on `current`, once while that stays true."""
    note = f"stays on {current}"
    if _last_stay.get(session_id) != note:
        _last_stay[session_id] = note
        logger.info("account settle: an unstarted tab stays session=%s account=%s", session_id, current)


async def _settle(session_id: str) -> bool:
    """Settle the account of the tab if it is unstarted. The caller holds the tab's claim and its spawn lock. True when
    the account was written."""
    if not await asyncio.to_thread(is_unstarted_tab, session_id):
        return False
    meta = sessions_meta.get(session_id)
    if meta is None:
        return False
    current = account_of(meta)
    home = meta.fallback_from or current
    target = await asyncio.to_thread(account_to_settle_on, meta)
    if target is None or target == current:
        _say_stays(session_id, current)
        return False
    _last_stay.pop(session_id, None)
    write_account_only(meta, target, fallback_from=home if target != home else None)
    held = pty_sessions.pop(session_id, None)
    killed = await asyncio.to_thread(kill_tmux_session, session_id)
    if held is not None:
        await terminate_pty_session(held)
    logger.info("account settle: moved an unstarted tab session=%s from=%s to=%s killed_tmux=%d", session_id, current,
                target, killed)
    return True


async def settle_account_of_unstarted_tab(session_id: str) -> bool:
    """Write the account an unstarted tab runs on (`account_to_settle_on`), and end its terminal when it has one, whose
    environment was fixed for the account it had (and forgets the terminal the backend held for it). Nothing of what it borrowed or was asked is touched. → True when the
    account changed; False when it stays, or the tab is not unstarted or is claimed by another."""
    with claimed(session_id) as mine:
        if not mine:
            return False
        async with spawn_lock(session_id):
            return await _settle(session_id)


async def settle_before_spawn(session_id: str) -> None:
    """The same, for the terminal's start (`session_resolver.ensure_pty_session_for`, which holds the spawn lock and
    calls this before the terminal is created)."""
    with claimed(session_id) as mine:
        if mine:
            await _settle(session_id)
