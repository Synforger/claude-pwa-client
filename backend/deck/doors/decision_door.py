"""What the operator's decision of a proposal does in a book: decide the whole proposal, decide one entry, take the proposal back, confirm a row of no proposal.
The one body of each, used by the operator's own doors (`routes/deck_operator.py`, the writer `OPERATOR_WRITER`) and by the door that takes a decision the other machine
carried (`routes/deck_peer.py`, the same operator but written down as one who used the other machine's screen: `peer_writer`). Each writes in a thread, wakes the screens of
the book and tells the tab that put the proposal forward (the notice is kept and sent by this machine, the one that holds the proposal). A refusal is raised as the same HTTP error.
"""
from __future__ import annotations

import asyncio
from typing import Any, Callable, TypeVar

from backend.deck.book_declaration import BookDeclaration
from backend.deck.doors import book_reader, deck_wake, notice_sender
from backend.deck.doors.refusal import raise_refused
from backend.deck.refused import Refused
from backend.deck.service import item_service, proposal_service
from backend.deck.store.deck_database import DeckDatabase
from backend.deck.vocabulary import State, WriterKind
from backend.deck.writer import Writer
from backend._common.errors import raise_error

Result = TypeVar("Result")

#: What the record keeps as the writer of an operator who used the screen of another machine: `operator@<that machine's name here>`.
VIA = "@"


def peer_writer(machine: str) -> Writer:
    """The operator, written down as one who decided on the screen of `machine` (a human; the record shows which screen)."""
    return Writer(WriterKind.HUMAN, f"operator{VIA}{machine}")


async def _in_thread(work: Callable[[], Result]) -> Result:
    try:
        return await asyncio.to_thread(work)
    except Refused as error:
        raise_refused(error)


async def _write(declaration: BookDeclaration, work: Callable[[], Result]) -> Result:
    result = await _in_thread(work)
    deck_wake.changed(declaration.name)
    return result


async def decide(declaration: BookDeclaration, database: DeckDatabase, writer: Writer, proposal: int, note: str | None) -> dict[str, Any]:
    """Decide the whole proposal by what it recommends, with the operator's sentence."""
    decision = await _write(declaration, lambda: proposal_service.decide(database, writer, proposal, book=declaration.name, note=note))
    told = notice_sender.tell(declaration.name, database, decision.notices)
    return {"ok": True, "settled": decision.settled, "left": decision.left, "told": told}


async def decide_entry(declaration: BookDeclaration, database: DeckDatabase, writer: Writer, proposal: int, entry: int, note: str | None = None) -> dict[str, Any]:
    """Decide one entry of a proposal, with the operator's sentence when there is one (the screen decides the entries that pass one by one, the sentence with the last)."""
    decision = await _write(declaration, lambda: proposal_service.decide_entry(database, writer, proposal, entry, book=declaration.name, note=note))
    told = notice_sender.tell(declaration.name, database, decision.notices)
    return {"ok": True, "settled": decision.settled, "left": decision.left, "told": told}


async def withdraw(declaration: BookDeclaration, database: DeckDatabase, writer: Writer, proposal: int, note: str | None) -> dict[str, Any]:
    """Take a proposal back, with the operator's sentence; the tab that put it forward is told (when it is still there)."""
    if await asyncio.to_thread(proposal_service.get_proposal, database, proposal) is None:
        raise_error(404, "deck_not_found", "その提案はありません", proposal=proposal)
    taken = await _write(declaration, lambda: proposal_service.withdraw_noted(database, writer, proposal, note=note))
    alive = tuple(notice for notice in taken.notices if notice_sender.tab_for(notice.to) is not None)
    told = notice_sender.tell(declaration.name, database, alive)
    return {"ok": True, "taken": taken.taken, "told": told}


async def confirm_row(declaration: BookDeclaration, database: DeckDatabase, writer: Writer, item_id: int) -> dict[str, Any]:
    """Confirm a provisional row (it moves to todo): what the "Pass" of a row of no proposal does."""
    await _write(declaration, lambda: item_service.move_state(database, writer, item_id, State.TODO))

    def read_row() -> dict[str, Any]:
        found = next((row for row in book_reader.read_rows(database, declaration.name) if row["id"] == item_id), None)
        if found is None:
            raise Refused(["not_found"])
        return found

    return {"ok": True, "item": await _in_thread(read_row)}
