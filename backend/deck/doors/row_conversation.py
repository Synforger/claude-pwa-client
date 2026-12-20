"""Finds the conversation a row of the operator's is talked about in when the operator presses "to the conversation", the one door of
that press. No fork is made: the conversation is the tab that asked the question when it is there (a sleeping one is woken; a fork Deck made before it
stopped making them is the row's tab too and is opened the same way), else the tab of the tier that holds the row (the tier of the task the row is under,
else the row's owner), which is opened as `tabs open` opens a tier tab when it was closed. The tab that asked the question is left to its work: the screen only
moves to it, and the operator reads what the row says on the card above and in `tabs deck show` / `tabs deck record`, which the tab reads when the operator comes. When the row is an open question (a task that waits on the operator, or a request made for them) and its
tab is gone, the tier tab takes the row over (it becomes the row's counterpart and is told which row the operator comes about, `NoticeKind.ASKING`); a row that is no open question (answered, done or
cancelled) is not handed over: the tier tab is only opened. The door answers as soon as the tab is decided; starting its claude goes on in the background
(`tab_opener.py`). A tier that cannot be had (its agent is not started here, its folder lost it) is replaced by the tiers above it, then by the tier that holds the place of the book,
and then by the `normal` of an agent of the book (`tier_holder.py`); a row is refused (`deck_no_conversation`) only when this machine has none, so a question is
never left with no door to a conversation. Used by `routes/deck_operator.py`.
"""
from __future__ import annotations

import asyncio

from backend._common.errors import raise_error
from backend._common.state import sessions_meta
from backend.deck.book_declaration import BookDeclaration
from backend.deck.doors import notice_sender, tab_opener
from backend.deck.doors.caller import OPERATOR_WRITER
from backend.deck.doors.tier_holder import holder_tab
from backend.deck.doors.tier_id import split_tier_id
from backend.deck.item import Item
from backend.deck.notice import Notice
from backend.deck.service import item_service, read_service
from backend.deck.store.deck_database import DeckDatabase
from backend.deck.rules.question_rules import is_open_question
from backend.deck.vocabulary import Level, NoticeKind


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
    if not is_open_question(item):
        return {**opened, "taken_over": False}
    await asyncio.to_thread(item_service.update_item, database, OPERATOR_WRITER, item_id, {"counterpart_tab": source})
    notice_sender.tell(declaration.name, database, [Notice(NoticeKind.ASKING, source, item_id)])
    return {**opened, "taken_over": True}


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

