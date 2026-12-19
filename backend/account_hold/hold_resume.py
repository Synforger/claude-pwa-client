"""Carries on the tabs the client owes a message to carry on, once they may run, and hands over the messages kept for
sleeping tabs. Three looks, in this order, each on the patrol's interval:

1. Stopped tabs (`resume_on_home`). A tab whose account has a fallback is stopped only while both that account and
   the account its fallback names are at their lines; once either is clear, a tab that had work left
   (`owes_carry_on`) is moved there (the fallback's own wake-up move) and sent the message the operator's "continue"
   sends, on the account it now runs on. A tab that had nothing left to do is only released: it is not moved, not
   woken, and sent nothing; the wake-up move takes it to a clear account whenever it is woken. A tab whose account has
   no fallback is carried on (or released) the same way once its own account is clear of its hold line.
2. Awake tabs the client still owes a message (`carry_on_owed`): asked to come to a break and then neither moved nor
   stopped (the need went away), or a message that did not reach them. At a break on an account they may run on, they
   are sent the message once.
3. Kept messages (`hand_over_kept`, and `deliver_kept` for one tab, which `hold_mail.keep_and_deliver` starts the moment a
   message is kept): handed over in the order they came, one tab at a time under the tab's lock, once the tab may run, or
   is awake.

Used by `hold_patrol.py`.
"""
from __future__ import annotations

import asyncio
import logging
import time

from backend._common.kept_head_mark import KeptHeadMark, text_sha
from backend._common.state import SessionDef, save_sessions_meta, sessions_meta
from backend.account_fallback.fallback_patrol import move_before_wake
from backend.account_fallback.fallback_sensors import read_tab_break
from backend.account_hold.hold_continue import continue_tab, release_tab
from backend.account_hold import kept_queue
from backend.account_hold.hold_mail import account_to_run_on, clear_account_for, no_account_clear
from backend.account_hold.hold_settings import HoldRule
from backend.account_hold.hold_tabs import account_of
from backend.accounts.client_message import send_to_tab
from backend.accounts.tab_claim import claimed
from backend.terminal.confirm import typed_body_row
from backend.terminal.receipt import Stage, record_end
from backend.terminal.runner import jsonl_path_for_session

logger = logging.getLogger(__name__)

# A first kept message that typed nothing this many times in a row, and has been kept this long (seconds), is taken off
# the queue. One try waits for a start of the tab for 60 seconds at most, so three tries are more than a start that
# failed once; 30 minutes is longer than an account stays at its line between two looks of the hold.
HEAD_FAILURES_MAX = 3
HEAD_KEPT_MAX_SEC = 30 * 60.0

# A first kept message that was typed and whose row did not show this many times in a row is taken off the queue too:
# a head the claude drops the keys of every time would otherwise be typed again at every look, for ever. Counted apart
# from `HEAD_FAILURES_MAX`, which counts the tries that typed nothing.
HEAD_UNCONFIRMED_MAX = 3

# The tab's lock of its queue, the hand-overs under way (a task nobody holds may be dropped before it ends) and how
# many times in a row the first kept message of a tab typed nothing, or was typed with no row to show for it: memory
# only, a restart starts counting again.
_locks: dict[str, asyncio.Lock] = {}
_tasks: set[asyncio.Task] = set()
_failures: dict[str, tuple[str, int]] = {}
_unconfirmed: dict[str, tuple[str, int]] = {}


async def _resume(session_id: str, rows: list[dict], hold_rules: dict[str, HoldRule], now: float) -> bool:
    """Carry one stopped tab on on the account that is clear for it. True when it was continued or released; False
    when it stays (the next look tries again)."""
    meta = sessions_meta.get(session_id)
    current = account_of(meta) if meta is not None else None
    if meta is None or meta.held_at is None or current is None:
        return False
    target = clear_account_for(meta, rows, hold_rules, now, for_messages=True)
    if target is None:
        return False
    if not meta.owes_carry_on:
        with claimed(session_id) as mine:
            if not mine:
                return False
            release_tab(meta)
        return True
    if current != target:
        await move_before_wake(session_id)
        if account_of(meta) != target:                       # the move was not made (the tab is busy, or it failed)
            return False
    if not await continue_tab(session_id, target):
        return False
    logger.info("account hold: resumed on %s session=%s from=%s", target, session_id, current)
    return True


async def resume_on_home(rows: list[dict], hold_rules: dict[str, HoldRule], now: float) -> list[str]:
    """Look at every stopped tab once. → the tabs that were continued or released."""
    held = [session_id for session_id, meta in list(sessions_meta.items()) if meta.held_at is not None]
    return [session_id for session_id in held if await _resume(session_id, rows, hold_rules, now)]


