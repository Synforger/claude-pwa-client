"""The operator asks, from the ticket screen, for a decision a tab went on with to be undone (`ticket_decided.py`): check the
decision is there and not undone yet, write the `overturned` line, queue it for the tab that holds the ticket and start
delivering it (`answer_delivery.py`). It is the operator's own word, so the guard judges nothing; the holder only has to have
read the ticket's boundary. The ticket's state does not change. Called by `routes/tickets.py`.
"""
from __future__ import annotations

import asyncio

from backend._common.errors import raise_error
from backend.tickets import answer_delivery, answer_queue, ticket_decided, ticket_entry, ticket_file, ticket_places, ticket_service
from backend.tickets.answer_queue import AnswerKey
from backend.tickets.ticket_index import IndexRow


def _refuse_unless_open_decision(row: IndexRow, entries: list[dict], ticket: str, decided_at: str) -> None:
    """Refuses, in this order: a ticket no tab holds (`ticket_no_holder`), a time that is no decision of the ticket
    (`ticket_no_decided`) and a decision already asked to be undone (`ticket_already_overturned`). A closed ticket is
    refused before this, by `ticket_service.row_of`."""
    if not row.holder:
        raise_error(409, "ticket_no_holder", "この票を持つタブがありません。 渡す先を選んでください", id=ticket)
    if ticket_decided.decision_at(entries, decided_at) is None:
        raise_error(409, "ticket_no_decided", "画面が見ていた決めは、 この票にありません。 見直してください", id=ticket)
    if decided_at in ticket_decided.overturned_ats(entries):
        raise_error(409, "ticket_already_overturned", "その決めは、 もう戻すよう伝えてあります", id=ticket)


async def overturn(ticket: str, decided_at: str, text: str) -> dict:
    """Take the operator's asking for the decision written at `decided_at` to be undone, with a word of theirs in `text` (= may be
    empty). → `{"ok", "id", "queued"}`; the tab that holds the ticket is told in the background."""
    row = ticket_service.row_of(ticket, open_only=True)
    folder = await ticket_places.folder_for(row.place_key)
    entries = await asyncio.to_thread(ticket_file.read, folder, ticket)
    _refuse_unless_open_decision(row, entries, ticket, decided_at)
    key = AnswerKey(ticket, decided_at)
    entry = ticket_entry.make_entry(ticket_entry.OVERTURNED, ticket_entry.CLIENT_WRITER, text.strip(),
                                    at=ticket_service.now(), decided_at=decided_at)

    def still_the_same(current: IndexRow) -> None:
        # checked again under the lock: another change may have landed since the file was read
        _refuse_unless_open_decision(current, ticket_file.read(folder, ticket), ticket, decided_at)

    await asyncio.to_thread(ticket_service.write_entry, ticket, folder, entry, None, check=still_the_same,
                            after=lambda: answer_queue.add(key))
    answer_delivery.start_delivery(key)
    return {"ok": True, "id": ticket, "queued": True}
