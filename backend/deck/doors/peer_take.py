"""The operator's decision of a proposal that the other machine carried here, written in this machine's book.

The operator pressed "Pass" or "Take back" on the other machine's screen over a proposal of this machine (`peer_carry.py` is the carrying end). It is taken
only when every one of these holds, in this order, and written as the operator who used that machine's screen (`decision_door.peer_writer`, so the record says which):
the call comes from a configured machine (`routes/deck_peer.py`) that this machine trusts with the operator's word (the setting `operator_said` of the machine in
`agent_message_peers`, the one the operator's words in a message are trusted by), the body is well formed, the machine says it carried exactly this decision (it is asked
back at `GET /agent-messages/deck/decided/<decision id>`, `peers/decided_store.py`), and the book is one this machine gives (declared with no boundary: a book inside a
boundary never leaves the machine, so none is written from outside, as none is read). Then the same body the operator's own doors have runs (`decision_door.py`), and the tab that put
the proposal forward is told by this machine, which holds the proposal and the tab.

Used by `routes/deck_peer.py`.
"""
from __future__ import annotations

import asyncio
from typing import Any

from backend._common.errors import raise_error
from backend.deck.doors import decision_door, peer_given
from backend.deck.doors.peer_carry import PEER_DECIDED_PATH
from backend.peers import decided_store
from backend.peers.decided_store import ANSWER_FIELDS, KINDS
from backend.peers.peer_call import PEER_LIST_TIMEOUT_SEC, call_peer

#: The longest sentence a decision carries (the screen's box holds one sentence).
NOTE_MAX_CHARS = 2000


def _whole(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _shape(body: dict) -> dict[str, Any]:
    """The decision as `decided_store` writes it, or a 400 `deck_peer_bad_decision` for a body that is not one."""
    decision_id, kind, book = body.get("decision_id"), body.get("kind"), body.get("book")
    proposal, entry, item, note = body.get("proposal"), body.get("entry"), body.get("item"), body.get("note", "")
    needs = {"decide": ("proposal",), "withdraw": ("proposal",), "entry": ("proposal", "entry"), "confirm": ("item",)}
    named = {"proposal": proposal, "entry": entry, "item": item}
    bad = (not isinstance(decision_id, str) or kind not in KINDS or not isinstance(book, str) or not book.strip()
           or not isinstance(note, str) or len(note) > NOTE_MAX_CHARS
           or any(not _whole(named[field]) for field in needs.get(kind, ()))
           or any(named[field] is not None for field in named if field not in needs.get(kind, ())))
    if bad:
        raise_error(400, "deck_peer_bad_decision", "相手の機械から届いた決めの形が正しくありません")
    return {"decision_id": decision_id, "kind": kind, "book": book, "proposal": proposal, "entry": entry, "item": item, "note": note}


async def _asked_back(machine: str, peer: dict, decision: dict[str, Any]) -> bool:
    """Whether the machine says it carried exactly this decision: it answers `GET /agent-messages/deck/decided/<id>` with every field the same."""
    reply = await call_peer(machine, peer, f"{PEER_DECIDED_PATH}/{decision['decision_id']}", timeout=PEER_LIST_TIMEOUT_SEC)
    return reply.status == 200 and all(reply.body.get(field) == decision[field] for field in ANSWER_FIELDS)


async def take(machine: str, peer: dict, body: dict) -> dict[str, Any]:
    """Judge and write the decision `body` that `machine` (its name here and its entry of `agent_message_peers`) carried. → what the operator's own door answers."""
    if not peer.get("operator_said", True):
        raise_error(403, "deck_peer_not_trusted", f"{machine} の機械の決めは受けない設定です (agent_message_peers の operator_said)", machine=machine)
    decision = _shape(body)
    if not await _asked_back(machine, peer, decision):
        raise_error(403, "deck_peer_unverified", f"{machine} の機械が、 この決めを運んだと認めませんでした", machine=machine)
    given = next(((declaration, database) for declaration, database in await asyncio.to_thread(peer_given.given_books) if declaration.name == decision["book"]), None)
    if given is None:
        raise_error(403, "deck_peer_book_not_given", "その帳面は機械を越えません (境界の中の帳面か、 この機械に無い帳面です)", book=decision["book"])
    declaration, database = given
    writer = decision_door.peer_writer(machine)
    kind, note = decision["kind"], decision["note"] or None
    if kind == "decide":
        return await decision_door.decide(declaration, database, writer, decision["proposal"], note)
    if kind == "entry":
        return await decision_door.decide_entry(declaration, database, writer, decision["proposal"], decision["entry"], note)
    if kind == "withdraw":
        return await decision_door.withdraw(declaration, database, writer, decision["proposal"], note)
    return await decision_door.confirm_row(declaration, database, writer, decision["item"])


def answer_for(machine: str, decision_id: str) -> dict[str, Any] | None:
    """What this machine wrote down for `decision_id` when it carried it to `machine`, for that machine to ask back (None: nothing, or one written for another machine)."""
    row = decided_store.read(decision_id)
    if row is None or row.get("peer") != machine:
        return None
    return {field: row.get(field) for field in ANSWER_FIELDS}