async def _carry_on(session_id: str, rows: list[dict], hold_rules: dict[str, HoldRule], now: float) -> bool:
    """Send one awake tab that is owed it the message to carry on. True when it took it."""
    meta = sessions_meta.get(session_id)
    current = account_of(meta) if meta is not None else None
    if (meta is None or current is None or not meta.owes_carry_on or meta.held_at is not None or meta.sleep is not None
            or meta.pause_asked_at is not None or meta.hold_asked_at is not None):
        return False
    runs_on = await asyncio.to_thread(account_to_run_on, meta, rows, hold_rules, now)   # a tab with no claude opens there
    if runs_on is None:
        return False
    tab_break = await asyncio.to_thread(read_tab_break, session_id)
    if not tab_break.at_break:
        return False
    if not await continue_tab(session_id, runs_on, stopped=False):
        return False
    logger.info("account hold: carried on without a stop session=%s account=%s", session_id, runs_on)
    return True


async def carry_on_owed(rows: list[dict], hold_rules: dict[str, HoldRule], now: float) -> list[str]:
    """Look at every awake tab the client owes a message to carry on. → the tabs that took it."""
    owed = [session_id for session_id, meta in list(sessions_meta.items()) if meta.owes_carry_on]
    return [session_id for session_id in owed if await _carry_on(session_id, rows, hold_rules, now)]


def lock_of(session_id: str) -> asyncio.Lock:
    """The lock of the tab's kept messages: whoever hands them over holds it, so that the queue is typed one message
    at a time and in order."""
    return _locks.setdefault(session_id, asyncio.Lock())


def start_delivering(session_id: str) -> None:
    """Start handing the tab's kept messages over, without waiting for it. Call it on the event loop."""
    task = asyncio.create_task(_deliver_and_log(session_id))
    _tasks.add(task)
    task.add_done_callback(_tasks.discard)


async def _deliver_and_log(session_id: str) -> None:
    """`deliver_kept` as a task nobody waits for: what it raises is logged, not lost with the task."""
    try:
        await deliver_kept(session_id)
    except asyncio.CancelledError:
        raise
    except Exception:
        logger.exception("account hold: handing over the kept messages failed session=%s", session_id)


async def deliver_kept(session_id: str) -> int:
    """Hand the kept messages of one tab over, first come first, one at a time under the tab's lock. Stops where the
    tab may not take them yet (no account is clear for it) or a message is not taken: it stays first and the next look
    tries again. → how many it took."""
    async with lock_of(session_id):
        taken = 0
        while True:
            meta = sessions_meta.get(session_id)
            if meta is None or not meta.kept_messages or await asyncio.to_thread(no_account_clear, session_id):
                break
            before = len(meta.kept_messages)
            taken += await _hand_head(session_id, meta)
            if len(meta.kept_messages) >= before:
                break
        meta = sessions_meta.get(session_id)
        if taken:
            logger.info("account hold: handed over kept messages session=%s taken=%d left=%d", session_id, taken,
                        len(meta.kept_messages) if meta is not None else 0)
        return taken


async def _hand_head(session_id: str, meta: SessionDef) -> int:
    """Type the first kept message. → 1 when it left the queue because the tab took it (or already had it: `_already_typed`),
    0 when it did not (it stays, or leaves the queue because nothing has taken it for too long: `_gives_up_on_head`).

    The mark of the typing is written and saved before the typing and taken off only when it is known that nothing was
    typed, so that a stop of the backend, a cancel or a typing whose row did not show leaves a trace: the next look reads
    the record for the message before it types it again."""
    head, sender, now = meta.kept_messages[0], kept_queue.head_sender(meta), time.time()
    if meta.kept_head_typed is not None and meta.kept_head_typed.text_sha != text_sha(head):
        meta.kept_head_typed = None                              # the head is another message than the one typed
    if meta.kept_head_typed is not None:
        typed = await asyncio.to_thread(_already_typed, session_id, meta.kept_head_typed, head)
        if typed is None:
            logger.info("account hold: the record of the tab is not bound yet, the first kept message waits session=%s",
                        session_id)
            await _gives_up_on_head(session_id, meta, head, now)  # a record that never comes back must not hold the queue
            return 0
        if typed:
            logger.info("account hold: the first kept message is in the record already, not typed again session=%s",
                        session_id)
            kept_queue.pop_head(meta, now)
            save_sessions_meta()
            _failures.pop(session_id, None)
            _unconfirmed.pop(session_id, None)
            return 1
    path = await asyncio.to_thread(jsonl_path_for_session, session_id)
    meta.kept_head_typed = KeptHeadMark(text_sha=text_sha(head), path=str(path) if path is not None else None,
                                        pos=await asyncio.to_thread(record_end, session_id), at=now)
    save_sessions_meta()
    stage = await send_to_tab(session_id, head, hold=True, sender=sender)
    if stage:
        kept_queue.pop_head(meta, now)
        save_sessions_meta()
        _failures.pop(session_id, None)
        _unconfirmed.pop(session_id, None)
        return 1
    if stage is Stage.MAYBE_TYPED:
        logger.info("account hold: the first kept message may have been typed, the mark stays session=%s", session_id)
        await _gives_up_on_unconfirmed_head(session_id, meta, head, now)
        return 0
    meta.kept_head_typed = None                                  # nothing was typed: no trace to read
    save_sessions_meta()
    if stage is Stage.NOT_TYPED:
        await _gives_up_on_head(session_id, meta, head, now)
    return 0


