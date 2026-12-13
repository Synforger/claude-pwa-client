"""Gives `terminal/send_redirect.py` what makes the fork of a tab at work for the operator's words and sends them to it. The fork is
made by `deck/doors/talk_fork_door.py`; the words are delivered to it as a message to a tab (`deliver_or_keep`, which starts the
fork's claude when it is not up yet and waits for its record). A fork the words could not be delivered to is closed again, so that
the screen's next try starts clean. A repeat of a send the fork took (the same key) is dropped as the usual doors drop it, at the
fork and at the tab the screen sent it to (so that it is not typed into the tab if that is at a break by then). The answer
carries `forked_to` (the fork's tab) and `forked_session` (the fork as the list shows it).

Used by `main.py` (imported once, at the start).
"""
from __future__ import annotations

from backend._common.state import sessions_meta
from backend.deck.doors import fork_door, talk_fork_door
from backend.routes.agent_messages import deliver_or_keep
from backend.routes.sessions import session_row
from backend.terminal import send_redirect
from backend.terminal.send_dedup import send_dedup


async def send_to_fork(tab_id: str, text: str, send_key: str | None) -> dict | None:
    """Send the operator's `text` to a fork of the tab `tab_id` made for it, None when it goes to the tab itself."""
    fork_id = await talk_fork_door.fork_for_talk(tab_id, text, send_key)
    if fork_id is None:
        return None
    named = {"forked_to": fork_id, "forked_session": session_row(sessions_meta[fork_id])}
    if send_key is not None and send_dedup.check_and_mark(fork_id, send_key):
        return {"ok": True, "deduped": True, **named}
    try:
        result = await deliver_or_keep(fork_id, text)
    except BaseException:
        await fork_door.close_fork(fork_id)
        raise
    if send_key is not None:
        send_dedup.check_and_mark(tab_id, send_key)
    return {**result, **named}


send_redirect.wire(send_to_fork)
