"""The other machine's Deck, read for this machine's screen: "your turn" and the list of the books the other machine keeps outside every
boundary (`peer_given.py` is the giving end, `routes/deck_peer.py` its doors), put next to this machine's own. Read only, and nothing
of it is kept: the other machine is asked each time the screen asks, so a row that was answered there is not shown here as it was.

A machine is not asked while the record of the watch (`peers/peer_health_store.py`) says it does not answer, and one that does not
answer a call is written there (`peers/peer_health.py`), so a machine that is down holds the screen for one wait at most. Each machine
that did not give its picture is named (`peer_unreachable`, as the tickets name one) with why (`peer_down`): `asleep` (off the tailnet,
with the time it was last seen), `backend_stopped` (on the tailnet, and its backend does not answer) or `not_given` (it answers, but
not with the picture: a version without these doors, or one that does not list this machine). No row of a machine that did not answer
is shown.

A row of the other machine carries `machine` (the name this machine's configuration gives it; the rows of this machine have none) and
`open_url` (the page of that row in the other machine's client, which the screen opens for "open there"). In "your turn" its
`order_key` ends with the machine, so rows of the same place in two machines stand in a fixed order. Used by `routes/deck_operator.py`.
"""
from __future__ import annotations

import asyncio
import urllib.parse
from dataclasses import dataclass, field
from typing import Any

from backend._common import config as _config
from backend.peers import peer_health, peer_health_store
from backend.peers.peer_call import PEER_LIST_TIMEOUT_SEC, call_peer

PEER_YOUR_TURN_PATH = "/agent-messages/deck/your-turn"
PEER_ITEMS_PATH = "/agent-messages/deck/items"

ASLEEP = "asleep"
BACKEND_STOPPED = "backend_stopped"
NOT_GIVEN = "not_given"

#: The parts of an `order_key` of a row of one book (`doors/your_turn.py:order_key`), by what each is
_ORDER_KEY_TYPES = (int, int, int, str, str, int)


@dataclass
class PeerRead:
    """What the other machines gave: `answers` by machine, `down` (why it did not answer) by machine."""

    names: list[str] = field(default_factory=list)
    answers: dict[str, dict] = field(default_factory=dict)
    down: dict[str, dict] = field(default_factory=dict)

    def meta(self) -> dict[str, Any]:
        """The fields the screen's answer carries about the other machines."""
        return {"peer_machines": list(self.names), "peer_unreachable": list(self.down), "peer_down": dict(self.down)}


def _down_of(record: dict | None) -> dict:
    tailnet = (record or {}).get("tailnet") or {}
    if tailnet.get("online") is False:
        seen = tailnet.get("last_seen")
        return {"reason": ASLEEP, "last_seen": seen if isinstance(seen, str) else None}
    return {"reason": BACKEND_STOPPED, "last_seen": None}


async def _ask(name: str, peer: dict, path: str) -> tuple[str, dict | None, dict | None]:
    """→ (machine, its picture or None, why it gave none or None)."""
    record = peer_health_store.get(name)
    if record is not None and record.get("ok") is False:
        return name, None, _down_of(record)
    reply = await call_peer(name, peer, path, timeout=PEER_LIST_TIMEOUT_SEC)
    if reply.status is None:
        return name, None, _down_of(await peer_health.record_reply(name, peer, reply))
    if reply.status != 200 or reply.body.get("ok") is not True:
        return name, None, {"reason": NOT_GIVEN, "last_seen": None}
    return name, reply.body, None


async def read(path: str) -> PeerRead:
    """Ask every configured machine at `path` at the same time."""
    peers = _config.AGENT_MESSAGE_PEERS
    asked = await asyncio.gather(*(_ask(name, peer, path) for name, peer in peers.items()))
    found = PeerRead(names=list(peers))
    for name, body, why in asked:
        if body is not None:
            found.answers[name] = body
        elif why is not None:
            found.down[name] = why
    return found


def open_url(machine: str, book: str, item_id: int) -> str:
    """The page of a row in the client of `machine` (`?deck=item&book=&id=`, which opens the row's sheet there)."""
    base = str(_config.AGENT_MESSAGE_PEERS[machine]["url"]).rstrip("/")
    return f"{base}/?{urllib.parse.urlencode({'deck': 'item', 'book': book, 'id': item_id})}"


def _row_of(machine: str, row: object) -> dict | None:
    """A row the other machine gave, marked with the machine it is from (a mark the other machine sent is not read), or None for one that is not a row."""
    if not isinstance(row, dict) or not isinstance(row.get("id"), int) or not isinstance(row.get("book"), str):
        return None
    return {**row, "machine": machine, "open_url": open_url(machine, row["book"], row["id"])}


def _entries(machine: str, entries: object, *, ordered: bool) -> list[dict]:
    """The entries of "your turn" the other machine gave that are well formed, each with its row marked (`ordered`: with an `order_key`)."""
    taken: list[dict] = []
    for entry in entries if isinstance(entries, list) else []:
        item = _row_of(machine, entry.get("item")) if isinstance(entry, dict) else None
        if item is None or not isinstance(entry.get("path"), list):
            continue
        shown = {**entry, "item": item}
        if ordered:
            key = entry.get("order_key")
            if not (isinstance(key, list) and len(key) == len(_ORDER_KEY_TYPES)
                    and all(type(part) is kind for part, kind in zip(key, _ORDER_KEY_TYPES))):
                continue
            shown["order_key"] = [*key, machine]
        taken.append(shown)
    return taken


def merge_your_turn(own: dict, found: PeerRead) -> dict:
    """This machine's "your turn" with the other machines' open and answered rows in it: the open rows in the one order (`order_key`), the
    answered ones newest first. The proposals, the changes and the count are this machine's own (the other machine's are decided there)."""
    opened, answered = list(own["open"]), list(own["answered"])
    for machine, body in found.answers.items():
        opened += _entries(machine, body.get("open"), ordered=True)
        answered += _entries(machine, body.get("answered"), ordered=False)
    opened.sort(key=lambda entry: entry["order_key"])
    answered.sort(key=lambda entry: entry["item"].get("updated_at") or "", reverse=True)
    return {**own, "open": opened, "answered": answered, **found.meta()}


def _book_of(machine: str, book: object) -> dict | None:
    if not isinstance(book, dict) or not isinstance(book.get("name"), str) or not isinstance(book.get("items"), list):
        return None
    rows = [row for row in (_row_of(machine, item) for item in book["items"]) if row is not None]
    return {**book, "machine": machine, "items": rows, "forks": {}}


def merge_items(own: dict, found: PeerRead) -> dict:
    """This machine's list with a block for each machine that answered (`machines`: `{machine, books}`), its books as that machine's list
    reads them with every row marked. A fork of the other machine is not given (its tab is not on this machine)."""
    machines = []
    for machine, body in found.answers.items():
        books = [shown for shown in (_book_of(machine, book) for book in body.get("books") or []) if shown is not None]
        machines.append({"machine": machine, "books": books})
    return {**own, "machines": machines, **found.meta()}
