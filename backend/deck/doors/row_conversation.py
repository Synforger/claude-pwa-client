"""Finds the conversation a row of the operator's is talked about in when the operator presses "to the conversation", the one door of
that press. In this order: a row whose tab is gone or that has none (the tab was closed, or the row was made with no tab) goes to the tab
of the tier that holds the row (the tier of the task the row is under, else the row's owner), opened as `tabs open` opens a tier tab when
it was closed; that tab becomes the row's counterpart and is told which row the operator comes about (`NoticeKind.ASKING`). A row whose tab
is at work goes to a fork of that tab's conversation (`fork_door.fork_for_visit`), which holds the row from then on, so that the tab goes
on and the operator does not cut across it. Any other row goes to its own tab, opened by `tab_opener.py`. A row nobody holds is refused
(`deck_no_conversation`), so a question is never left with no door to a conversation. A row that is done or cancelled is not handed over:
with its tab gone it is `deck_tab_gone`, as it was. Used by `routes/deck_operator.py`.
"""
from __future__ import annotations

import asyncio
from pathlib import Path

from backend._common.errors import raise_error
from backend._common.state import sessions_meta
from backend.deck.book_declaration import BookDeclaration
from backend.deck.doors import fork_door, notice_sender, tab_opener
from backend.deck.doors.caller import OPERATOR_WRITER
from backend.deck.doors.tier_id import split_tier_id
from backend.deck.item import Item
from backend.deck.notice import Notice
from backend.deck.service import item_service, read_service
from backend.deck.store.deck_database import DeckDatabase
from backend.deck.vocabulary import CLOSED_STATES, NoticeKind
from backend.routes.sessions import session_row
from backend.tier_tabs.tier_tabs import folder_tiers, place_tab, tier_agents


async def open_row_conversation(declaration: BookDeclaration, database: DeckDatabase, item_id: int) -> dict:
    """Open the conversation of the row `item_id`. → `tab_opener.open_tab`'s answer for the tab it moves to, with `taken_over` true
    when the row was handed to another tab than its own, and `forked` true (with the fork as the list shows it, `forked_session`)
    when this call made a fork of the row's tab for it."""
    item = await asyncio.to_thread(read_service.get_item, database, item_id)
    if item is None:
        raise_error(404, "deck_row_gone", "その行はもうありません", item=item_id)
    if item.counterpart_tab in sessions_meta:
        fork_id = await fork_door.fork_for_visit(declaration, database, item)
        if fork_id is None:
            return {**await tab_opener.open_tab(item.counterpart_tab), "taken_over": False, "forked": False}
        return {**await tab_opener.open_tab(fork_id), "taken_over": False, "forked": True, "forked_session": session_row(sessions_meta[fork_id])}
    if item.state in CLOSED_STATES:
        # a row that was answered or cancelled is not handed to anyone: nothing is left to talk about, and its tab is gone
        raise_error(404, "deck_tab_gone", f"そのタブはもうありません: {item.counterpart_tab or item_id}", tab=item.counterpart_tab or "")
    holder = await _holder_tab(database, item)
    opened = await tab_opener.open_tab(holder)
    await asyncio.to_thread(item_service.update_item, database, OPERATOR_WRITER, item_id, {"counterpart_tab": holder})
    notice_sender.tell(declaration.name, database, [Notice(NoticeKind.ASKING, holder, item_id)])
    return {**opened, "taken_over": True, "forked": False}


async def _holder_tab(database: DeckDatabase, item: Item) -> str:
    """The tab of the tier that holds the row; one is placed (a tier tab, as `tabs open <tier>` does) when its tab is closed."""
    tier_ids = await asyncio.to_thread(_tiers_holding, database, item)
    for tier_id in tier_ids:
        if (tab := notice_sender.tab_for(tier_id)) is not None:
            return tab
    for tier_id in tier_ids:
        if (placed := _place_for(tier_id)) is not None:
            return placed
    raise_error(409, "deck_no_conversation", "この行を持つタブがなく、 開ける段もありません", item=item.id)


def _tiers_holding(database: DeckDatabase, item: Item) -> list[str]:
    """The tiers that hold the row, the one that holds the task it is under first: the task's assignee, its owner, the row's owner."""
    task = read_service.get_item(database, item.parent_id) if item.parent_id is not None else None
    named = [task.assignee, task.owner] if task is not None else []
    return [tier_id for tier_id in dict.fromkeys([*named, item.owner]) if tier_id and split_tier_id(tier_id) is not None]


def _place_for(tier_id: str) -> str | None:
    """Place the tab of the tier `tier_id` names, None when the agent or the folder of the tier is not there."""
    agent_id, tier = split_tier_id(tier_id)
    config = tier_agents().get(agent_id)
    if config is None or tier not in folder_tiers(Path(config["cwd"]).expanduser()):
        return None
    return place_tab(agent_id, tier).id
