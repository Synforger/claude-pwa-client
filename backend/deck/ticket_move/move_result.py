"""What came of moving each open ticket into Deck, and how the moves are counted and worded. A ticket is `created` (its row was
made and it was closed), `existed` (its row was there already, from a run that stopped before closing it, so it was only
closed) or `left` (it stays open, with the code of why). Pure. Used by `doors/ticket_mover.py` and the tests.
"""
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

CREATED = "created"
EXISTED = "existed"
LEFT = "left"
#: The key of a row made from a ticket (`<name>:<ticket id>`, the `source` of `tabs deck add`)
SOURCE_NAME = "ticket"
#: The last word a moved ticket is closed with
MOVED_WORDS = "Deck #{book}#{row} へ移した"


@dataclass(frozen=True, slots=True)
class TicketMove:
    """What happened to one ticket. `reason` is a short code (`no_owner`, `deck_refused`, ...), never words of the ticket."""

    ticket: str
    result: str
    book: str = ""
    row: int | None = None
    reason: str = ""


@dataclass(frozen=True, slots=True)
class MoveCounts:
    created: int
    existed: int
    left: int


def moved_words(book: str, row: int) -> str:
    """The last word of a ticket moved to the row `row` of `book`."""
    return MOVED_WORDS.format(book=book, row=row)


def counts_of(moves: Sequence[TicketMove]) -> MoveCounts:
    """How many tickets were made into a row, found with their row already, and left open."""
    return MoveCounts(created=sum(move.result == CREATED for move in moves), existed=sum(move.result == EXISTED for move in moves),
                      left=sum(move.result == LEFT for move in moves))


def summary_of(moves: Sequence[TicketMove]) -> str:
    """The counts as one log line, then the ids of the tickets left with their codes. No title and no word of a ticket."""
    counts = counts_of(moves)
    line = f"created={counts.created} existed={counts.existed} left={counts.left}"
    left = "".join(f" {move.ticket}={move.reason or 'unknown'}" for move in moves if move.result == LEFT)
    return f"{line}{left}"
