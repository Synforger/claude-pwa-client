"""Telling the tabs about the rows that no longer fit the rules, once, when Deck is deployed: the pass reads every book this machine declares (never the other
machine's: a book is read by the backend that holds it), finds the rows and entries the rules would refuse now (`service/follow_service.py`), and
keeps one notice (`off_rule`) for each tab or tier that holds some, with the lines it has not been told yet. What was told is the notices kept before, so a
second deploy says nothing of a row that was told and tells of one that is new. The send is the one of every notice (`doors/notice_sender.py`, which keeps what
cannot be delivered and sends it again). Called by `loops.py` once after the start of the backend.
"""
from __future__ import annotations

import asyncio
import re
from dataclasses import replace

from backend._common.state import sessions_meta
from backend.deck.doors import notice_sender
from backend.deck.doors.open_books import database_of
from backend.deck.notice import Notice
from backend.deck.service import follow_service, pending_notice_service
from backend.deck.store.book_declarations import read_declarations
from backend.deck.store.deck_database import DeckDatabase
from backend.deck.vocabulary import NoticeKind

# How many lines one message carries (more are kept as the next message).
LINES_PER_NOTICE = 25
_ROW_NUMBER = re.compile(r"^#(\d+)")


def owed_notices(database: DeckDatabase) -> list[Notice]:
    """The `off_rule` notices this book owes: for each one to tell, the lines it has not been told, in messages of `LINES_PER_NOTICE` lines. The one to tell
    is the tab that put an entry forward while it is there (a tab of this machine, or of the other machine), else its tier (a tab that is gone is not written to)."""
    off = [replace(found, to=found.to if found.to in sessions_meta or notice_sender.is_remote_tab(found.to) or found.to == found.tier else found.tier or found.to) for found in follow_service.rows_off_the_rules(database)]
    lines = follow_service.untold_lines(off, pending_notice_service.sent_details(database, NoticeKind.OFF_RULE))
    notices: list[Notice] = []
    for to, mine in lines.items():
        for start in range(0, len(mine), LINES_PER_NOTICE):
            chunk = mine[start:start + LINES_PER_NOTICE]
            first = _ROW_NUMBER.match(chunk[0])
            notices.append(Notice(NoticeKind.OFF_RULE, to, int(first.group(1)) if first else 0, "\n".join(chunk)))
    return notices


async def follow_books() -> int:
    """Tell the owners of the rows that do not fit the rules, in every declared book this machine has a file for. → how many notices were kept (and sent)."""
    kept = 0
    for declaration in read_declarations().books:
        if not declaration.database_file.is_file():
            continue
        database = await asyncio.to_thread(database_of, declaration)
        notices = await asyncio.to_thread(owed_notices, database)
        if notices:
            notice_sender.tell(declaration.name, database, notices)
            kept += len(notices)
    return kept
