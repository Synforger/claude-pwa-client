"""Type one text into a tab whose agent takes asks, and give back the last answer of that turn. Called by `routes/ask.py`.

An ask is a program's question to a Claude Code tab it uses as its model. The text goes in as plain input (= no
envelope, unlike a message from another tab), and the answer is what the `Stop` hook says the turn ended with. Plain
input is what the operator's own words look like, so only an agent with `"ask": true` in the client's configuration
takes asks: a tab set up for a program, not one an agent works in.

A turn that hits a usage limit ends without a `Stop`: the record is watched for it (`limit_watch.py`), and the ask
answers `ask_held` at once instead of waiting out its time.

A stop of the backend ends the ask at once, with nothing more typed: `ask_not_ready` before the question's typing began,
`ask_unconfirmed` from there on. An answer or a limit that is there already wins.

An ask can first open another conversation in the tab: `resume` types `/resume <id>` and waits for that conversation's
`SessionStart`, `fork` then types `/branch` and waits for the new conversation's (= the question goes into a branch,
and the conversation it came from stays as it was).

`ask_stream` is the same ask that also hands on the answer while the turn runs: what Claude Code has drawn of it on the
screen (`screen_watch.py`), then the `Stop` hook's answer. It fails before the typing as `ask` does, and after it as an
event of the stream.

A caller that closes its connection has stopped waiting, so its question is stopped too (= the next ask is not refused
for a turn nobody reads): before the typing the preparation is cancelled and nothing is typed; from the typing on,
Escape is pressed once, unless the turn has ended already (= an answer, a usage limit or an interruption). The caller's
connection is asked once a second (`gone`: `request.is_disconnected` of the door); a stream that has begun is told by its
response when it ends (`AskStream.caller_left`). At the same look an answer, a limit and a stop of the backend win over
the caller's leaving, which wins over the time running out.
"""
from __future__ import annotations

import asyncio
import logging
import time
from collections import Counter
from collections.abc import AsyncIterator, Awaitable, Callable, Iterator
from contextlib import asynccontextmanager, contextmanager
from datetime import datetime
from typing import NamedTuple, NoReturn

from fastapi import HTTPException

from backend._common.errors import raise_error
from backend.account_hold import hold_mail
import backend.jsonl.jsonl_watcher as jsonl_watcher
from backend.ask import limit_watch, screen_watch, turn_waiters
from backend.routes.agent_messages import deliver_message, resolve_receiver, wake_tab
from backend.routes.overview import busy_reason
from backend.terminal.pty_discover import claude_in_pane
from backend.terminal.routes import VOICE_INTERRUPT_WAIT_SEC, pty_send, wait_stop_cleared
from backend.terminal.session_resolver import takes_asks

logger = logging.getLogger(__name__)

DEFAULT_TIMEOUT_SEC = 180.0
MAX_TIMEOUT_SEC = 3600.0
#: How long a `/clear` gets to open the new conversation (= the `SessionStart` hook comes within a second or two)
CLEAR_WAIT_SEC = 30.0
CLEAR_COMMAND = "/clear"
#: How long a `/resume` or a `/branch` gets to open its conversation (= measured at about one and about four seconds)
RESUME_WAIT_SEC = 30.0
RESUME_COMMAND = "/resume"
BRANCH_COMMAND = "/branch"

#: `params.reason` of an ask that the backend's stop ended
STOP_REASON = "backend_stopping"

#: How long an Escape pressed for a caller that left gets to be taken by Claude Code (= the time of a voice's interrupt)
ASK_ESCAPE_WAIT_SEC = VOICE_INTERRUPT_WAIT_SEC
#: How often the caller's connection is asked while an ask waits (= as often as the record is read, `limit_watch.POLL_SEC`)
CALLER_POLL_SEC = 1.0
#: The status of the answer to a caller that left (= nobody reads it: the code of a request the client closed)
CALLER_LEFT_STATUS = 499

