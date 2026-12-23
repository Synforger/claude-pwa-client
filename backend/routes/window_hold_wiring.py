"""Gives `permission_window/window_hold.py` what it types, looks and tells with, and the one line the client tells another tab
when a message it kept for it did not arrive.

The kept messages are typed through `pty_send` as the messages of a person or another tab they are (`hold`, and `releasing`
so that a window that opened again keeps them where they were). A sender that is another tab is told in one line, as the
client's own notice (the first line is the one the client's notices begin with); a sender that sleeps with no account
clear to run on is told when one is (the notice is kept for it, as `account_hold/hold_mail.py` keeps a fact), and a
sender that is gone is not told.

Used by `main.py` (imported once, at the start).
"""
from __future__ import annotations

import asyncio
import logging

import backend.jsonl.jsonl_watcher as jsonl_watcher
from backend._common.state import sessions_meta
from backend.jsonl.jsonl_predicates import CLIENT_NOTICE_OPENING
from backend.permission_window import window_hold
from backend.permission_window.window_hold import NOT_TAKEN, NO_CLAUDE, OTHER_CONVERSATION, Wiring
from backend.terminal.pty_discover import claude_in_pane
from backend.terminal.routes import pty_send

logger = logging.getLogger(__name__)

TAG = "message-not-delivered"
# The reason of a message kept for a tab that no account was clear for, which the tab did not take when one was.
KEPT_NOT_TAKEN = "kept_not_taken"
# The reason of a message kept for such a tab that was typed again and again and never showed in the tab's record.
KEPT_UNCONFIRMED = "kept_unconfirmed"
# How much of the text is quoted to the sender, so that it can tell which message it was.
QUOTE_CHARS = 60
_WHY = {
    NO_CLAUDE: "no claude runs in that tab any more",
    OTHER_CONVERSATION: "that tab is in another conversation now",
    NOT_TAKEN: "the tab did not take it when the window was gone",
    KEPT_NOT_TAKEN: "the tab did not take it in the half hour it was kept for",
    KEPT_UNCONFIRMED: "it was typed into the tab three times and its row never showed in the tab's conversation",
}


async def _type_kept(session_id: str, text: str, sender_tab: str | None, voice: str | None) -> dict:
    """Type a kept message the way it was sent (a message of a person or another tab), once."""
    return await pty_send(session_id, {"text": text, "enter": True}, None, hold=True, sender=sender_tab, releasing=True,
                          voice=voice)


def _conversation_of(session_id: str) -> str | None:
    record = jsonl_watcher.get_jsonl_for(session_id)
    return record.stem if record is not None else None


async def _tab_has_claude(session_id: str) -> bool:
    return await asyncio.to_thread(claude_in_pane, session_id)


def not_delivered_envelope(receiver_title: str, text: str, reason: str) -> str:
    """The notice a tab gets when a message of its own, kept for `receiver_title` (while a window was open on it, or
    while no account was clear for it to run on: `KEPT_NOT_TAKEN`), did not arrive, or (`KEPT_UNCONFIRMED`) was typed and
    may have arrived."""
    quoted = " ".join(text.split())[:QUOTE_CHARS].replace('"', "'")
    if reason == KEPT_UNCONFIRMED:
        return (f'{CLIENT_NOTICE_OPENING}\n<{TAG} to="{receiver_title.replace(chr(34), chr(39))}" reason="{reason}">\n'
                f'The message that begins "{quoted}" was kept for that tab and may have arrived: {_WHY[reason]}. '
                "It was not typed again. Check that tab's conversation before sending it again.\n"
                f"</{TAG}>")
    kept = "was kept for that tab" if reason == KEPT_NOT_TAKEN else "was kept while a window was open on that tab"
    return (f'{CLIENT_NOTICE_OPENING}\n<{TAG} to="{receiver_title.replace(chr(34), chr(39))}" reason="{reason}">\n'
            f'The message that begins "{quoted}" {kept} and did not arrive: '
            f'{_WHY.get(reason, reason)}. Send it again if it is still wanted.\n</{TAG}>')


async def tell_sender(sender_tab: str, receiver_id: str, text: str, reason: str) -> None:
    # Imported here: the account hold imports the account fallback, which sends its messages through the message route.
    from backend.account_hold.hold_mail import keep_and_deliver  # noqa: PLC0415
    if sender_tab not in sessions_meta:
        logger.info("window hold: the sender is gone, not told sender=%s", sender_tab)
        return
    receiver = sessions_meta.get(receiver_id)
    await keep_and_deliver(sender_tab, not_delivered_envelope(receiver.title if receiver is not None else receiver_id,
                                                              text, reason), None)


window_hold.install(Wiring(send=_type_kept, tab_exists=sessions_meta.__contains__, claude_alive=_tab_has_claude,
                           conversation_of=_conversation_of, tell_sender=tell_sender))
