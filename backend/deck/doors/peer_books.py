"""The other machine's Deck, read for this machine's screen: "your turn" (its questions, its answered rows and its proposals) and the list of the books the other machine keeps outside every
boundary (`peer_given.py` is the giving end, `routes/deck_peer.py` its doors), put next to this machine's own. Read only, and nothing
of it is kept: the other machine is asked each time the screen asks, so a row that was answered there is not shown here as it was.

A machine whose settings say `deck_show_other_machines: false` asks none: its screen is told of no other machine at all (no rows, no name, no
line about one that is down). The settings of the machines stay what they are for everything else (notes between tabs, the books kept there).

A machine is not asked while the record of the watch (`peers/peer_health_store.py`) says it does not answer, and one that does not
answer a call is written there (`peers/peer_health.py`), so a machine that is down holds the screen for one wait at most. Each machine
that did not give its picture is named (`peer_unreachable`, as the tickets name one) with why (`peer_down`): `asleep` (off the tailnet,
with the time it was last seen), `backend_stopped` (on the tailnet, and its backend does not answer) or `not_given` (it answers, but
not with the picture: a version without these doors, or one that does not list this machine). No row of a machine that did not answer
is shown.

A row of the other machine carries `machine` (the name this machine's configuration gives it; the rows of this machine have none),
`open_url` (the page of that row in the other machine's client, which opens the row's sheet there) and `talk_url` (the page that takes the operator to the
row's conversation in that client, which the screen opens for "Talk ›"; the row's title is in it, for the field of the conversation). In "your turn" its
`order_key` ends with the machine, so rows of the same place in two machines stand in a fixed order.

A book this machine declares as kept on that machine (`peer:<machine>`, `RemoteBook`) is not read here: the screen reads it through the same doors as a book kept here
(`routes/deck_operator.py` joins the answer, `deck/relay/relay_join.py`), so its rows are shown once, as this machine's own, with no mark of a machine. `merge_own_your_turn`
puts such rows in "your turn". Used by `routes/deck_operator.py`.
"""
from __future__ import annotations

import asyncio
import urllib.parse
from dataclasses import dataclass, field
from typing import Any

from backend._common import config as _config
from backend.deck.store.book_declarations import read_declarations
from backend.peers import peer_health, peer_health_store
from backend.deck.doors.agent_names import machine_name_of, table_of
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
        """The fields the screen's answer carries about the other machines: who is down and why, and each machine's table of agent names and the name it gave for itself (`agent_names.py`)."""
        return {"peer_machines": list(self.names), "peer_unreachable": list(self.down), "peer_down": dict(self.down),
                "peer_agents": {machine: table_of(body.get("agents")) for machine, body in self.answers.items()},
                "peer_machine_names": {machine: shown for machine, body in self.answers.items() if (shown := machine_name_of(body.get("machine_display_name")))}}


def down_of(record: dict | None) -> dict:
    """Why a machine does not answer, from the record of the watch: `{reason: asleep | backend_stopped, last_seen}` (`peer_carry.py` tells the screen the same)."""
    tailnet = (record or {}).get("tailnet") or {}
    if tailnet.get("online") is False:
        seen = tailnet.get("last_seen")
        return {"reason": ASLEEP, "last_seen": seen if isinstance(seen, str) else None}
    return {"reason": BACKEND_STOPPED, "last_seen": None}


async def _ask(name: str, peer: dict, path: str) -> tuple[str, dict | None, dict | None]:
    """→ (machine, its picture or None, why it gave none or None)."""
    record = peer_health_store.get(name)
    if record is not None and record.get("ok") is False:
        return name, None, down_of(record)
    reply = await call_peer(name, peer, path, timeout=PEER_LIST_TIMEOUT_SEC)
    if reply.status is None:
        return name, None, down_of(await peer_health.record_reply(name, peer, reply))
    if reply.status != 200 or reply.body.get("ok") is not True:
        return name, None, {"reason": NOT_GIVEN, "last_seen": None}
    return name, reply.body, None