#: Whether the caller's connection is closed (= `Request.is_disconnected` of the door)
CallerGone = Callable[[], Awaitable[bool]]

#: The failures of the delivery shared with the messages between tabs (`routes/agent_messages.py`), as the asker's
#: codes. Any other code of that door (`agent_message_unconfirmed` included) means the text may have been typed:
#: `ask_unconfirmed`.
_DELIVERY_CODES: dict[str, tuple[int, str]] = {
    "agent_message_receiver_not_running": (409, "ask_not_ready"),
    "agent_message_receiver_not_ready": (409, "ask_not_ready"),
    "agent_message_not_sent": (409, "ask_not_ready"),
    "agent_message_unknown_receiver": (404, "ask_unknown_tab"),
    "agent_message_ambiguous_receiver": (409, "ask_ambiguous_tab"),
    "agent_message_api_tab": (403, "ask_not_allowed"),
}


class _Turn(NamedTuple):
    """An ask whose text is typed: the tab, the text, its wait, the answer it expects and where its record began."""
    session_id: str
    text: str
    waiter: turn_waiters.TurnWaiter
    answer: asyncio.Future[str]
    since: limit_watch.RecordMark
    pasted_before: Counter[str] | None = None


class _Ready(NamedTuple):
    """A tab ready for the question: whether its claude was started or cleared for it, and where the turn begins."""
    woke: bool
    cleared: bool
    since: limit_watch.RecordMark
    pasted_before: Counter[str] | None


class AskStream(NamedTuple):
    """What `ask_stream` hands to its door: the events of the turn, and what the door calls when the response that carries
    them is over (= the caller left, or everything was sent; it only sets an event, so it is safe in any state)."""
    events: AsyncIterator[dict]
    caller_left: Callable[[], None]


async def ask(to: str, text: str, *, fresh: bool = False, resume: str | None = None, fork: bool = False,
              timeout_sec: float = DEFAULT_TIMEOUT_SEC, gone: CallerGone | None = None) -> dict:
    """Ask the tab `to` (= its id or name) `text` and wait for the turn's last answer.

    `fresh` types `/clear` first, so the turn sees nothing of the asks before it. `resume` (a Claude Code conversation's
    id) opens that conversation first, and `fork` with it opens a branch of it, so the turn goes on in the branch. The
    caller has checked that they are not asked for together with `fresh` (= `routes/ask.py`). A turn that has not ended within
    `timeout_sec` of the typing is stopped (= Escape), so that the tab is free for the next ask. A turn that a usage
    limit ended answers `ask_held` with the limit's text; its question stays in the conversation. A caller whose
    connection `gone` finds closed is answered `ask_caller_left` (= to nobody) after its turn was stopped.
    → `{"ok": True, "id": <tab id>, "answer": <text>, "session": <the id of the conversation the turn was in, or None>}`;
    failures are HTTP errors with an `ask_*` code."""
    turn = await _start(to, text, fresh=fresh, resume=resume, fork=fork, gone=gone)
    try:
        answer = await _wait(turn, timeout_sec, gone)
    finally:
        turn_waiters.stop_waiting(turn.session_id, turn.waiter)
    return {"ok": True, "id": turn.session_id, "answer": answer, "session": turn.waiter.claude_session_id}


