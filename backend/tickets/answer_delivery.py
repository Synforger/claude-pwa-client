"""Deliver the operator's answers to the tabs that hold the tickets they answer. An answer waits in the queue
(`answer_queue.py`) until it is typed into the holder's claude, which is tried by three things: the answer being queued
(`start_delivery`), the holder's turn ending (`on_stop`, from the `Stop` hook) and a patrol every `PATROL_SEC`
(`patrol_loop`, started from `backend/main.py`). All three do the same thing (`deliver`): under the lock of that one answer,
look at the facts, type the answer, see what came of it and only then take it out of the queue. What to do for each case is
`answer_judgement.py`; the words are read from the ticket's own `answered` line. The operator's asking for a decision to be
undone (`ticket_overturn.py`) travels the same way: the same queue, keyed by the decision's `at`, typed as the message of
`overturn_envelope.py`. Before anything is typed the operator's words are judged as any message to the holder is (the
message check); words it stops are not typed, and the holder is told in one line that an answer came
(`withheld_envelope.py`). What an answer that is still in the queue waits for now is told by `waiting_of` (= the doors that
read a ticket, so the operator and the tabs can tell a wait from an answer that is lost). See `docs/reference/tickets.md`.
"""
from __future__ import annotations

import asyncio
import logging
import math
import time
from typing import NamedTuple

from fastapi import HTTPException

from backend._common.state import sessions_meta
from backend._internal.stop_signal import BackendStopping
from backend.jsonl.jsonl_predicates import ticket_answer_envelope
from backend.rollover import rollover
from backend.routes.agent_messages import check, deliver_or_keep, hand_over_work, tab_reachable
from backend.routes.overview import is_busy
from backend.terminal.runner import jsonl_path_for_session
from backend.tickets import answer_judgement, answer_queue, overturn_envelope, ticket_decided, ticket_entry, ticket_file
from backend.tickets import ticket_index, withheld_envelope
from backend.tickets import ticket_notify, ticket_places, ticket_return, ticket_service, ticket_view
from backend.tickets.answer_judgement import AnswerFacts
from backend.tickets.answer_queue import AnswerKey
from backend.tickets.ticket_index import CLOSED, IndexRow

logger = logging.getLogger(__name__)

#: How often the queue is looked over
PATROL_SEC = 5.0
#: How long after the backend starts nothing is looked over: until the screen's live view fills in, `is_busy` can be false
#: for a tab that is working
STARTUP_QUIET_SEC = 30.0

# What is written in a `delivered` line (and in the log) as the result
TYPED = "typed"
KEPT = "kept"
#: The words were stopped by the message check: only the one line that tells the holder an answer came was typed (or kept)
NOTIFIED = "notified"

#: The code of the refusal of the message check (`routes/agent_messages.py: judge`)
CHECK_REFUSED = "agent_message_refused"

# What an answer in the queue waits for (= `waiting_of`)
#: The holder is working or was asked to close: the answer is typed when its turn ends
WORKING = "working"
#: No tab holds the ticket, or the holder is on another machine
NO_HOLDER = "no_holder"
#: A delivery was refused before anything was typed, or the tab cannot be reached: it is tried again after a wait
RETRY_LATER = "retry"
#: None of those: the answer was just queued, and the next look types it
QUEUED = "queued"
#: What the log says of an answer that waits for the first two, by the reason
_WAITING_LOG = {NO_HOLDER: "waiting (no tab holds the ticket)", WORKING: "waiting (the tab is working)"}

_locks: dict[AnswerKey, asyncio.Lock] = {}
#: The wait before the next try of an answer that was refused before anything was typed, and when that try is due
#: (`time.monotonic`). Memory only: after a restart every answer is tried at the first look.
_retry_after: dict[AnswerKey, tuple[float, float]] = {}
#: What an answer that is only waiting waits for (`WORKING` or `NO_HOLDER`) as of its last look, so that a look every few
#: seconds logs a change once and `waiting_of` can say it
_last_waiting: dict[AnswerKey, str] = {}
_quiet_until = 0.0
_tasks: set[asyncio.Task] = set()


