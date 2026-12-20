"""The one door of "to the conversation" of a proposal: the tab that put it forward, opened as `tab_opener.py` opens a tab (a sleeping one is woken). When that tab is gone
the conversation is the tab of the tier that put it forward (else the tiers above it, as `tier_holder.py` finds it for a row of the operator's), opened the same way. No fork and no
new tab is made for the proposal, and the tab it goes to is not handed the proposal: the screen only moves to it, and the proposal is read in `tabs deck`. A proposal that is not there
is told so (`deck_not_found`, 404). The operator's button that takes a proposal back (`POST /deck/operator/proposals/{book}/{proposal}/withdraw`) stays for the proposal whose tab is gone. Used by `routes/deck_operator.py`.
"""
from __future__ import annotations

import asyncio

from backend._common.errors import raise_error
from backend.deck.book_declaration import BookDeclaration
from backend.deck.doors import tab_opener
from backend.deck.doors.tab_alive import tab_is_alive
from backend.deck.doors.tier_holder import holder_tab
from backend.deck.service import proposal_service
from backend.deck.store.deck_database import DeckDatabase


async def open_proposal_conversation(declaration: BookDeclaration, database: DeckDatabase, proposal_id: int) -> dict:
    """Open the conversation of the proposal `proposal_id`. → `tab_opener.open_tab`'s answer for the tab that put it forward, or for the tab of its tier when that tab is gone.
    `deck_not_found` (404) for a proposal that is not there, `deck_no_conversation` (409) only when this machine has no tab, no tier above and no agent of the book to hold it."""
    proposal = await asyncio.to_thread(proposal_service.get_proposal, database, proposal_id)
    if proposal is None:
        raise_error(404, "deck_not_found", "その提案はありません", proposal=proposal_id)
    if tab_is_alive(proposal.tab):
        return await tab_opener.open_tab(proposal.tab)
    return await tab_opener.open_tab(await holder_tab([proposal.tier], declaration, proposal=proposal_id))
