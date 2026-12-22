"""The one door of the look at the requests made for the operator (`service/check_service.py`): in every declared book this machine has a file for (never the other machine's:
a book is looked at by the backend that holds it), the requests whose `done_check` holds are closed and the requests open the day after their due are asked about, the waiting rows past their next-check day and the rows whose due day follows something that moved are looked at (`service/follow_check_service.py`), and the
maker of each is told (`NoticeKind.CHECKED`, `NoticeKind.RECHECK`, `NoticeKind.NEXT_CHECK`, `NoticeKind.DUE_FOLLOW`). The maker is the tab that made the request when it is there, else the tab of its tier, else the tab of the nearest tier above
it that can hold the book (`tier_holder.py`, the way a question of the operator's finds its tab); a notice that finds none is kept as owed and sent again by the patrol
(`notice_sender.py`). Called by `check_loop.py`.
"""
from __future__ import annotations

import asyncio
import logging

from fastapi import HTTPException

from backend._common.state import sessions_meta
from backend.deck.doors import check_probe, notice_sender
from backend.deck.doors.open_books import database_of
from backend.deck.doors.tier_holder import holder_tab
from backend.deck.notice import Notice
from backend.deck.service import check_service, follow_check_service, milestone_question_service
from backend.deck.service.check_service import Look, RequestNotice
from backend.deck.store.book_declarations import read_declarations
from backend.deck.store.deck_database import DeckDatabase
from backend.deck.book_declaration import BookDeclaration

logger = logging.getLogger(__name__)


async def look_in_books(look: Look = check_probe.look) -> int:
    """One look in every declared book that has a file here. → how many requests it closed or asked about."""
    seen = 0
    for declaration in read_declarations().books:
        if not declaration.database_file.is_file():
            continue
        database = await asyncio.to_thread(database_of, declaration)
        told = await asyncio.to_thread(_look_in_book, database, look)
        for request in told:
            await _tell(declaration, database, request)
        seen += len(told)
    return seen


def _look_in_book(database: DeckDatabase, look: Look) -> list[RequestNotice]:
    milestone_question_service.refresh(database)
    return [*check_service.close_met_requests(database, look), *check_service.mark_owed_rechecks(database), *follow_check_service.mark_passed_next_checks(database),
            *follow_check_service.mark_moved_follows(database)]


async def _tell(declaration: BookDeclaration, database: DeckDatabase, request: RequestNotice) -> None:
    """Keep and send the notice to the maker of the request, and the notices the close made for other tabs."""
    to = await _maker_of(declaration, request)
    own = [Notice(request.kind, to, request.item_id, request.detail)] if to else []
    notices = [*own, *request.others]
    if notices:
        notice_sender.tell(declaration.name, database, notices)


async def _maker_of(declaration: BookDeclaration, request: RequestNotice) -> str:
    """What the notice is addressed to: the tab that made the request while it is there (a tab of this machine, or of the other machine), else its tier (the sender finds that tier's tab), placing the tier's tab when it has none;
    empty for a request nobody made but the operator, which nobody is told of."""
    creator = request.creator
    if creator.tab in sessions_meta or notice_sender.is_remote_tab(creator.tab):
        return creator.tab
    if not creator.tier:
        return ""
    if notice_sender.tab_for(creator.tier) is not None:
        return creator.tier
    try:
        return await holder_tab([creator.tier], declaration, item=request.item_id)
    except HTTPException as refused:
        logger.warning("deck check: no tab to tell for row %s of book %s (%s): the notice is kept owed", request.item_id, declaration.name, refused.detail)
        return creator.tier