class _Outgoing(NamedTuple):
    """What is typed for one answer: the envelope, and the operator's words in it as the message check reads them."""

    message: str
    words: str


def _lock_for(key: AnswerKey) -> asyncio.Lock:
    return _locks.setdefault(key, asyncio.Lock())


async def _facts_of(row: IndexRow | None) -> AnswerFacts:
    """What is known of the answer now: the ticket's row, and the holder's claude (= working, asked to close)."""
    if row is None:
        return AnswerFacts(False, False, "", False, False, False, False, False)
    holder, here = row.holder, row.holder in sessions_meta
    busy, close_asked, reachable = False, False, False
    if here:
        reachable = await tab_reachable(holder)
        # read after the look at the pane, which takes a while: these say whether to type now
        record = jsonl_path_for_session(holder)
        busy = is_busy(holder)
        close_asked = record is not None and rollover.asked(record)
    return AnswerFacts(has_row=True, closed=row.status == CLOSED, holder=holder, holder_is_remote=":" in holder,
                       holder_here=here, reachable=reachable, busy=busy, close_asked=close_asked)


def _log(level: int, key: AnswerKey, holder: str, result: str) -> None:
    logger.log(level, "ticket answer: id=%s asked_at=%s holder=%s result=%s", key.ticket, key.asked_at, holder, result)


def _log_waiting(key: AnswerKey, holder: str, reason: str) -> None:
    """Log an answer that stays in the queue, once for each change of what it waits for (`WORKING` or `NO_HOLDER`)."""
    if _last_waiting.get(key) != reason:
        _last_waiting[key] = reason
        _log(logging.INFO, key, holder, _WAITING_LOG[reason])


def _finish(key: AnswerKey) -> None:
    """The answer is out of the queue for good: forget what was kept of it."""
    answer_queue.remove(key)
    _retry_after.pop(key, None)
    _last_waiting.pop(key, None)
    _locks.pop(key, None)


async def _record(key: AnswerKey, row: IndexRow, result: str) -> None:
    """Write the `delivered` line (= what became of the answer). A line that cannot be written is logged: the answer was
    typed already, and a restart that finds no line tries it again, which is the lesser harm."""
    entry = ticket_entry.make_entry(ticket_entry.DELIVERED, ticket_entry.CLIENT_WRITER, "", at=ticket_service.now(),
                                    asked_at=key.asked_at, result=result, to=row.holder)
    try:
        folder = await ticket_places.folder_for(row.place_key)
        await asyncio.to_thread(ticket_service.record, key.ticket, folder, entry)
        overturn = ticket_decided.decision_at(await asyncio.to_thread(ticket_file.read, folder, key.ticket), key.asked_at) is not None
    except Exception:
        logger.exception("ticket answer: the delivered line of id=%s asked_at=%s could not be written", key.ticket, key.asked_at)
        return
    if result in (answer_judgement.REFUSED, answer_judgement.UNCONFIRMED):
        # the answer did not arrive, or may not have: the operator's devices are told, and the ticket wants a look
        ticket_notify.schedule(key.ticket, ticket_view.ATTENTION_DELIVERY, result=result, overturn=overturn)