async def read(path: str) -> PeerRead:
    """Ask every configured machine at `path` at the same time; none of them when this machine's screen shows no other machine."""
    peers = _config.AGENT_MESSAGE_PEERS if _config.DECK_SHOW_OTHER_MACHINES else {}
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


def talk_url(machine: str, book: str, item_id: int, title: str | None = None) -> str:
    """The page that takes the operator to the conversation of a row in the client of `machine` (`?deck=talk&book=&id=`): that client asks its own backend
    for the row's conversation as "Talk ›" does there (the tab that asked, woken when asleep; the tab of its tier when that tab is gone), so the tab is the one
    that machine's backend chooses, and the screen there moves to it. `title` (the row's own) is carried so that the field of the conversation can say what the talk is about."""
    base = str(_config.AGENT_MESSAGE_PEERS[machine]["url"]).rstrip("/")
    query = {"deck": "talk", "book": book, "id": item_id, **({"title": title} if title else {})}
    return f"{base}/?{urllib.parse.urlencode(query)}"


def _row_of(machine: str, row: object) -> dict | None:
    """A row the other machine gave, marked with the machine it is from (a mark the other machine sent is not read), or None for one that is not a row."""
    if not isinstance(row, dict) or not isinstance(row.get("id"), int) or not isinstance(row.get("book"), str):
        return None
    return {**row, "machine": machine, "open_url": open_url(machine, row["book"], row["id"]),
            "talk_url": talk_url(machine, row["book"], row["id"], row.get("title") if isinstance(row.get("title"), str) else None)}


def kept_there(machine: str) -> frozenset[str]:
    """The names of the books this machine declares as kept on `machine`: they are read through the doors of the books kept here, so the other machine's picture is not read for them."""
    return frozenset(book.name for book in read_declarations().remote if book.machine == machine)


def _entries(machine: str, entries: object, *, ordered: bool, skip: frozenset[str] = frozenset()) -> list[dict]:
    """The entries of "your turn" the other machine gave that are well formed, each with its row marked (`ordered`: with an `order_key`); not those of the books in `skip`."""
    taken: list[dict] = []
    for entry in entries if isinstance(entries, list) else []:
        item = _row_of(machine, entry.get("item")) if isinstance(entry, dict) else None
        if item is None or not isinstance(entry.get("path"), list) or item["book"] in skip:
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


def talk_to_proposal_url(machine: str, book: str, proposal: int, summary: str | None = None) -> str:
    """The page that takes the operator to the conversation of a proposal in the client of `machine` (`?deck=talk&book=&proposal=`): that client asks its own backend, as "Talk ›" of a proposal does there."""
    base = str(_config.AGENT_MESSAGE_PEERS[machine]["url"]).rstrip("/")
    query = {"deck": "talk", "book": book, "proposal": proposal, **({"summary": summary} if summary else {})}
    return f"{base}/?{urllib.parse.urlencode(query)}"


def _problems_of(entry: dict) -> dict:
    """What the other machine says deciding the entry would be refused for now (`problems`, a list of codes): kept when it is well formed, so that the screen marks the entry as it does
    one of its own; nothing for a machine of an older version that does not say (the entry is then shown as before, with no mark)."""
    found = entry.get("problems")
    if isinstance(found, list) and all(isinstance(code, str) for code in found):
        return {"problems": found}
    return {}


