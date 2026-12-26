"""The receiving end of a notice that the other machine carried here: typed into one of this machine's tabs as the same envelope a notice of this machine's own is.

The other machine keeps the book and the notice (`notice_carry.py`); this machine holds the tab. It takes the notice only when every one of these holds, in this order: the call comes from a
configured machine (`routes/deck_peer_notices.py`), the body is well formed, that machine says it kept exactly this notice (asked back at `GET <PEER_NOTICE_SENT_PATH>/<book>/<line id>`, so a body
that nobody there kept is not typed under the client's own opening line), the tab is one of this machine's (or, for a tier, the tab this machine has for that tier) and may talk to that machine
(the `accounts` of its entry of `agent_message_peers`). The notice is delivered once for each (machine, book, line): a call sent again answers `duplicate` and types nothing. The text is made
by `notice_sender.notice_text` and checked by this machine's message check, as a message from another machine is. Used by `routes/deck_peer_notices.py`.
"""
from __future__ import annotations

import hashlib
from typing import Any
from urllib.parse import quote

from backend._common.errors import raise_error
from backend._common.state import sessions_meta
from backend.deck.doors import notice_sender
from backend.deck.doors.notice_relay.notice_carry import PEER_NOTICE_SENT_PATH
from backend.deck.notice import Notice
from backend.deck.vocabulary import NoticeKind
from backend.peers.peer_call import PEER_LIST_TIMEOUT_SEC, call_peer
from backend.peers.seen_message_ids import delivering
from backend.routes.agent_messages import NOT_SENT_CODE, NOT_SENT_MESSAGE, allowed_for_peer, check, failing_as

#: The longest detail a notice carries (a title, an answer or the lines of an `off_rule` notice).
DETAIL_MAX_CHARS = 20000


def _whole(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _shape(body: dict) -> dict[str, Any]:
    """The notice as the other machine kept it, or a 400 `deck_notice_bad` for a body that is not one (it names exactly one of a tab and a tier)."""
    book, line, kind, item, detail = (body.get(name) for name in ("book", "notice", "kind", "item", "detail"))
    tab, tier = body.get("tab"), body.get("tier")
    named = [one for one in (tab, tier) if isinstance(one, str) and one.strip()]
    bad = (not isinstance(book, str) or not book.strip() or not _whole(line) or not _whole(item) or not isinstance(detail, str) or len(detail) > DETAIL_MAX_CHARS
           or kind not in {one.value for one in NoticeKind} or len(named) != 1 or (tab is not None and tier is not None))
    if bad:
        raise_error(400, "deck_notice_bad", "相手の機械から届いた知らせの形が正しくありません")
    return {"book": book, "line": line, "kind": NoticeKind(kind), "item": item, "detail": detail, "tab": tab, "tier": tier}


async def _asked_back(machine: str, peer: dict, notice: dict[str, Any]) -> bool:
    """Whether the machine says it kept exactly this notice for the tab or the tier: it answers the ask-back with the same kind, row and detail, and the address (`to`) of the tab (after its machine's name) or the tier."""
    reply = await call_peer(machine, peer, f"{PEER_NOTICE_SENT_PATH}/{quote(notice['book'], safe='')}/{notice['line']}", timeout=PEER_LIST_TIMEOUT_SEC)
    kept = reply.body
    owed_to = kept.get("to")
    if reply.status != 200 or not isinstance(owed_to, str):
        return False
    same_words = (kept.get("kind"), kept.get("item"), kept.get("detail")) == (notice["kind"].value, notice["item"], notice["detail"])
    if notice["tier"] is not None:  # the tier, or the tier written with this machine's name (a digest)
        same_address = notice["tier"] in (owed_to, owed_to.partition(":")[2])
    else:
        same_address = owed_to.partition(":")[2] == notice["tab"]
    return same_words and same_address


def _tab_of(notice: dict[str, Any]) -> str:
    """The id of the tab of this machine that is to be told: the tab named, or the tab this machine has for the tier. 404 `deck_notice_no_tab` when there is none."""
    named = notice["tab"] or notice["tier"]
    tab_id = notice["tab"] if notice["tab"] in sessions_meta else notice_sender.tab_for(notice["tier"]) if notice["tier"] else None
    if tab_id is None:
        raise_error(404, "deck_notice_no_tab", f"この機械に、 知らせの宛先のタブがありません: {named}", to=named)
    return tab_id


def _message_id(machine: str, notice: dict[str, Any]) -> str:
    """The id the delivery is remembered by (`peers/seen_message_ids.py`): the same for every call about one kept line of one machine's book, 32 hex digits as every message id is."""
    return hashlib.sha256(f"deck-notice\n{machine}\n{notice['book']}\n{notice['line']}".encode()).hexdigest()[:32]


async def take(machine: str, peer: dict, body: dict) -> dict[str, Any]:
    """Judge and deliver the notice `body` that `machine` (its name here and its entry of `agent_message_peers`) carried. → `{"ok": True, "to": <tab id>}`, with `"duplicate": True` for a notice delivered before."""
    notice = _shape(body)
    if not await _asked_back(machine, peer, notice):
        raise_error(403, "deck_notice_unverified", f"{machine} の機械が、 この知らせを運んだと認めませんでした", machine=machine)
    tab_id = _tab_of(notice)
    if not allowed_for_peer(peer, tab_id):
        raise_error(403, "agent_message_peer_not_allowed", f"宛先のタブは {machine} の機械と連絡できません", peer=machine)
    text = notice_sender.notice_text(Notice(notice["kind"], tab_id, notice["item"], notice["detail"]), notice["book"])
    with delivering(_message_id(machine, notice)) as first:
        if not first:
            return {"ok": True, "duplicate": True, "to": tab_id}
        with failing_as(NOT_SENT_CODE, NOT_SENT_MESSAGE):
            await check(tab_id, text)
        result = await notice_sender.deliver_or_keep(tab_id, text)
    return {**result, "to": tab_id}