def _message_of(key: AnswerKey, entries: list[dict], *, closed: bool) -> tuple[_Outgoing | None, bool]:
    """What to type for `key`, and whether a `delivered` line for it is there already. The key's `asked_at` is the `at`
    of what the operator answered or asked for: an `asked` line (= the `answered` line's words are the message) or a decision
    (= its `overturned` line, read with the decision's first two lines). None when no line carries it."""
    delivered = any(entry.get("kind") == ticket_entry.DELIVERED and entry.get("asked_at") == key.asked_at for entry in entries)
    answered = next((entry for entry in entries
                     if entry.get("kind") == ticket_entry.ANSWERED and entry.get("asked_at") == key.asked_at), None)
    if answered is not None:
        words = str(answered.get("text", ""))
        return _Outgoing(ticket_answer_envelope(key.ticket, words, closed=closed), words), delivered
    overturned = ticket_decided.overturn_line(entries, key.asked_at)
    decision = ticket_decided.decision_at(entries, key.asked_at)
    if overturned is None or decision is None or (parts := ticket_decided.shape_of(str(decision.get("text", "")))) is None:
        return None, delivered
    decided, undo, word = parts[0], parts[2], str(overturned.get("text", ""))
    return _Outgoing(overturn_envelope.overturn_envelope(key.ticket, decided, undo, word, closed=closed),
                     overturn_envelope.overturn_text(key.ticket, decided, undo, word, closed=closed)), delivered


def _back_off(key: AnswerKey) -> float:
    """Take the next wait of this answer (= grown from the last one) and set when it is next tried."""
    previous = _retry_after.get(key)
    wait = answer_judgement.retry_after_sec(previous[1] if previous else None)
    _retry_after[key] = (time.monotonic() + wait, wait)
    _last_waiting.pop(key, None)
    return wait


def _code_of(error: HTTPException) -> str:
    """The code an error of a door carries ("" when it has none)."""
    return error.detail.get("code", "") if isinstance(error.detail, dict) else ""


async def _is_withheld(holder: str, words: str) -> bool:
    """Whether the message check stops the operator's `words` for the holder (= the same judgement as for a message to it, on
    the words alone, with no mark that they are the operator's). Any other failure of the check (it did not run, the
    tab's conversation is not ready) goes up to `_settle_failure`, which tries the answer again after a wait."""
    try:
        await check(holder, words)
    except HTTPException as error:
        if _code_of(error) == CHECK_REFUSED:
            return True
        raise
    return False


def _outcome_of(result: dict, *, withheld: bool) -> str:
    """What the `delivered` line says of a typing: what `deliver_or_keep` answered, and `NOTIFIED` for the line that told the
    holder an answer was withheld."""
    if not (result.get("kept") or result.get("ok")):
        return answer_judgement.UNCONFIRMED
    if withheld:
        return NOTIFIED
    return KEPT if result.get("kept") else TYPED


async def _type_answer(key: AnswerKey, row: IndexRow) -> None:
    """Type the answer into the holder's claude (or, when the message check stops its words, the one line that says an answer
    came) and settle it by what came of that."""
    folder = await ticket_places.folder_for(row.place_key)
    closed = row.status == CLOSED
    outgoing, delivered = _message_of(key, await asyncio.to_thread(ticket_file.read, folder, key.ticket), closed=closed)
    if outgoing is None or delivered:
        logger.warning("ticket answer: id=%s asked_at=%s has %s; it is taken out of the queue", key.ticket, key.asked_at,
                       "been delivered already" if delivered else "no answered or overturned line")
        _finish(key)
        return
    withheld = await _is_withheld(row.holder, outgoing.words)
    message = withheld_envelope.withheld_envelope(key.ticket, closed=closed) if withheld else outgoing.message
    outcome = _outcome_of(await deliver_or_keep(row.holder, message), withheld=withheld)
    await _record(key, row, outcome)
    # The answer is work for the holder: a child that reported (= it waited for the operator) holds work again, the same
    # as when its parent hands it more.
    parent = sessions_meta[row.holder].parent_id if row.holder in sessions_meta else None
    if parent:
        await hand_over_work(parent, row.holder)
    _finish(key)
    _log(logging.WARNING if outcome == answer_judgement.UNCONFIRMED else logging.INFO, key, row.holder, outcome)


