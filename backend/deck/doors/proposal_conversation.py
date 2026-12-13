"""Finds the conversation a proposal is talked about in when the operator presses "to the conversation" on it, the one door of that press.
The tab that put the proposal forward, when it is there, is opened as `tab_opener.py` opens a tab (a sleeping one is woken). When it is
gone, the tab of the tier that made the bundle is opened instead, one placed when it was closed, else the tier of an owner or assignee of
any of its rows, else the tiers above those, else the tier that holds the place of the book, else the `normal` of an agent of the book (`tier_holder.py`): the proposal becomes that tab's and
the tab is told which proposal the operator comes about (`NoticeKind.PROPOSAL_ASKING`). Used by `routes/deck_operator.py`.
"""
from __future__ import annotations

import asyncio

from backend._common.errors import raise_error
from backend._common.state import sessions_meta
from backend.deck.book_declaration import BookDeclaration
from backend.deck.doors import notice_sender, tab_opener
from backend.deck.doors.tier_holder import holder_tab
from backend.deck.notice import Notice
from backend.deck.rules.proposal_rules import tiers_holding
from backend.deck.service import proposal_service
from backend.deck.store.deck_database import DeckDatabase
from backend.deck.vocabulary import NoticeKind


async def open_proposal_conversation(declaration: BookDeclaration, database: DeckDatabase, proposal_id: int) -> dict:
    """Open the conversation of the proposal `proposal_id`. → `tab_opener.open_tab`'s answer for the tab it moves to, with `taken_over` true
    when the proposal was handed to the tab of its tier because the tab that put it forward is gone. `deck_not_found` (404) for a proposal
    that is not there, `deck_no_conversation` (409) when no tab of this machine can hold it."""
    found = await asyncio.to_thread(proposal_service.tier_and_row_holders, database, proposal_id)
    if found is None:
        raise_error(404, "deck_not_found", "その提案はありません", proposal=proposal_id)
    proposal, row_holders = found
    if proposal.tab in sessions_meta:
        return {**await tab_opener.open_tab(proposal.tab), "taken_over": False}
    holder = holder_tab(tiers_holding(proposal, row_holders), declaration, proposal=proposal_id)
    opened = await tab_opener.open_tab(holder)
    await asyncio.to_thread(proposal_service.hand_over, database, proposal_id, holder)
    notice_sender.tell(declaration.name, database, [Notice(NoticeKind.PROPOSAL_ASKING, holder, proposal_service.first_item_of(database, proposal_id),
                                                           proposal.summary or proposal.name)])
    return {**opened, "taken_over": True}

