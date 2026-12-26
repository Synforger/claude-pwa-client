"""Whether a tier can read a book (`tier_reads_book`, the one judgement), and the refusal of an assignee that cannot read the book of its row. A book that declares a boundary is read only by the tiers
that may read its place: the tier whose folder lies in that boundary (`default_book`: the book of the boundary its folder is in) needs no answer, and any other tier is judged by
the guard from the folder it works in (`peers.py --covers-place`, as `book_access` asks for a tab, with no session: the boundaries the folder lies in, those around it and those its reads file names), so a tier that reads
several boundaries (the one above the company's books) is an assignee of each of them, and a tier the guard says may not read the place is not. A row in a book that names as its assignee a tier that cannot read it
is one that tier can be told about (`assigned`) and cannot open: the write is refused as `assignee_cannot_read_book:<tier id>`. What cannot be judged passes: a book with no boundary, an assignee that is not a tier id
(`operator`), a tier whose agent or folder is not on this machine. A machine with no guard command judges only by the folder (the own book). Used by `routes/deck.py`, after the parties of a write are resolved,
and by `doors/tier_holder.py`, which does not move a question to a tier that cannot read its book.
"""
from __future__ import annotations

from typing import Any, Mapping

from backend.deck.book_declaration import BookDeclaration
from backend.deck.doors.guard_commands import covers_command
from backend.deck.doors.tier_folders import folders_of_tier
from backend.deck.refused import Refused
from backend.deck.rules.default_book import default_book
from backend.deck.store.book_declarations import read_declarations
from backend.tickets import guard_command

REFUSED_CODE = "assignee_cannot_read_book"
#: The session the guard is asked about for a tier: none (a session id that holds no mark and runs nowhere), so that only the folder the tier works in counts.
NO_SESSION = "00000000-0000-0000-0000-000000000000"


async def refuse_assignee_who_cannot_read(fields: Mapping[str, Any], declaration: BookDeclaration) -> None:
    """Raise `Refused` (`assignee_cannot_read_book:<tier id>`) when `fields` (parties already resolved) name as `assignee` or `reviewer` a tier of
    this machine that does not read the book `declaration`. A write that names neither passes."""
    for name in ("assignee", "reviewer"):
        named = fields.get(name)
        if isinstance(named, str) and not await tier_reads_book(named.strip(), declaration):
            raise Refused([f"{REFUSED_CODE}:{named.strip()}"])


async def tier_reads_book(tier_id: str, declaration: BookDeclaration) -> bool:
    """Whether the tier `tier_id` can read the book `declaration`: false only for a tier of this machine whose folder is outside the boundary
    of a book that has one and that the guard says may not read the place of the book (a tier whose folder reaches the boundary, as the one
    above several books does, reads it). A name that cannot be judged (no boundary, not a tier id, an agent or folder not on this machine) is true."""
    if declaration.boundary is None:
        return True
    folders = folders_of_tier(tier_id)
    if folders is None or default_book(read_declarations(), folders.tier_folder) == declaration.name:
        return True
    command = covers_command()
    if command is None:
        return False
    names = {"session": NO_SESSION, "place": str(declaration.place), "folder": str(folders.tier_folder)}
    return (await guard_command.run_command(command, names)).status == 0
