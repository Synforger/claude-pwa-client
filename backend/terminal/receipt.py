"""Getting a message into a tab and checking, once, that it was taken: the one path of every message the client types
for another sender (a tab, the client's own notice, Deck, another machine, an ask).

The message is typed (`pty_send`, which answers where the record stood in the lock of the typing: `pos`) and then
`confirm_taken` looks for its row in the record, after `pos` only, and answers a `Stage`. A row of the message is a
prompt row or the `enqueue` row of the message (Claude was answering and reads it at the turn's next break) whose words
without the envelope and tag line are those of the text (`confirm.wait_body_row`): the row of another message or of a
person's words typed in the meantime is not this one's, because the wait for the row is outside the lock of the typing.

When the row does not come, three things can be true: Claude is busy and has queued the text (normal), the record is
late, or Claude dropped the keys. They are not told apart, and the text is never typed again. The input box
(`runner.read_input_box`) is the one thing read: while the text, as typed, still waits in it, Enter is typed every
`ENTER_AGAIN_SEC`; a text in the box that does not begin as the message (a person's words half typed) gets no key at all.
At `CONFIRM_TOTAL_SEC` a message still waiting in the box is wiped, and `NOT_TYPED` is the answer only when the box
is seen empty; any other end is `MAYBE_TYPED`, which every caller reads by its own rule (`routes/agent_messages.py`).

A launch still starting is waited for before anything is typed (`input_ready.launching`): typing then would hand the
text to the launch's held messages (`first_message.hold_while_launching`). A tab with no claude at all is started by
the typing itself (`first_message.launch_with_first_message`): the text goes to the launch, as its first message or held
to be typed once the claude is up, and `pty_send` answers `launched`. From then on the launch owns the text and this
module only watches the record for it (`_taken_by_launch`): the record of a conversation that has not begun shows nothing
yet, and typing the text a second time put it into the new conversation twice.

A stop of the backend ends every wait here (`_internal/stop_signal.py`), since the responses that wait get 3 seconds
and these wait for a minute. `type_and_confirm` raises `StoppedBeforeTyping` when nothing of the text was typed yet (= the
sender may send it again), and `BackendStopping` once it was. A text held for a launch that is not yet handed to the
typing counts as not typed (`first_message.still_held`).

Used by `routes/agent_messages.py` (`deliver_staged`) and by `terminal/first_message.py` (the messages held for a launch).
"""
from __future__ import annotations

import asyncio
import enum
import logging
from collections.abc import Callable
from pathlib import Path
from typing import NamedTuple

from backend._internal.stop_signal import BackendStopping, is_stopping, until_stop
from backend.jsonl.jsonl_predicates import unwrap_pasted
from backend.permission_window import window_answer
from backend.permission_window.window_hold import HELD as WINDOW_HELD
from backend.permission_window.window_judgement import Caller, WindowInTheWay
from backend.terminal import input_ready
from backend.terminal.ansi_text import strip_ansi
from backend.terminal.confirm import CONFIRM_TIMEOUT_SEC, wait_body_row, wait_text_row
from backend.terminal.first_message import STOPPED_REASON, moved_to_window, still_held
from backend.terminal.pane_order import in_typing_order
from backend.terminal.prompt_detector import claude_tui_owns_screen
from backend.terminal.routes import pty_send
from backend.terminal.runner import (
    capture_pane_ansi_tail, jsonl_path_for_session, read_input_box, tmux_send_keys, wipe_input_line,
)

logger = logging.getLogger(__name__)

# How long a started claude gets to show its screen, and how often the pane is looked at.
SCREEN_WAIT_SEC = 20.0
SCREEN_LOOK_SEC = 1.0
# How long, after typing, the row of the message is waited for before the input box is looked at (= the confirmation of
# `pty_send` is part of it), how often a text left in the input gets Enter again, and how long the whole check lasts at
# most. A row later than this is not waited for: the callers read `DELIVERED` and `MAYBE_TYPED` alike but for the
# text left in the box, and the rows seen late in the records of 12-14 to 12-20 came after 18 and 24 seconds.
TAKEN_WAIT_SEC = 10.0
ENTER_AGAIN_SEC = 5.0
CONFIRM_TOTAL_SEC = 60.0
# How much of the typed message is looked for at the beginning of the input box, and what the TUI shows for a long paste
# it has not expanded.
HEAD_CHARS = 30
PASTE_PLACEHOLDER = "[Pasted text #"