def _bundles(machine: str, bundles: object, skip: frozenset[str] = frozenset()) -> list[dict]:
    """The proposals the other machine gave that are well formed (an entry's `problems` is read when it is a list of codes, and the bundle's `blocked` is counted here from them, so a machine of an older version that gives none has no mark), each marked with the machine (and, with an id, the page of its conversation there), its entries' rows marked as that machine's rows."""
    taken: list[dict] = []
    for bundle in bundles if isinstance(bundles, list) else []:
        if not isinstance(bundle, dict) or not isinstance(bundle.get("book"), str) or not isinstance(bundle.get("entries"), list) or bundle["book"] in skip:
            continue
        entries = []
        for entry in bundle["entries"]:
            item = _row_of(machine, entry.get("item")) if isinstance(entry, dict) else None
            if item is not None and isinstance(entry.get("path"), list):
                entries.append({**{name: value for name, value in entry.items() if name != "problems"}, "item": item, **_problems_of(entry)})
        if not entries:
            continue
        marked = {**{name: value for name, value in bundle.items() if name != "blocked"}, "machine": machine, "entries": entries}
        if any("problems" in entry for entry in entries):
            marked["blocked"] = sum(1 for entry in entries if entry.get("problems"))
        marked.pop("talk_url", None)
        if isinstance(bundle.get("id"), int):
            marked["talk_url"] = talk_to_proposal_url(machine, bundle["book"], bundle["id"], bundle.get("summary") if isinstance(bundle.get("summary"), str) else None)
        taken.append(marked)
    return taken


def merge_your_turn(own: dict, found: PeerRead) -> dict:
    """This machine's "your turn" with the other machines' open and answered rows and proposals in it: the open rows in the one order (`order_key`), the
    answered ones newest first, the proposals oldest first. A proposal of another machine is read here and decided there. The changes and the count are this machine's own."""
    opened, answered, proposals = list(own["open"]), list(own["answered"]), list(own["proposals"])
    for machine, body in found.answers.items():
        skip = kept_there(machine)
        opened += _entries(machine, body.get("open"), ordered=True, skip=skip)
        answered += _entries(machine, body.get("answered"), ordered=False, skip=skip)
        proposals += _bundles(machine, body.get("proposals"), skip)
    return {**own, **_in_order(opened, answered, proposals), **found.meta()}


def _in_order(opened: list[dict], answered: list[dict], proposals: list[dict]) -> dict[str, list[dict]]:
    """"Your turn" in its one order: the open rows by `order_key`, the answered ones newest first, the proposals oldest first."""
    return {"open": sorted(opened, key=lambda entry: list(entry["order_key"])),
            "answered": sorted(answered, key=lambda entry: entry["item"].get("updated_at") or "", reverse=True),
            "proposals": sorted(proposals, key=lambda bundle: (bundle.get("created_at") or "", bundle.get("machine") or "", bundle["book"]))}


def merge_own_your_turn(own: dict, answers: list[dict]) -> dict:
    """This machine's "your turn" with the rows of the books the other machine keeps (`answers`: that machine's own "your turn" of those books): the rows are this machine's own
    (no mark of a machine, so the screen reads and writes them as the rows kept here), in the one order of the rows kept here."""
    opened, answered, proposals = list(own["open"]), list(own["answered"]), list(own["proposals"])
    for answer in answers:
        opened += answer.get("open") or []
        answered += answer.get("answered") or []
        proposals += answer.get("proposals") or []
    return {**own, **_in_order(opened, answered, proposals)}


def _book_of(machine: str, book: object) -> dict | None:
    if not isinstance(book, dict) or not isinstance(book.get("name"), str) or not isinstance(book.get("items"), list):
        return None
    rows = [row for row in (_row_of(machine, item) for item in book["items"]) if row is not None]
    return {**book, "machine": machine, "items": rows}


def merge_items(own: dict, found: PeerRead) -> dict:
    """This machine's list with a block for each machine that answered (`machines`: `{machine, books}`), its books as that machine's list
    reads them with every row marked."""
    machines = []
    for machine, body in found.answers.items():
        skip = kept_there(machine)
        books = [shown for shown in (_book_of(machine, book) for book in body.get("books") or [] if not (isinstance(book, dict) and book.get("name") in skip)) if shown is not None]
        machines.append({"machine": machine, "books": books})
    return {**own, "machines": machines, **found.meta()}