async def ask_stream(to: str, text: str, *, fresh: bool = False, resume: str | None = None, fork: bool = False,
                     timeout_sec: float = DEFAULT_TIMEOUT_SEC, gone: CallerGone | None = None) -> AskStream:
    """Ask as `ask` does, and give the events of the turn as it runs. Everything up to the typing is done when this
    returns (= `gone` is asked until then), and fails as an HTTP error as in `ask`; the iterator then yields

    - `{"type": "partial", "text": <the answer so far, as the screen shows it>}` whenever it changed,
    - and last either `{"type": "final", "text": <the Stop hook's answer>, "session": <Claude's session id or None>}`
      or `{"type": "error", "code": "ask_*", "message": ...}` (= the failures `ask` raises after the typing).

    The tab's wait ends with the turn (= its answer, its failure, its time, or the caller's leaving), whether the
    iterator is read or not: closing the iterator does not end it, the door's `caller_left` does."""
    turn = await _start(to, text, fresh=fresh, resume=resume, fork=fork, read_screen=True, gone=gone)
    partials: asyncio.Queue[str] = asyncio.Queue()
    watching = asyncio.ensure_future(screen_watch.watch(turn.session_id, turn.text, partials.put_nowait,
                                                        turn.pasted_before))
    waiting = asyncio.ensure_future(_wait(turn, timeout_sec))
    waiting.add_done_callback(lambda done: _release(turn, done, watching))
    return AskStream(_events(turn, partials, waiting), turn.waiter.leave)


async def _start(to: str, text: str, *, fresh: bool, resume: str | None, fork: bool, read_screen: bool = False,
                 gone: CallerGone | None = None) -> _Turn:
    """Everything an ask does up to the typing; `read_screen` notes the placeholders on the screen right before it (=
    for `ask_stream`). → the turn, whose wait the caller ends; a failure ends it here. The caller leaving during it
    ends it (`_type_text`)."""
    with _as_ask_error(to):
        session_id = resolve_receiver(to)
    if not takes_asks(session_id):
        raise_error(403, "ask_not_allowed",
                    f"このタブのエージェントは聞かれる設定 (= \"ask\": true) を持っていません: {session_id}", id=session_id)
    if turn_waiters.is_stopping():
        _not_asked_by_stop(session_id)
    waiter = turn_waiters.start_waiting(session_id)
    if waiter is None:
        _refuse_in_progress(session_id)
    try:
        async with _watching_caller(waiter, gone):
            return await _type_text(session_id, text, waiter, fresh=fresh, resume=resume, fork=fork,
                                    read_screen=read_screen)
    except BaseException:
        turn_waiters.stop_waiting(session_id, waiter)
        raise


async def _type_text(session_id: str, text: str, waiter: turn_waiters.TurnWaiter, *, fresh: bool, resume: str | None,
                     fork: bool, read_screen: bool = False) -> _Turn:
    try:
        ready = await waiter.until_stop(waiter.until_left(_prepare(session_id, waiter, fresh=fresh, resume=resume,
                                                                   fork=fork, read_screen=read_screen)))
    except turn_waiters.BackendStopping:
        _not_asked_by_stop(session_id)
    except turn_waiters.CallerLeft:
        await _left_before_typing(session_id, waiter)
    if waiter.stopped.is_set():
        _not_asked_by_stop(session_id)
    if waiter.left.is_set():
        await _left_before_typing(session_id, waiter)
    answer = turn_waiters.expect_answer(waiter)
    waiter.typed_at = time.time()
    try:
        with _as_ask_error(session_id):
            # from here the text goes in to its Enter, whether the caller leaves or not (= `_wait` stops the turn). The
            # record is not checked for it: the answer of the turn tells that it arrived, or the wait runs out.
            await waiter.until_stop(deliver_message(session_id, text, ready.woke and not ready.cleared, confirm=False))
    except turn_waiters.BackendStopping:
        _unconfirmed_by_stop(session_id)
    logger.info("ask: typed %d chars into session=%s fresh=%s resume=%s fork=%s", len(text), session_id, ready.cleared,
                resume, fork)
    return _Turn(session_id, text, waiter, answer, ready.since, ready.pasted_before)


