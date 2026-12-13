"""Forks the conversation of a tab that asked the operator a question while it has something else on hand, so that the fork talks
with the operator and the tab goes on. After a write that made a question of the operator's (a subtask with the operator as
assignee and the writing tab as `counterpart_tab`), `fork_for_question` counts what the tab has on hand (`fork_hands.py`), asks
`rules/fork_decision.py`, and, when a fork is wanted, opens the fork of the tab's conversation up to its latest finished turn,
makes the fork the row's `counterpart_tab` and tells it (`NoticeKind.FORKED`, which carries the row). The fork is named after
the task the question is under (none for a question under a standing row) and the question (`rules/fork_title.py`). The fork is marked
with the row it holds (`SessionDef.deck_fork`). A fork that cannot be made leaves the row with the tab and is logged; a question
is never lost for it. The same fork is made when the operator presses "to the conversation" on a question whose tab is at work
(`fork_for_visit`, `rules/visit_fork_decision.py`): the tab goes on and the fork talks with the operator. Used by `routes/deck.py` and
`doors/row_conversation.py`.
"""
from __future__ import annotations

import asyncio
import logging

import backend.jsonl.jsonl_watcher as jsonl_watcher
from backend._common.state import save_sessions_meta, sessions_meta
from backend.deck.book_declaration import BookDeclaration
from backend.deck.doors import fork_hands, notice_sender
from backend.deck.doors.caller import OPERATOR_WRITER, Caller
from backend.deck.notice import Notice
from backend.deck.refused import Refused
from backend.deck.rules.fork_decision import ForkReason, fork_reason
from backend.deck.rules.fork_title import fork_title
from backend.deck.rules.visit_fork_decision import VisitFacts, forks_the_visit
from backend.deck.service import item_service, read_service
from backend.deck.writer import Writer
from backend.deck.store.deck_database import DeckDatabase
from backend.deck.vocabulary import CLOSED_STATES, OPERATOR, Level, NoticeKind
from backend.routes.overview import is_busy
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
        return await _fork(caller.tab_id, caller.writer, declaration, database, item, await _title_of(database, item), reason)
    except Exception:  # noqa: BLE001 (the question stays with the tab, whatever went wrong)
        logger.exception("deck fork not made book=%s item=%s tab=%s", declaration.name, item_id, caller.tab_id)
        return None


async def fork_for_visit(declaration: BookDeclaration, database: DeckDatabase, item) -> str | None:
    """Fork the conversation of the tab that holds the question `item` when the operator comes to talk and the tab is at work
    (`rules/visit_fork_decision.py`). → the fork's tab id, None when the operator is sent to the tab itself (also when the fork
    could not be made, which is logged). Called from the event loop."""
    tab_id = item.counterpart_tab
    meta = sessions_meta.get(tab_id or "")
    if meta is None or not _is_question_of_tab(item, meta.id) or not is_busy(meta.id):
        return None
    try:
        facts = VisitFacts(is_working=True, is_fork_or_child=meta.child or meta.parent_id is not None,
                           has_conversation=jsonl_watcher.get_jsonl_for(meta.id) is not None,
                           cache_is_warm=(await asyncio.to_thread(fork_hands.cache_of, meta.id)).is_warm)
        if not forks_the_visit(facts):
            return None
        return await _fork(meta.id, OPERATOR_WRITER, declaration, database, item, await _title_of(database, item), ForkReason.AT_WORK)
    except Exception:  # noqa: BLE001 (the operator is sent to the tab, whatever went wrong)
        logger.exception("deck fork not made for a visit book=%s item=%s tab=%s", declaration.name, item.id, meta.id)
        return None


async def _title_of(database: DeckDatabase, question) -> str:
    """The name of the fork that holds `question`: `<the task it is under> › <the question>` (`rules/fork_title.py`)."""
    return fork_title(await asyncio.to_thread(_task_title_of, database, question), question.title, question.title)


def _task_title_of(database: DeckDatabase, question) -> str | None:
    """The title of the row the question is under, None for a question under a standing row (the tab's `判断待ち` takes a decision
    that has no task of its own, and says nothing of what the question is about)."""
    above = read_service.get_item(database, question.parent_id) if question.parent_id is not None else None
    return None if above is None or above.permanent_key is not None else above.title


def _is_question_of_tab(item, tab_id: str) -> bool:
    return (item.level is Level.SUBTASK and item.assignee == OPERATOR and item.counterpart_tab == tab_id
            and item.state not in CLOSED_STATES)


async def _fork(tab_id: str, writer: Writer, declaration: BookDeclaration, database: DeckDatabase, item, title: str,
                reason: ForkReason) -> str:
    """Fork the conversation of `tab_id` to hold the question `item`, written as `writer`."""
    item_id = item.id or 0
    fork = await open_fork(tab_id, None, title=title)
    fork.deck_fork = fork_mark(declaration.name, item_id)
    save_sessions_meta()
    try:
        await asyncio.to_thread(item_service.update_item, database, writer, item_id, {"counterpart_tab": fork.id})
    except Refused:
        await close_fork(fork.id)
        raise
    notice_sender.tell(declaration.name, database, [Notice(NoticeKind.FORKED, fork.id, item_id, reason.value)])
    logger.info("deck fork made book=%s item=%s tab=%s fork=%s reason=%s", declaration.name, item_id, tab_id, fork.id, reason.value)
    return fork.id


async def close_fork(fork_id: str) -> None:
    """Close a fork of Deck: the tab goes, as when the operator closes it. Its conversation record stays."""
    if fork_id in sessions_meta:
        await delete_session(fork_id)