# What `pty_send` answers with `ok: False` when it typed nothing into the pane (= the claude was not listening, the
# launch it needed could not be typed, or a window was open that does not keep what a command types).
NOTHING_TYPED_REASONS = ("not_ready", "launch_failed", "window_open")


class Stage(enum.Enum):
    """How far a message the client sent a tab got. Read as a truth value it says whether the tab took it, so that a
    caller that only asks "did it arrive" reads `DELIVERED` as true and every other stage as false."""
    DELIVERED = "delivered"
    NOT_TYPED = "not_typed"        # nothing is in the tab: sending again cannot arrive twice
    MAYBE_TYPED = "maybe_typed"    # the text may be in the tab (typed, and its row did not show, or the typing stopped part way)
    GATED = "gated"                # the client's own gate refused it: no account is clear for the tab, nothing was tried

    def __bool__(self) -> bool:
        return self is Stage.DELIVERED

    @property
    def counts_as_sent(self) -> bool:
        """Whether a request of the client's own (stop, carry on, limit lifted, a wake) is done with: it arrived, or it
        may have. Sending a request that may be in the tab again would make the tab do it twice, so only a stage that
        typed nothing (`NOT_TYPED`, `GATED`) leaves it to send again."""
        return self not in (Stage.NOT_TYPED, Stage.GATED)


class Taken(NamedTuple):
    """How far a typing got: its `stage`, and what `pty_send` answered (`result`: `held: "window"` when a window keeps the
    text, the reason when nothing was typed)."""
    stage: Stage
    result: dict

    @property
    def held(self) -> bool:
        """Whether a window keeps the text, to be typed when the window is gone (a stage `DELIVERED`)."""
        return bool(self.result.get("held"))


class StoppedBeforeTyping(BackendStopping):
    """The backend was asked to stop before any of the text was typed."""


def pane_text(session_id: str) -> str:
    """The tail of the tab's pane as plain text, empty when it cannot be read. Blocks."""
    return strip_ansi(capture_pane_ansi_tail(session_id) or "")


async def wait_for_claude_screen(session_id: str) -> bool:
    """Wait until the tab's pane ends in Claude's screen (= its input box and status bar). False when it does not within
    `SCREEN_WAIT_SEC`."""
    loop = asyncio.get_running_loop()
    deadline = loop.time() + SCREEN_WAIT_SEC
    while True:
        if claude_tui_owns_screen(await asyncio.to_thread(pane_text, session_id)):
            return True
        if loop.time() >= deadline:
            return False
        await asyncio.sleep(SCREEN_LOOK_SEC)


def input_waits_text(box: str | None, text: str) -> bool:
    """Whether the input box (`runner.read_input_box`, None when it cannot be read) holds the message `text` that was
    typed and not sent: the box begins with the beginning of the text, or is the placeholder the TUI shows for a long
    paste it did not expand. A box with other words in it (a person's half-typed words, a text Escape gave back) is not
    the message, and nothing is typed over it."""
    head = " ".join(unwrap_pasted(text).split())[:HEAD_CHARS]
    shown = " ".join((box or "").split())
    return bool(head) and (shown.startswith(head) or shown.startswith(PASTE_PLACEHOLDER))


def record_end(session_id: str) -> int:
    """How long the tab's record is now (0 when it has none): where what is typed next will be written after."""
    path = jsonl_path_for_session(session_id)
    try:
        return path.stat().st_size if path is not None else 0
    except OSError:
        return 0


async def deliver_to_woken(session_id: str, text: str, *, hold: bool = True, sender: str | None = None,
                           send_id: str | None = None, confirm: bool = True) -> Taken:
    """Type `text` into a tab that was just started and check that it was taken (`type_and_confirm`), once the launch in
    flight has ended. `NOT_TYPED` when that launch was given up. Raises `StoppedBeforeTyping` when the backend stops while
    the launch is waited for."""
    if input_ready.launching(session_id):
        try:
            launched = await until_stop(_wait_for_launch(session_id))
        except BackendStopping:
            raise StoppedBeforeTyping from None
        if not launched:
            return Taken(Stage.NOT_TYPED, {"ok": False, "reason": "launch_failed"})
    return await type_and_confirm(session_id, text, hold=hold, sender=sender, send_id=send_id, confirm=confirm)