async def _prepare(session_id: str, waiter: turn_waiters.TurnWaiter, *, fresh: bool, resume: str | None, fork: bool,
                   read_screen: bool) -> _Ready:
    """Make the tab ready for the question, which is not typed here: cancelling this leaves nothing asked."""
    if await asyncio.to_thread(hold_mail.no_account_clear, session_id):
        raise_error(409, "ask_held", "このタブは口座の止める線で止まっていて、 動ける口座がありません。 何も聞いていません",
                    id=session_id, reason="account_hold")
    with _as_ask_error(session_id):
        woke = await wake_tab(session_id)
    # A tab with no claude yet starts a new conversation with the text itself: there is nothing to clear.
    cleared = fresh and await asyncio.to_thread(claude_in_pane, session_id)
    # read after the look at the pane: a turn may begin during it
    if (busy := busy_reason(session_id)) is not None:
        _refuse(409, "ask_tab_busy", "このタブは別の仕事の途中です。 何も聞いていません。 終わってから聞いてください", session_id,
                reason=busy)
    if cleared:
        await _open_conversation(session_id, waiter, CLEAR_COMMAND, lambda opened: True, CLEAR_WAIT_SEC)
    if resume is not None:
        await _open_resumed(session_id, waiter, resume, fork)
    since = await asyncio.to_thread(limit_watch.mark, session_id)
    pasted_before = await asyncio.to_thread(screen_watch.read_pasted_counts, session_id) if read_screen else None
    return _Ready(woke, cleared, since, pasted_before)


async def _wait(turn: _Turn, timeout_sec: float, gone: CallerGone | None = None) -> str:
    """Wait for the turn's last answer, up to `timeout_sec` after the typing. → the answer; failures are HTTP errors.
    The caller leaving (= `gone`, or `waiter.leave` from the door) stops the turn: `_stop_for_caller`."""
    session_id, since = turn.session_id, turn.since
    logger.info("ask: waiting up to %.0fs for the answer in session=%s", timeout_sec, session_id)
    limit = asyncio.ensure_future(limit_watch.wait_for_limit(session_id, since))
    stopping = asyncio.ensure_future(turn.waiter.stopped.wait())
    leaving = asyncio.ensure_future(turn.waiter.left.wait())
    try:
        async with _watching_caller(turn.waiter, gone):
            done, _ = await asyncio.wait({turn.answer, limit, stopping, leaving}, timeout=timeout_sec,
                                         return_when=asyncio.FIRST_COMPLETED)
    finally:
        limit.cancel()
        stopping.cancel()
        leaving.cancel()
    if limit in done:
        await _held_by_limit(turn, limit.result())
    if turn.answer in done:
        return await _answered(turn)
    if stopping in done:
        # The watch reads once a second: look once more, or a limit's booked continuation would be left to run.
        end = await asyncio.to_thread(limit_watch.read_turn, session_id, since)
        if end.limit_message is not None:
            await _held_by_limit(turn, end.limit_message)
        _unconfirmed_by_stop(session_id)
    if leaving in done:
        return await _stop_for_caller(turn)
    stopped = await _stop_the_turn(session_id)
    logger.warning("ask: no answer within %.0fs in session=%s; turn stopped=%s", timeout_sec, session_id, stopped)
    raise_error(504, "ask_timeout",
                f"{timeout_sec:.0f} 秒以内に答えが終わりませんでした。 "
                + ("そのターンは止めました" if stopped else "そのターンを止められませんでした"),
                id=session_id)
    raise AssertionError("unreachable")


async def _answered(turn: _Turn) -> str:
    """The turn's answer is there (= its `Stop`): give it, unless the record says the turn ended in a usage limit."""
    end = await limit_watch.settled_turn(turn.session_id, turn.since)
    if end.limit_message is not None:
        await _held_by_limit(turn, end.limit_message)
    return turn.answer.result()