async def _settle_failure(key: AnswerKey, row: IndexRow, error: HTTPException) -> None:
    """A delivery that did not complete: by the code, try it again after a wait, let it go as maybe arrived, or let it go
    because the tab may not have it."""
    code = _code_of(error)
    what = answer_judgement.after_failure(code)
    if what == answer_judgement.RETRY:
        wait = _back_off(key)
        _log(logging.INFO, key, row.holder, f"retry in {wait:.0f}s ({code or error.status_code})")
        return
    await _record(key, row, what)
    _finish(key)
    _log(logging.WARNING, key, row.holder, f"{what} ({code})")


async def _deliver_locked(key: AnswerKey) -> None:
    """One look at one answer, under its lock."""
    row = ticket_index.get(key.ticket)
    step = answer_judgement.next_step(await _facts_of(row))
    if step == answer_judgement.RETURN_HOLDER:
        try:
            await ticket_return.return_if_gone(key.ticket)
        except HTTPException as error:
            logger.info("ticket answer: id=%s could not be given back to its first tab now: %s", key.ticket, error.detail)
        row = ticket_index.get(key.ticket)
        step = answer_judgement.next_step(await _facts_of(row))
    holder = row.holder if row else ""
    if step == answer_judgement.DROP_NO_TICKET:
        logger.warning("ticket answer: id=%s asked_at=%s has no row in the index; it is taken out of the queue",
                       key.ticket, key.asked_at)
        _finish(key)
    elif step == answer_judgement.NO_RECEIVER and row is not None:
        await _record(key, row, answer_judgement.REFUSED)
        _finish(key)
        _log(logging.WARNING, key, holder, "refused (the ticket is closed and its holder is gone)")
    elif step in (answer_judgement.WAIT_NO_HOLDER, answer_judgement.RETURN_HOLDER):
        _log_waiting(key, holder, NO_HOLDER)
    elif step == answer_judgement.WAIT_BUSY:
        _log_waiting(key, holder, WORKING)
    elif step == answer_judgement.RETRY_UNREACHABLE and row is not None:
        wait = _back_off(key)
        _log(logging.INFO, key, holder, f"retry in {wait:.0f}s (the tab cannot be reached)")
    elif row is not None:
        try:
            await _type_answer(key, row)
        except HTTPException as error:
            await _settle_failure(key, row, error)


async def deliver(key: AnswerKey, *, from_patrol: bool = False) -> None:
    """Look at one answer and deliver it when it can be. The patrol leaves an answer whose wait after a refusal is not over;
    the other two triggers (= the answer queued, the tab's turn ended) are news and look at once. An answer that
    fails for a reason nobody foresaw stays in the queue and is tried again after a wait."""
    async with _lock_for(key):
        if not answer_queue.contains(key):
            return
        due = _retry_after.get(key)
        if from_patrol and due is not None and time.monotonic() < due[0]:
            return
        try:
            await _deliver_locked(key)
        except asyncio.CancelledError:
            raise
        except BackendStopping:
            logger.info("ticket answer: id=%s asked_at=%s was left for the next start: the backend is stopping", key.ticket,
                        key.asked_at)
        except Exception:
            logger.exception("ticket answer: id=%s asked_at=%s failed unexpectedly", key.ticket, key.asked_at)
            _back_off(key)


def start_delivery(key: AnswerKey) -> None:
    """Deliver the answer that was just queued, in the background (= the door does not wait for the tab). Within the
    first `STARTUP_QUIET_SEC` of the backend it is left to the patrol, which starts after that."""
    if time.monotonic() < _quiet_until:
        return
    task = asyncio.create_task(deliver(key))
    _tasks.add(task)
    task.add_done_callback(_tasks.discard)


def waiting_reason(key: AnswerKey) -> dict:
    """What the answer waits for now: `{"reason": WORKING | NO_HOLDER | RETRY_LATER | QUEUED}`, and for `RETRY_LATER` also
    `retry_in_sec` (= whole seconds until it is tried again). A wait after a refusal that is over counts as none: the next
    look decides again."""
    due = _retry_after.get(key)
    if due is not None and (left := due[0] - time.monotonic()) > 0:
        return {"reason": RETRY_LATER, "retry_in_sec": math.ceil(left)}
    return {"reason": _last_waiting.get(key, QUEUED)}


