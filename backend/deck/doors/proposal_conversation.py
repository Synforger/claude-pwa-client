"""The one door of "to the conversation" of a proposal: the tab that put it forward, opened as `tab_opener.py` opens a tab (a sleeping one is
woken). No other tab is ever given a proposal, and no fork or new tab is made for it: a proposal whose tab is gone has no conversation to go to
(`deck_tab_gone`, 404; the screen shows no "Talk ›" for it and gives the operator the button that takes it back, `POST /deck/operator/proposals/{book}/{proposal}/withdraw`). A proposal
that is not there is told so. Used by `routes/deck_operator.py`.
"""
from __future__ import annotations

import asyncio

from backend._common.errors import raise_error
from backend.deck.doors import tab_opener
from backend.deck.doors.tab_alive import tab_is_alive
from backend.deck.service import proposal_service
from backend.deck.store.deck_database import DeckDatabase


async def open_proposal_conversation(database: DeckDatabase, proposal_id: int) -> dict:
    """Open the conversation of the proposal `proposal_id`. → `tab_opener.open_tab`'s answer for the tab that put it forward. `deck_not_found` (404) for a
    proposal that is not there, `deck_tab_gone` (404) when that tab is gone."""
    proposal = await asyncio.to_thread(proposal_service.get_proposal, database, proposal_id)
    if proposal is None:
        raise_error(404, "deck_not_found", "その提案はありません", proposal=proposal_id)
    if not tab_is_alive(proposal.tab):
        raise_error(404, "deck_tab_gone", f"そのタブはもうありません: {proposal.tab}", tab=proposal.tab or "")
    return await tab_opener.open_tab(proposal.tab)
