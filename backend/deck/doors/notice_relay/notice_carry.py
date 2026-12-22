"""The sending end of a notice that goes to a tab of the other machine, and the answer to that machine's ask-back.

The notice is kept in the book first (`pending_notices`, `doors/notice_sender.py`); this machine calls the other machine's door (`PEER_NOTICE_PATH`) with the kind, the row, the
detail and the tab (or the tier, for which that machine picks its own tab), and the other machine delivers it as the same envelope a tab of this machine gets. The call has no
id of its own: the other machine makes it from this machine's name, the book and the kept line's id, so a call sent again (the answer was lost, or the machine was down for a while) is
delivered once. Before it delivers, that machine asks back `GET <PEER_NOTICE_SENT_PATH>/<book>/<line id>`, answered here from the kept line (`answer_for`), so that a notice nobody here kept is not typed into
a tab under the client's own opening line. A machine that does not answer leaves the notice owed, and the patrol sends it again. Used by `doors/notice_sender.py` and `routes/deck_peer_notices.py`.
"""
from __future__ import annotations

import logging
from enum import StrEnum

from backend._common import config as _config
from backend.deck.doors import peer_given
from backend.deck.doors.notice_relay.notice_route import NoticeRoute
from backend.deck.pending_notice import PendingNotice
from backend.deck.service import pending_notice_service
from backend.peers import peer_health
from backend.peers.peer_call import PeerReply, call_peer
from backend.routes.agent_messages import UNCONFIRMED_CODE, judge

logger = logging.getLogger(__name__)

#: The door of the other machine that takes a notice, and the one this machine answers the ask-back at (`<path>/<book>/<line id>`).
PEER_NOTICE_PATH = "/agent-messages/deck/notice"
PEER_NOTICE_SENT_PATH = "/agent-messages/deck/notice-sent"
#: How long to wait for the other machine to deliver a notice (it may wake the tab and asks this machine back first).
PEER_NOTICE_TIMEOUT_SEC = 120.0
#: What the other machine answers when it has no tab for the notice (`notice_take.py`).
NO_TAB_CODE = "deck_notice_no_tab"
#: The statuses of the proxy in front of a backend that is not there (with no code of the backend's own).
_PROXY_STATUSES = (502, 503, 504)


class Carried(StrEnum):
    """How a try to carry a notice ended: `DELIVERED` (taken, or typed and not confirmed: owed no more), `NO_TAB` (the other machine has no tab for what was named: owed, and the sender decides where else it goes), `FAILED` (refused or not understood: owed, counted), `UNREACHABLE` (no answer: owed, and the
    machine is not called again in the same pass)."""

    DELIVERED = "delivered"
    NO_TAB = "no_tab"
    FAILED = "failed"
    UNREACHABLE = "unreachable"


def _payload(book: str, pending: PendingNotice, route: NoticeRoute) -> dict:
    notice = pending.notice
    return {"book": book, "notice": pending.id, "kind": notice.kind.value, "item": notice.item_id, "detail": notice.detail,
            "tab": route.tab, "tier": route.tier}


def _code_of(reply: PeerReply) -> str | None:
    detail = reply.body.get("detail")
    return detail.get("code") if isinstance(detail, dict) and isinstance(detail.get("code"), str) else None


async def carry(book: str, pending: PendingNotice, route: NoticeRoute, text: str) -> Carried:
    """Carry the owed notice `pending` of `book` to `route.machine`; `text` is what the other machine will type, judged by this machine's message check as a message to that machine is."""
    machine = route.machine or ""
    peer = _config.AGENT_MESSAGE_PEERS[machine]
    try:
        if _config.AGENT_MESSAGE_CHECK:
            name = f"{machine}:{route.tab or route.tier}"
            await judge(name, text, name)
    except Exception as error:  # noqa: BLE001 (a refused or failed check keeps the notice owed, as a failed send does)
        logger.warning("deck notice to %s not carried, the message check stopped it: %s", machine, error)
        return Carried.FAILED
    reply = await call_peer(machine, peer, PEER_NOTICE_PATH, _payload(book, pending, route), timeout=PEER_NOTICE_TIMEOUT_SEC)
    if reply.status is None or (reply.status in _PROXY_STATUSES and _code_of(reply) is None):
        await peer_health.record_reply(machine, peer, reply)
        return Carried.UNREACHABLE
    if reply.status == 200:
        await peer_health.record_reply(machine, peer, reply)
        return Carried.DELIVERED
    # typed in the tab and not confirmed: the other machine counts it delivered, and so does this one (a second copy would be read twice)
    code = _code_of(reply)
    if code == UNCONFIRMED_CODE:
        return Carried.DELIVERED
    return Carried.NO_TAB if code == NO_TAB_CODE else Carried.FAILED


def answer_for(book: str, notice_id: int) -> dict[str, object] | None:
    """What this machine kept for the line `notice_id` of `book`, for the other machine to ask back (None: no such book given to the other machine, or no such line)."""
    given = next(((declaration, database) for declaration, database in peer_given.given_books() if declaration.name == book), None)
    if given is None:
        return None
    pending = pending_notice_service.get_notice(given[1], notice_id)
    if pending is None:
        return None
    return {"kind": pending.notice.kind.value, "item": pending.notice.item_id, "detail": pending.notice.detail, "to": pending.notice.to}
