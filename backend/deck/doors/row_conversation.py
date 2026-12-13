"""Finds the conversation a row of the operator's is talked about in when the operator presses "to the conversation", the one door of
that press. The conversation is always one of that question only: the fork that holds the row when there is one (a sleeping one is woken),
else a fork made now of the conversation of the row's tab, or of the tab of the tier that holds the row (the tier of the task the row is under,
else the row's owner) when the row's tab is gone or there is none (that tab is opened as `tabs open` opens a tier tab when it was closed). The
fork becomes the row's counterpart and is told the question (`NoticeKind.FORKED`, `fork_door.fork_for_visit`); whether the tab is at work, at a break or asleep
makes no difference. A tab with no conversation yet cannot be forked: the operator is sent to it, and a tier tab that had to take the row
over is told which row the operator comes about (`NoticeKind.ASKING`). The door answers as soon as the tab is decided; starting its claude
goes on in the background (`tab_opener.py`). A tier that cannot be had (its agent is not started here, its folder lost it) is replaced by the tiers above it, then by the tier that holds the place of the book, and then by the `normal` of an
agent of the book (`tier_holder.py`); a row is refused (`deck_no_conversation`) only when this machine has none, so a question is never left with no door to a
conversation. A row that is done or cancelled is not forked or handed over: its own tab is opened, and with the tab gone it is `deck_tab_gone`,
as it was. Used by `routes/deck_operator.py`.
"""
from __future__ import annotations

import asyncio

from backend._common.errors import raise_error
from backend._common.state import sessions_meta
from backend.deck.book_declaration import BookDeclaration
from backend.deck.doors import fork_door, notice_sender, tab_opener
from backend.deck.doors.caller import OPERATOR_WRITER
from backend.deck.doors.tier_holder import holder_tab
from backend.deck.doors.tier_id import split_tier_id
from backend.deck.item import Item
from backend.deck.notice import Notice
from backend.deck.service import item_service, read_service
from backend.deck.store.deck_database import DeckDatabase
from backend.deck.vocabulary import CLOSED_STATES, NoticeKind
from backend.routes.sessions import session_row


async def open_row_conversation(declaration: BookDeclaration, database: DeckDatabase, item_id: int) -> dict:
    """Open the conversation of the row `item_id`. → `tab_opener.open_tab`'s answer for the tab it moves to, with `taken_over` true
    when the row was handed to another tab than its own, and `forked` true (with the fork as the list shows it, `forked_session`)
    when this call made a fork of a tab for it."""
    item = await asyncio.to_thread(read_service.get_item, database, item_id)
    if item is None:
        raise_error(404, "deck_row_gone", "その行はもうありません", item=item_id)
    own_tab_is_there = item.counterpart_tab in sessions_meta
    if item.state in CLOSED_STATES:
        # a row that was answered or cancelled is not forked or handed to anyone: nothing is left to talk about, and its tab is gone
        if not own_tab_is_there:
            raise_error(404, "deck_tab_gone", f"そのタブはもうありません: {item.counterpart_tab or item_id}", tab=item.counterpart_tab or "")
        return {**await tab_opener.open_tab(item.counterpart_tab), "taken_over": False, "forked": False}
    held = fork_door.live_fork_of(fork_door.fork_mark(declaration.name, item_id))
    if held is not None:
        return {**await tab_opener.open_tab(held), "taken_over": False, "forked": False}
    source = item.counterpart_tab if own_tab_is_there else await _holder_tab(declaration, database, item)
    fork_id = await fork_door.fork_for_visit(declaration, database, item, source)
    if fork_id is not None:
        return {**await tab_opener.open_tab(fork_id), "taken_over": not own_tab_is_there, "forked": True, "forked_session": session_row(sessions_meta[fork_id])}
    opened = await tab_opener.open_tab(source)
    if own_tab_is_there:
        return {**opened, "taken_over": False, "forked": False}
    await asyncio.to_thread(item_service.update_item, database, OPERATOR_WRITER, item_id, {"counterpart_tab": source})
    notice_sender.tell(declaration.name, database, [Notice(NoticeKind.ASKING, source, item_id)])
    return {**opened, "taken_over": True, "forked": False}


async def _holder_tab(declaration: BookDeclaration, database: DeckDatabase, item: Item) -> str:
    """The tab of the tier that holds the row, else of a tier above it, else of the tier that holds the place of the book, else of an agent of the book (`tier_holder.py`); one is placed (a tier tab, as
    `tabs open <tier>` does) when its tab is closed."""
    return holder_tab(await asyncio.to_thread(_tiers_holding, database, item), declaration, item=item.id)


def _tiers_holding(database: DeckDatabase, item: Item) -> list[str]:
    """The tiers that hold the row, the one that holds the task it is under first: the task's assignee, its owner, the row's owner."""
    task = read_service.get_item(database, item.parent_id) if item.parent_id is not None else None
    named = [task.assignee, task.owner] if task is not None else []
    return [tier_id for tier_id in dict.fromkeys([*named, item.owner]) if tier_id and split_tier_id(tier_id) is not None]