async def _stop_for_caller(turn: _Turn) -> str:
    """The caller left while its turn runs (= the text is typed): press Escape once and wait for Claude Code to take it,
    so that the tab is free for the next ask. No Escape when the turn has ended: an answer or a usage limit (= its
    continuation is cancelled, as for a caller that stayed) or an interruption of the turn. → the answer, when there is
    one; otherwise it raises `ask_caller_left`."""
    session_id = turn.session_id
    end = await asyncio.to_thread(limit_watch.read_turn, session_id, turn.since)
    if end.limit_message is not None:
        await _held_by_limit(turn, end.limit_message)
    if turn.answer.done():
        return await _answered(turn)
    escape = "not_needed"
    if not end.is_interrupted:
        escape = "pressed" if await _stop_the_turn(session_id) else "failed"
    _caller_left(session_id, "typed", escape)


def _release(turn: _Turn, waiting: asyncio.Future[str], watching: asyncio.Future[None]) -> None:
    """The turn's wait is over (= answered, failed, timed out or cancelled): stop reading the screen and free the tab
    for the next ask. A failure is the stream's last event (`_end_event`), so it is only taken off the task here."""
    watching.cancel()
    turn_waiters.stop_waiting(turn.session_id, turn.waiter)
    if not waiting.cancelled():
        waiting.exception()


async def _events(turn: _Turn, partials: asyncio.Queue[str], waiting: asyncio.Future[str]) -> AsyncIterator[dict]:
    """The events of `ask_stream`: a partial each time the screen's answer changes, then the end of the turn. Closing
    the iterator early leaves the wait alone: the turn is stopped by `_stop_for_caller`, which the response's end
    asks for (= `AskStream.caller_left`) and which an iterator's cleanup could not run (it is cancelled at each await)."""
    next_partial: asyncio.Future[str] | None = None
    try:
        while not waiting.done():
            next_partial = next_partial or asyncio.ensure_future(partials.get())
            await asyncio.wait({next_partial, waiting}, return_when=asyncio.FIRST_COMPLETED)
            if next_partial.done():
                yield {"type": "partial", "text": next_partial.result()}
                next_partial = None
        yield _end_event(turn, waiting)
    finally:
        if next_partial is not None and not next_partial.done():
            next_partial.cancel()


def _end_event(turn: _Turn, waiting: asyncio.Future[str]) -> dict:
    """The last event of a stream: the answer, or the failure `ask` would have raised."""
    try:
        return {"type": "final", "text": waiting.result(), "session": turn.waiter.claude_session_id}
    except HTTPException as error:
        detail = error.detail if isinstance(error.detail, dict) else {}
        event = {"type": "error", "code": str(detail.get("code") or "ask_unconfirmed"),
                 "message": str(detail.get("message") or error.detail)}
        if detail.get("params"):
            event["params"] = detail["params"]
        return event


async def _held_by_limit(turn: _Turn, limit_message: str) -> None:
    """Answer the ask whose turn a usage limit ended, after cancelling the continuation Claude Code booked (= the
    program asks again; the tab carrying on by itself at the reset would take that ask's `Stop`). Always raises."""
    session_id, since = turn.session_id, turn.since
    cancelled = await limit_watch.cancel_continuation(session_id, since, lambda: _press_escape(session_id),
                                                      turn.waiter.stopped.is_set)
    logger.warning("ask: usage limit in session=%s after %.1fs; continuation cancelled=%s", session_id,
                   time.time() - since.typed_at, cancelled)
    raise_error(409, "ask_held",
                f"このタブの口座が使用量の上限に当たり、 ターンは答えずに終わりました ({limit_message})。 "
                "問いは会話に残っています。 上限が戻ってから --fresh で聞き直してください",
                id=session_id, reason="limit_stop", limit_message=limit_message, continuation_cancelled=cancelled)


def _not_asked_by_stop(session_id: str) -> NoReturn:
    _log_refusal(session_id, "ask_not_ready", STOP_REASON)
    raise_error(409, "ask_not_ready",
                "backend が止まる所です。 何も聞いていません。 backend の起動を待ってから聞き直してください",
                id=session_id, reason=STOP_REASON)
    raise AssertionError("unreachable")