async def type_and_confirm(session_id: str, text: str, *, hold: bool = True, sender: str | None = None,
                           send_id: str | None = None, confirm: bool = True) -> Taken:
    """Type `text` into the tab and check that it was taken (`confirm_taken`), the same for a tab that was running and one
    that was just started. `hold` says whether a window keeps the text or refuses it, as for `pty_send`; `sender` is the
    tab and `send_id` the screen's send to tell if a kept text does not arrive. `confirm` false (an ask, which the answer
    tells is read) answers `DELIVERED` as soon as the typing is. Raises `StoppedBeforeTyping` when the backend stops and
    nothing was typed, `BackendStopping` when it stops after the typing."""
    record = jsonl_path_for_session(session_id)
    start = record_end(session_id)
    result = await pty_send(session_id, {"text": text, "enter": True}, None, hold=hold, sender=sender, send_id=send_id)
    if not result.get("ok"):
        _raise_if_stopped(result)
        return Taken(Stage.NOT_TYPED if result.get("reason") in NOTHING_TYPED_REASONS else Stage.MAYBE_TYPED, result)
    if not confirm:
        return Taken(Stage.DELIVERED, result)
    # A typing that was not made in the lock of `_send_body` (a launch, a tab with no record) did not say where it began.
    result = {"record": str(record) if record is not None else None, "pos": start, **result}
    try:
        return await until_stop(confirm_taken(session_id, text, result))
    except BackendStopping:
        if still_held(result.get("hold_id")):
            raise StoppedBeforeTyping from None     # the launch holds the text and the stop ends the hold: nothing was typed
        raise


def _raise_if_stopped(result: dict) -> None:
    """Raise what a stop of the backend makes of a typing that answered `ok: False`. `STOPPED_REASON` is a launch typed
    whose message was not kept: the launch may carry the text, so it is `BackendStopping`. A reason that typed nothing,
    while the backend stops, is `StoppedBeforeTyping`. Any other answer is the caller's to refuse."""
    if result.get("reason") == STOPPED_REASON:
        raise BackendStopping
    if result.get("reason") in NOTHING_TYPED_REASONS and is_stopping():
        raise StoppedBeforeTyping


async def _wait_for_launch(session_id: str) -> bool:
    """Wait for the launch in flight to end and for the screen of its claude. False when the launch was given up."""
    if not await input_ready.wait_launched(session_id):
        logger.warning("receipt: the launch was given up before the message could be typed session=%s", session_id)
        return False
    await wait_for_claude_screen(session_id)
    return True


