"""The conversation a row or a proposal of a book kept on the other machine is talked about in, found and opened on this machine: the screen is on this machine, so it can only move to a tab of this machine.

The three doors that go to a tab (`routes/deck_operator.py`: "to the conversation" of a row and of a proposal, and the words written in the open sheet of a row) are not carried to the machine that keeps the
book. They read the row (or the proposal) there, through the doors of the screen that read (`relay_send.py`), and choose the tab as `doors/row_conversation.py` and `doors/proposal_conversation.py` do:
the tab the row names when it is a tab of this machine (a tab that asked from here is written `<this machine's name>:<its id>` in a book of the other machine, `relayed_caller.py`), else the tab
of the tier that holds the row, found and placed here (`doors/tier_holder.py`). The row is not taken over (nothing is written in the book). Used by `routes/deck_operator.py`.
"""
from __future__ import annotations

from typing import Any

from fastapi import HTTPException

from backend._common import config as _config
from backend._common.errors import raise_error
from backend._common.state import sessions_meta
from backend.deck.book_declaration import BookDeclaration, RemoteBook
from backend.deck.doors import tab_opener
from backend.deck.doors.row_conversation import SENDER_SESSION, SENDER_TITLE
from backend.deck.doors.tab_alive import tab_is_alive
from backend.deck.doors.tier_holder import holder_tab
from backend.deck.doors.tier_id import split_tier_id
from backend.deck.relay.relay_call import BOOK, RelayCall
from backend.deck.relay.relay_send import carry
from backend.deck.relay.relayed_caller import TAB_SEPARATOR
from backend.jsonl.jsonl_predicates import AGENT_MESSAGE_OPENING, agent_envelope
from backend.routes.agent_messages import deliver_or_keep

ITEMS_PATH = "/deck/operator/items"
YOUR_TURN_PATH = "/deck/operator/your-turn"


def _stand_in(remote: RemoteBook) -> BookDeclaration:
    """The declaration of the book as the doors that place a tab read it: its name and its place on this machine, no boundary."""
    return BookDeclaration(remote.name, remote.place, remote.place, None)


async def _read(remote: RemoteBook, path: str) -> dict[str, Any]:
    """What the machine that keeps the book answers a read of the screen for this book. Raises the refusal it gave (`deck_book_unreachable` when it does not answer)."""
    call = RelayCall(remote.name, "GET", path, {BOOK: remote.name}, None)
    answer = await carry(remote, call, {"tab": None, "tier": None, "machine": _config.MACHINE_NAME}, None)
    if answer.status != 200 or not isinstance(answer.body, dict):
        raise HTTPException(answer.status, answer.body.get("detail") if isinstance(answer.body, dict) else "")
    return answer.body


async def _rows(remote: RemoteBook) -> dict[int, dict[str, Any]]:
    body = await _read(remote, ITEMS_PATH)
    return {row["id"]: row for found in body.get("books", []) if found.get("name") == remote.name for row in found.get("items", []) if isinstance(row.get("id"), int)}


def _tab_of_this_machine(name: object) -> str | None:
    """The tab of this machine a book of the other machine names with `name` (`<this machine's name>:<id>`), when it is still there."""
    prefix = f"{_config.MACHINE_NAME}{TAB_SEPARATOR}"
    if isinstance(name, str) and name.startswith(prefix) and name.removeprefix(prefix) in sessions_meta:
        return name.removeprefix(prefix)
    return None


def _tiers_holding(row: dict[str, Any], rows: dict[int, dict[str, Any]]) -> list[str]:
    """The tiers that hold the row, the one that holds the task it is under first (the task itself, for a task that asks): as `row_conversation._tiers_holding`."""
    task = row if row.get("level") == "task" else rows.get(row.get("parent_id")) if row.get("parent_id") is not None else None
    named = [task.get("assignee"), task.get("owner")] if task is not None else []
    return [tier_id for tier_id in dict.fromkeys([*named, row.get("owner")]) if isinstance(tier_id, str) and split_tier_id(tier_id) is not None]


async def _row_tab(remote: RemoteBook, item_id: int) -> tuple[str, dict[str, Any]]:
    rows = await _rows(remote)
    row = rows.get(item_id)
    if row is None:
        raise_error(404, "deck_row_gone", "その行はもうありません", item=item_id)
    tab = _tab_of_this_machine(row.get("counterpart_tab"))
    return (tab if tab is not None else await holder_tab(_tiers_holding(row, rows), _stand_in(remote), item=item_id)), row


async def open_row_conversation(remote: RemoteBook, item_id: int) -> dict[str, Any]:
    """Open the conversation of the row `item_id` of the book `remote`. → `tab_opener.open_tab`'s answer (the row is not taken over)."""
    tab, _ = await _row_tab(remote, item_id)
    return {**await tab_opener.open_tab(tab), "taken_over": False}


async def send_row_message(remote: RemoteBook, item_id: int, text: str) -> dict[str, Any]:
    """Send the words the operator wrote in the sheet of the row `item_id` to the tab that holds it, as the operator's words (as `row_conversation.send_row_message`). → `{ok, tab, kept}`."""
    words = text.strip()
    if not words:
        raise_error(400, "deck_message_empty", "送る文が空です")
    tab, row = await _row_tab(remote, item_id)
    about = (f"Deck の行 {row['id']}『{row.get('title')}』(帳面 {remote.name}) の 1 枚から、 操作者が書いて送りました。 操作者の言葉は <operator-said> の中です。 "
             f"行の中身は `tabs deck show {row['id']} --book {remote.name}` で読めます")
    answer = await deliver_or_keep(tab, agent_envelope(AGENT_MESSAGE_OPENING, SENDER_TITLE, SENDER_SESSION, about, operator_said=words))
    return {"ok": True, "tab": tab, "kept": bool(answer.get("kept"))}


async def open_proposal_conversation(remote: RemoteBook, proposal_id: int) -> dict[str, Any]:
    """Open the conversation of the proposal `proposal_id` of the book `remote`: the tab that put it forward when it is a tab of this machine that is there, else the tab of its tier."""
    body = await _read(remote, YOUR_TURN_PATH)
    bundle = next((found for found in body.get("proposals", []) if found.get("book") == remote.name and found.get("id") == proposal_id), None)
    if bundle is None:
        raise_error(404, "deck_not_found", "その提案はありません", proposal=proposal_id)
    tab = _tab_of_this_machine(bundle.get("tab"))
    if tab is not None and tab_is_alive(tab):
        return await tab_opener.open_tab(tab)
    return await tab_opener.open_tab(await holder_tab([bundle.get("tier")], _stand_in(remote), proposal=proposal_id))