def waiting_of(ticket: str, asked_ats: list[str]) -> dict[str, dict]:
    """What each answer of the ticket (= by its `asked_at`) that has not been delivered waits for, `waiting_reason`. An answer
    that is not in the queue (= its `delivered` line could not be written) waits for nothing and is left out."""
    keys = [AnswerKey(ticket, asked_at) for asked_at in asked_ats]
    return {key.asked_at: waiting_reason(key) for key in keys if answer_queue.contains(key)}


def waits_for(tab_id: str) -> bool:
    """Whether an answer of the operator's waits to be typed into the tab (= it holds the answered ticket)."""
    for key in answer_queue.keys():
        row = ticket_index.get(key.ticket)
        if row is not None and row.holder == tab_id:
            return True
    return False


async def on_stop(tab_id: str) -> None:
    """The tab's turn ended: deliver the answers waiting for it. Called from the `Stop` hook as a task, so the hook is not
    kept waiting."""
    try:
        for key in answer_queue.keys():
            row = ticket_index.get(key.ticket)
            if row is not None and row.holder == tab_id:
                await deliver(key)
    except asyncio.CancelledError:
        raise
    except Exception:
        logger.exception("ticket answer: delivering on the stop of session=%s failed", tab_id)


async def restore_queue() -> bool:
    """Queue again every answer the ticket files show was given and never delivered (= what the queue lost between the file
    being written and the queue: the answer is in the file first). → True when every ticket was read."""
    complete = True
    for ticket, row in list(ticket_index.rows().items()):
        try:
            folder = await ticket_places.folder_for(row.place_key)
        except HTTPException as error:
            logger.warning("ticket answer: the answers of id=%s were not looked for: %s", ticket, error.detail)
            complete = False
            continue
        entries = await asyncio.to_thread(ticket_file.read, folder, ticket)
        delivered = {entry.get("asked_at") for entry in entries if entry.get("kind") == ticket_entry.DELIVERED}
        for entry in entries:
            # an answer is keyed by the `asked_at` it answers, an overturn by the `decided_at` of its decision
            given_at = entry.get("asked_at") if entry.get("kind") == ticket_entry.ANSWERED else (
                entry.get("decided_at") if entry.get("kind") == ticket_entry.OVERTURNED else None)
            if isinstance(given_at, str) and given_at not in delivered:
                if answer_queue.add(AnswerKey(ticket, given_at)):
                    logger.info("ticket answer: id=%s asked_at=%s was queued again", ticket, given_at)
    return complete


async def patrol_once() -> None:
    """Look at every answer in the queue once, oldest first."""
    for key in answer_queue.keys():
        await deliver(key, from_patrol=True)


async def patrol_loop(interval_sec: float = PATROL_SEC) -> None:
    """Look over the queue every `interval_sec`, the first time `STARTUP_QUIET_SEC` after this starts."""
    global _quiet_until
    _quiet_until = time.monotonic() + STARTUP_QUIET_SEC
    logger.info("ticket answer patrol started (interval=%ds, quiet=%ds)", interval_sec, STARTUP_QUIET_SEC)
    restored = False
    try:
        await asyncio.sleep(STARTUP_QUIET_SEC)
        while True:
            try:
                if not restored:
                    restored = await restore_queue()
                await patrol_once()
            except asyncio.CancelledError:
                raise
            except BackendStopping:
                logger.info("ticket answer patrol: the backend is stopping; this look was left")
            except Exception:
                logger.exception("ticket answer patrol iteration failed")
            await asyncio.sleep(interval_sec)
    except asyncio.CancelledError:
        logger.info("ticket answer patrol cancelled")
        raise
