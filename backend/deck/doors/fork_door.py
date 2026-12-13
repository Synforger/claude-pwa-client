"""Forks the conversation of a tab that asked the operator a question while it has something else on hand, so that the fork talks
with the operator and the tab goes on. After a write that made a question of the operator's (a subtask with the operator as
assignee and the writing tab as `counterpart_tab`), `fork_for_question` counts what the tab has on hand (`fork_hands.py`), asks
`rules/fork_decision.py`, and, when a fork is wanted, opens the fork of the tab's conversation up to its latest finished turn,
makes the fork the row's `counterpart_tab` and tells it (`NoticeKind.FORKED`, which carries the row). The fork is named after
the task the question is under (none for a question under a standing row) and the question (`rules/fork_title.py`). The fork is marked
with the row it holds (`SessionDef.deck_fork`). A fork that cannot be made leaves the row with the tab and is logged; a question
is never lost for it. Used by `routes/deck.py`.
"""
from __future__ import annotations

import asyncio
import logging

from backend._common.state import save_sessions_meta, sessions_meta
from backend.deck.book_declaration import BookDeclaration
from backend.deck.doors import fork_hands, notice_sender
from backend.deck.doors.caller import Caller
from backend.deck.notice import Notice
from backend.deck.refused import Refused
from backend.deck.rules.fork_decision import ForkReason, fork_reason
from backend.deck.rules.fork_title import fork_title
from backend.deck.service import item_service, read_service
from backend.deck.store.deck_database import DeckDatabase
from backend.deck.vocabulary import CLOSED_STATES, OPERATOR, Level, NoticeKind
from backend.routes.sessions import delete_session, open_fork

logger = logging.getLogger(__name__)


def fork_mark(book: str, item_id: int) -> str:
    """What `SessionDef.deck_fork` holds for the fork of a row: `<book>:<row id>`."""
    return f"{book}:{item_id}"


def split_fork_mark(mark: str) -> tuple[str, int] | None:
    """The book and the row a `deck_fork` mark names, None for a mark that is not one."""
    book, _, number = mark.rpartition(":")
    return (book, int(number)) if book and number.isdigit() else None


async def fork_for_question(caller: Caller, declaration: BookDeclaration, database: DeckDatabase, item_id: int) -> str | None:
    """Fork the conversation of the writing tab for the question `item_id` when it has something else on hand. → the fork's
    tab id, None when no fork was wanted or made. Called from the event loop after the write went in."""
    try:
        item = await asyncio.to_thread(read_service.get_item, database, item_id)
        if item is None or not _is_question_of_tab(item, caller.tab_id):
            return None
        reason = fork_reason(await asyncio.to_thread(fork_hands.hands_of, database, caller.tab_id, item_id))
        if reason is None:
            return None
        task = await asyncio.to_thread(_task_title_of, database, item)
        return await _fork(caller, declaration, database, item_id, fork_title(task, item.title, item.title), reason)
    except Exception:  # noqa: BLE001 (the question stays with the tab, whatever went wrong)
        logger.exception("deck fork not made book=%s item=%s tab=%s", declaration.name, item_id, caller.tab_id)
        return None


def _task_title_of(database: DeckDatabase, question) -> str | None:
    """The title of the row the question is under, None for a question under a standing row (the tab's `判断待ち` takes a decision
    that has no task of its own, and says nothing of what the question is about)."""
    above = read_service.get_item(database, question.parent_id) if question.parent_id is not None else None
    return None if above is None or above.permanent_key is not None else above.title


def _is_question_of_tab(item, tab_id: str) -> bool:
    return (item.level is Level.SUBTASK and item.assignee == OPERATOR and item.counterpart_tab == tab_id
            and item.state not in CLOSED_STATES)


async def _fork(caller: Caller, declaration: BookDeclaration, database: DeckDatabase, item_id: int, title: str,
                reason: ForkReason) -> str:
    fork = await open_fork(caller.tab_id, None, title=title)
    fork.deck_fork = fork_mark(declaration.name, item_id)
    save_sessions_meta()
    try:
        await asyncio.to_thread(item_service.update_item, database, caller.writer, item_id, {"counterpart_tab": fork.id})
    except Refused:
        await close_fork(fork.id)
        raise
    notice_sender.tell(declaration.name, database, [Notice(NoticeKind.FORKED, fork.id, item_id, reason.value)])
    logger.info("deck fork made book=%s item=%s tab=%s fork=%s reason=%s", declaration.name, item_id, caller.tab_id, fork.id, reason.value)
    return fork.id


async def close_fork(fork_id: str) -> None:
    """Close a fork of Deck: the tab goes, as when the operator closes it. Its conversation record stays."""
    if fork_id in sessions_meta:
        await delete_session(fork_id)
