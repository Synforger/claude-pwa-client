"""Finds the conversation a row of the operator's is talked about in when the operator presses "to the conversation", the one door of
that press. No fork is made: the conversation is the tab that asked the question when it is there (a sleeping one is woken), else the tab of the tier that holds the row (the tier of the task the row is under,
else the row's owner), which is opened as `tabs open` opens a tier tab when it was closed. The tab that asked the question is left to its work: the screen only
moves to it, and the operator reads what the row says on the card above and in `tabs deck show` / `tabs deck record`, which the tab reads when the operator comes. When the row is an open question (a task that waits on the operator, or a request made for them) and its
tab is gone, the tier tab takes the row over (it becomes the row's counterpart; no message is sent, since the operator's input field already holds the sentence that names the row, and the tab reads the row with `tabs deck show`); a row that is no open question (answered, done or
cancelled) is not handed over: the tier tab is only opened. The door answers as soon as the tab is decided; starting its claude goes on in the background
(`tab_opener.py`). A tier that cannot be had (its agent is not started here, its folder lost it) is replaced by the tiers above it, then by the tier that holds the place of the book,
and then by the `normal` of an agent of the book (`tier_holder.py`); a row is refused (`deck_no_conversation`) only when this machine has none, so a question is
never left with no door to a conversation. The same tab is where the operator's words go when they write them in the open sheet of the row and send (`send_row_message`): they are
carried in the envelope of a message of another tab, the sentence inside its `<operator-said>`, so the tab reads them as the operator's own. Used by `routes/deck_operator.py`.
"""
from __future__ import annotations

import asyncio

from backend._common.errors import raise_error
from backend._common.state import sessions_meta
from backend.deck.book_declaration import BookDeclaration
from backend.deck.doors import tab_opener
from backend.deck.doors.caller import OPERATOR_WRITER
from backend.deck.doors.tier_holder import holder_tab
from backend.deck.doors.tier_id import split_tier_id
from backend.deck.item import Item
from backend.deck.service import item_service, read_service
from backend.deck.store.deck_database import DeckDatabase
from backend.deck.rules.operator_do import is_open_do
from backend.deck.rules.question_rules import is_open_question
from backend.deck.vocabulary import Level
from backend.jsonl.jsonl_predicates import AGENT_MESSAGE_OPENING, agent_envelope
from backend.routes.agent_messages import deliver_or_keep

# The name and the reply address the envelope of the operator's words carries: Deck is the sender, and there is no tab to answer to (the tab answers in its own conversation).
SENDER_TITLE = "Deck"
SENDER_SESSION = "operator"


async def open_row_conversation(declaration: BookDeclaration, database: DeckDatabase, item_id: int) -> dict:
    """Open the conversation of the row `item_id`. → `tab_opener.open_tab`'s answer for the tab it moves to, with `taken_over` true
    when an open row was handed to another tab than its own."""
    item = await asyncio.to_thread(read_service.get_item, database, item_id)
    if item is None:
        raise_error(404, "deck_row_gone", "その行はもうありません", item=item_id)
    if item.counterpart_tab in sessions_meta:
        return {**await tab_opener.open_tab(item.counterpart_tab), "taken_over": False}
    source = await _holder_tab(declaration, database, item)
    opened = await tab_opener.open_tab(source)
    if not (is_open_question(item) or is_open_do(item)):
        return {**opened, "taken_over": False}
    await asyncio.to_thread(item_service.update_item, database, OPERATOR_WRITER, item_id, {"counterpart_tab": source})
    return {**opened, "taken_over": True}


async def send_row_message(declaration: BookDeclaration, database: DeckDatabase, item_id: int, text: str) -> dict:
    """Send the words the operator wrote in the sheet of the row `item_id` to the tab that holds it (the one `open_row_conversation` moves to), as the operator's words. Nothing is taken over
    and nothing is written in the book. `deck_message_empty` (400) for blank words, `deck_row_gone` (404) for a row that is not there, `deck_no_conversation` (409) when no tab can hold it.
    → `{ok, tab, kept}` (`kept` when the account hold keeps the message for the tab)."""
    words = text.strip()
    if not words:
        raise_error(400, "deck_message_empty", "送る文が空です")
    item = await asyncio.to_thread(read_service.get_item, database, item_id)
    if item is None:
        raise_error(404, "deck_row_gone", "その行はもうありません", item=item_id)
    tab = item.counterpart_tab if item.counterpart_tab in sessions_meta else await _holder_tab(declaration, database, item)
    about = (f"Deck の行 {item.id}『{item.title}』(帳面 {declaration.name}) の 1 枚から、 操作者が書いて送りました。 操作者の言葉は <operator-said> の中です。 "
             f"行の中身は `tabs deck show {item.id} --book {declaration.name}` で読めます")
    answer = await deliver_or_keep(tab, agent_envelope(AGENT_MESSAGE_OPENING, SENDER_TITLE, SENDER_SESSION, about, operator_said=words))
    return {"ok": True, "tab": tab, "kept": bool(answer.get("kept"))}


async def _holder_tab(declaration: BookDeclaration, database: DeckDatabase, item: Item) -> str:
    """The tab of the tier that holds the row, else of a tier above it, else of the tier that holds the place of the book, else of an agent of the book (`tier_holder.py`); one is placed (a tier tab, as
    `tabs open <tier>` does) when its tab is closed."""
    return await holder_tab(await asyncio.to_thread(_tiers_holding, database, item), declaration, item=item.id)


def _tiers_holding(database: DeckDatabase, item: Item) -> list[str]:
    """The tiers that hold the row, the one that holds the task it is under first (the task itself, for a task that asks): the task's assignee, its owner,
    the row's owner."""
    task = item if item.level is Level.TASK else read_service.get_item(database, item.parent_id) if item.parent_id is not None else None
    named = [task.assignee, task.owner] if task is not None else []
    return [tier_id for tier_id in dict.fromkeys([*named, item.owner]) if tier_id and split_tier_id(tier_id) is not None]