def _already_typed(session_id: str, mark: KeptHeadMark, head: str) -> bool | None:
    """Whether the record holds the message a mark says was typed: a row, written after the mark's position (in the
    record it was typed into) or at the mark's time (in another one: the tab's conversation was replaced since, and the
    new one has not been told), that begins with the words of `head` without its envelope. None when the tab's record is
    not bound (a restart of the backend has not found it yet): the look is made later. Blocking."""
    record = jsonl_path_for_session(session_id)
    if record is None:
        return None
    pos = mark.pos if mark.path == str(record) else 0
    return typed_body_row(record, pos, mark.at, head)


async def _gives_up_on_head(session_id: str, meta: SessionDef, head: str, now: float) -> None:
    """Count one more try of the first kept message that typed nothing (or could not be checked: its tab's record is
    not bound). Once it has failed `HEAD_FAILURES_MAX` times
    in a row and has been kept for `HEAD_KEPT_MAX_SEC`, take it off the queue (the messages behind it would wait for it
    for ever) and tell its sender that it did not arrive."""
    kept_head, count = _failures.get(session_id, (head, 0))
    count = count + 1 if kept_head == head else 1
    _failures[session_id] = (head, count)
    if count < HEAD_FAILURES_MAX or now - kept_queue.head_kept_at(meta, now) < HEAD_KEPT_MAX_SEC:
        return
    sender = kept_queue.head_sender(meta)
    kept_queue.pop_head(meta, now)
    save_sessions_meta()
    _failures.pop(session_id, None)
    logger.warning("account hold: gave up on the first kept message session=%s tries=%d sender=%s left=%d",
                   session_id, count, sender, len(meta.kept_messages))
    if sender is not None:
        # Imported here: the wiring of the window hold imports the message route, which imports this package.
        from backend.routes.window_hold_wiring import KEPT_NOT_TAKEN, tell_sender  # noqa: PLC0415
        await tell_sender(sender, session_id, head, KEPT_NOT_TAKEN)


async def _gives_up_on_unconfirmed_head(session_id: str, meta: SessionDef, head: str, now: float) -> None:
    """Count one more try of the first kept message that was typed and did not show in the record. Once that has happened
    `HEAD_UNCONFIRMED_MAX` times in a row for the same message, take it off the queue (typing it again could put it in the tab
    twice, and the messages behind it would wait for it for ever) and tell its sender to check the tab's conversation."""
    kept_head, count = _unconfirmed.get(session_id, (head, 0))
    count = count + 1 if kept_head == head else 1
    _unconfirmed[session_id] = (head, count)
    if count < HEAD_UNCONFIRMED_MAX:
        return
    sender = kept_queue.head_sender(meta)
    kept_queue.pop_head(meta, now)
    meta.kept_head_typed = None
    save_sessions_meta()
    _unconfirmed.pop(session_id, None)
    logger.warning("account hold: the first kept message was typed %d times and never showed in the record, taken off "
                   "the queue session=%s sender=%s left=%d", count, session_id, sender, len(meta.kept_messages))
    if sender is not None:
        # Imported here: the wiring of the window hold imports the message route, which imports this package.
        from backend.routes.window_hold_wiring import KEPT_UNCONFIRMED, tell_sender  # noqa: PLC0415
        await tell_sender(sender, session_id, head, KEPT_UNCONFIRMED)


async def hand_over_kept() -> list[str]:
    """Look at every tab with kept messages once. A tab whose queue is being handed over (its lock is taken: a hand-over
    that waits for the tab to start) is left to it, so that one slow tab does not hold the look. The locks and the
    counts of tabs that are gone are dropped. → the tabs that took at least one."""
    for session_id in [gone for gone in _locks if gone not in sessions_meta and not _locks[gone].locked()]:
        del _locks[session_id]
    for session_id in [gone for gone in _failures if gone not in sessions_meta]:
        del _failures[session_id]
    for session_id in [gone for gone in _unconfirmed if gone not in sessions_meta]:
        del _unconfirmed[session_id]
    kept = [session_id for session_id, meta in list(sessions_meta.items()) if meta.kept_messages]
    return [session_id for session_id in kept if not lock_of(session_id).locked() and await deliver_kept(session_id)]