def _unconfirmed_by_stop(session_id: str) -> NoReturn:
    logger.info("ask: the backend is stopping; the question may go on in session=%s", session_id)
    raise_error(500, "ask_unconfirmed",
                "backend が止まる所なので、 答えを待てません。 文はタブに届いているかもしれず、 ターンは続きます。 "
                "聞き直す前に、 タブの会話を確かめてください",
                id=session_id, reason=STOP_REASON)
    raise AssertionError("unreachable")


def _refuse(status: int, code: str, message: str, session_id: str, *, reason: str, **params) -> NoReturn:
    """Refuse the ask with `code` (= `ask_in_progress`, `ask_tab_busy` or `ask_not_ready`), and leave the reason in the
    log: the answer to the program says what to do next, the log says what the backend saw."""
    _log_refusal(session_id, code, reason)
    raise_error(status, code, message, id=session_id, **params)
    raise AssertionError("unreachable")


def _log_refusal(session_id: str, code: str, reason: str) -> None:
    logger.info("ask: refused session=%s code=%s reason=%s", session_id, code, reason)


def _refuse_in_progress(session_id: str) -> NoReturn:
    """The tab has another ask's wait: the reason names when that ask typed its question."""
    other = turn_waiters.waiter_of(session_id)
    typed_at = other.typed_at if other is not None else None
    typed = datetime.fromtimestamp(typed_at).isoformat(timespec="seconds") if typed_at is not None else "not_typed_yet"
    _refuse(409, "ask_in_progress", f"このタブには別の問いの答えを待っています。 答えが返ってから聞いてください: {session_id}",
            session_id, reason=f"another_ask_waits(typed_at={typed})")


@asynccontextmanager
async def _watching_caller(waiter: turn_waiters.TurnWaiter, gone: CallerGone | None) -> AsyncIterator[None]:
    """While the block runs, ask `gone` once a second and say it to the wait (= `waiter.leave`) when the caller's
    connection is closed. Without `gone` the door tells (= a stream that has begun)."""
    watching = asyncio.ensure_future(_watch_caller(waiter, gone)) if gone is not None else None
    try:
        yield
    finally:
        if watching is not None:
            watching.cancel()


async def _watch_caller(waiter: turn_waiters.TurnWaiter, gone: CallerGone) -> None:
    """Ask `gone` until it says the caller left. A check that fails stops the watching and nothing else: the ask goes
    on as one whose caller stays."""
    try:
        while not await gone():
            await asyncio.sleep(CALLER_POLL_SEC)
    except Exception:
        logger.warning("ask: the caller's connection could not be checked; the ask goes on", exc_info=True)
        return
    waiter.leave()


async def _left_before_typing(session_id: str, waiter: turn_waiters.TurnWaiter) -> NoReturn:
    """The caller left before the text was typed (= the preparation is cancelled): nothing is asked. A `/resume` or
    `/branch` that was typed left its search on the screen, so that one Escape closes it."""
    if waiter.stopped.is_set():
        _not_asked_by_stop(session_id)
    escape = "not_needed"
    if waiter.selection_open:
        escape = "pressed" if await _press_escape(session_id) else "failed"
    _caller_left(session_id, "before_typing", escape)


def _caller_left(session_id: str, stage: str, escape: str) -> NoReturn:
    logger.info("ask: the caller left session=%s stage=%s escape=%s", session_id, stage, escape)
    raise_error(CALLER_LEFT_STATUS, "ask_caller_left", "呼び手の接続が切れたので、 この問いを止めました", id=session_id,
                stage=stage)
    raise AssertionError("unreachable")


async def _stop_the_turn(session_id: str) -> bool:
    """Stop the turn the ask typed (= for a time that ran out or a caller that left): press Escape once and wait, up to
    `ASK_ESCAPE_WAIT_SEC`, until Claude Code has taken it, so that the next ask finds the tab free. → whether the key went in."""
    pressed = await _press_escape(session_id)
    if pressed:
        await wait_stop_cleared(session_id, ASK_ESCAPE_WAIT_SEC)
    return pressed