async def confirm_taken(session_id: str, text: str, result: dict) -> Taken:
    """Check, once, that `text` which `pty_send` typed (`result` is its answer, with `ok`) was taken, and say how far it got.

    `result` says where to look: `held` (a window keeps the text), `deduped` and `confirmed: True` (the typing saw the row)
    are answered `DELIVERED` at once; `launched` is the launch's to deliver (`_taken_by_launch`); otherwise the record
    `record` is read after `pos` (see the module docstring), the row waited for `TAKEN_WAIT_SEC`, then the input box looked
    at every `ENTER_AGAIN_SEC` until `CONFIRM_TOTAL_SEC` after the typing. The text is never typed again.

    | row after `pos` | input box | does | answers |
    |---|---|---|---|
    | within the first wait | not looked at | nothing | `DELIVERED` |
    | before the end | begins with the text | Enter every `ENTER_AGAIN_SEC` while it does | `DELIVERED` |
    | before the end | empty, or other words | nothing, waits for the row | `DELIVERED` |
    | none at the end | begins with the text | wipes the box and looks again | `NOT_TYPED` if seen empty, else `MAYBE_TYPED` |
    | none at the end | empty, or other words | nothing | `MAYBE_TYPED` |
    """
    if result.get("held") or result.get("deduped") or result.get("confirmed"):
        return Taken(Stage.DELIVERED, result)
    record = Path(result["record"]) if result.get("record") else None
    if result.get("launched"):
        return await _taken_by_launch(session_id, record, result.get("pos", 0), text, result)
    pos = result.get("pos", 0)

    def follow() -> Path | None:
        return jsonl_path_for_session(session_id)

    loop = asyncio.get_running_loop()
    deadline = loop.time() + CONFIRM_TOTAL_SEC - CONFIRM_TIMEOUT_SEC      # `pty_send` has waited for the row already
    if await wait_body_row(record, pos, TAKEN_WAIT_SEC - CONFIRM_TIMEOUT_SEC, text, follow=follow):
        return Taken(Stage.DELIVERED, result)
    check = window_answer.check_before_typing(session_id, Caller.MESSAGE, releasing=True)
    while loop.time() < deadline:
        if await _input_waits(session_id, text):
            logger.info("receipt: the message waits in the input, sending Enter session=%s", session_id)
            try:
                await in_typing_order(session_id, lambda: (check(), tmux_send_keys(session_id, enter=True))[1])
            except WindowInTheWay:
                logger.info("receipt: a window is open, no Enter for the message session=%s", session_id)
        if await wait_body_row(record, pos, min(ENTER_AGAIN_SEC, max(deadline - loop.time(), 0.0)), text, follow=follow):
            return Taken(Stage.DELIVERED, result)
    return Taken(await _stage_without_row(session_id, text, check), result)


async def _input_waits(session_id: str, text: str) -> bool:
    return input_waits_text(await asyncio.to_thread(read_input_box, session_id), text)


async def _stage_without_row(session_id: str, text: str, check: Callable[[], None]) -> Stage:
    """The stage of a text whose row did not come in `CONFIRM_TOTAL_SEC`. A text that still waits in the input is wiped,
    so that it does not go in with the next Enter on top of the sender's second send: `NOT_TYPED` when the box is then
    seen empty. Any other state of the box (the text is not there, it could not be wiped, it could not be read) is
    `MAYBE_TYPED`."""
    if not await _input_waits(session_id, text):
        logger.warning("receipt: the message did not show in the record in %.0fs session=%s", CONFIRM_TOTAL_SEC, session_id)
        return Stage.MAYBE_TYPED
    logger.warning("receipt: the message was not taken in %.0fs, clearing it from the input session=%s", CONFIRM_TOTAL_SEC,
                   session_id)
    try:
        await in_typing_order(session_id, lambda: (check(), wipe_input_line(session_id))[1])
    except WindowInTheWay:
        logger.info("receipt: a window is open, the message is left in the input session=%s", session_id)
        return Stage.MAYBE_TYPED
    box = await asyncio.to_thread(read_input_box, session_id)
    return Stage.NOT_TYPED if box is not None and not box.strip() else Stage.MAYBE_TYPED


async def _taken_by_launch(session_id: str, record: Path | None, initial_pos: int, text: str, result: dict) -> Taken:
    """Watch for `text`, which the typing handed to the tab's launch (= its first message, or held to be typed once the
    claude is up: both are the launch's to type, and a second typing would deliver it twice). `DELIVERED` when the record
    shows the text itself (= not the envelope a tier tab starts with), also when the held text was kept by a window instead
    (`hold_id` names it: `Taken.held`); `MAYBE_TYPED` when the launch was given up, or the text did not come within the
    screen wait and the check. `record` and `initial_pos` are where the tab's record stood before the typing (= None
    while the conversation has not begun)."""
    hold_id = result.get("hold_id")
    kept = Taken(Stage.DELIVERED, {"ok": True, "held": WINDOW_HELD})
    if not await input_ready.wait_launched(session_id):
        logger.warning("receipt: the launch was given up before the message was taken session=%s", session_id)
        return kept if moved_to_window(hold_id) else Taken(Stage.MAYBE_TYPED, result)
    if await wait_text_row(record, initial_pos, SCREEN_WAIT_SEC + CONFIRM_TOTAL_SEC, text,
                           follow=lambda: jsonl_path_for_session(session_id)):
        return Taken(Stage.DELIVERED, result)
    return kept if moved_to_window(hold_id) else Taken(Stage.MAYBE_TYPED, result)