async def _press_escape(session_id: str) -> bool:
    """Press Escape in the tab. → whether the key went in."""
    return bool((await pty_send(session_id, {"key": "Escape"}, None)).get("ok"))


async def _open_resumed(session_id: str, waiter: turn_waiters.TurnWaiter, resume: str, fork: bool) -> None:
    """Open the conversation `resume` in the tab, and with `fork` a branch of it: type `/resume <id>` (not when the tab is
    in that conversation already: Claude Code has nothing to open then) and `/branch`, each waiting for the `SessionStart`
    of the conversation it opens. A conversation that does not open ends the ask: nothing was asked."""
    if not await asyncio.to_thread(claude_in_pane, session_id):
        _refuse(409, "ask_not_ready", "このタブには Claude が居ないので、 会話を開けません。 何も聞いていません。 "
                "--resume を付けずに 1 度聞いて Claude を起動してから聞き直してください", session_id, reason="no_claude_to_resume")
    if _conversation_of(session_id) != resume:
        await _open_conversation(session_id, waiter, f"{RESUME_COMMAND} {resume}", lambda opened: opened == resume,
                                 RESUME_WAIT_SEC, escape=True)
    if fork:
        await _open_conversation(session_id, waiter, BRANCH_COMMAND, lambda opened: opened not in (None, resume),
                                 RESUME_WAIT_SEC, escape=True)


def _conversation_of(session_id: str) -> str | None:
    """The id of the conversation the tab is in (= the record the tab's last hook said it writes)."""
    record = jsonl_watcher.get_jsonl_for(session_id)
    return record.stem if record is not None else None


async def _open_conversation(session_id: str, waiter: turn_waiters.TurnWaiter, command: str,
                             accept: Callable[[str | None], bool], wait_sec: float, *, escape: bool = False) -> None:
    """Type `command` and wait for the `SessionStart` of the conversation it opens (= the id `accept` takes). When none
    opens, `escape` presses Escape once, so that the search a `/resume` of an unknown id leaves open does not stay on the
    tab's screen. Failures are `ask_not_ready`."""
    after = len(waiter.openings)
    # set before the typing and kept when this is cancelled: a caller that leaves then has the search closed (= `_left_before_typing`)
    waiter.selection_open = escape
    result = await pty_send(session_id, {"text": command, "enter": True}, None)
    if not result.get("ok"):
        _refuse(409, "ask_not_ready", f"{command.split()[0]} を打てませんでした。 何も聞いていません。 もう一度聞いてください",
                session_id, reason="command_not_typed", command=command)
    opened = await waiter.wait_opening(after, accept, wait_sec)
    waiter.selection_open = False
    if not opened:
        if escape:
            await _press_escape(session_id)
        _refuse(409, "ask_not_ready",
                f"{command.split()[0]} の後、 {wait_sec:.0f} 秒以内に会話が開きませんでした。 何も聞いていません。 "
                "もう一度聞いてください", session_id, reason="conversation_not_opened", command=command)


@contextmanager
def _as_ask_error(session_id: str) -> Iterator[None]:
    """Give a failure of the shared delivery the asker's code (= the message stays: it says what to do next). `session_id`
    is the tab (= or what the program called it, before it is resolved) the refusal's log line names."""
    try:
        yield
    except HTTPException as error:
        detail = error.detail if isinstance(error.detail, dict) else {}
        code = str(detail.get("code") or "")
        if not code.startswith("agent_message_"):
            raise
        status, ask_code = _DELIVERY_CODES.get(code, (500, "ask_unconfirmed"))
        if ask_code == "ask_not_ready":
            _refuse(status, ask_code, str(detail.get("message", "")), session_id, reason=code, cause=code)
        raise_error(status, ask_code, str(detail.get("message", "")), cause=code)
