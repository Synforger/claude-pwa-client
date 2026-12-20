"""The look at the requests made for the operator that this machine's backend does every ten minutes (`check_loop.py`): the requests whose `done_check` holds are
closed as done with a one-line proof, by Deck's own writer (`CHECK_WRITER`), and the requests that are still open the day after their due are marked as asked
(`rules/request_recheck.py`). It decides and writes the book; whom to tell is returned, and the mouth that took the look tells them (`doors/check_door.py`).
The look at the machine is `look`, a parameter, so that a test names what the machine says. Used by `doors/check_door.py`.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Callable

from backend.deck.item import Item
from backend.deck.notice import Notice
from backend.deck.refused import Refused
from backend.deck.rules import done_check_rules
from backend.deck.rules.done_check_rules import DoneCheck, Verdict
from backend.deck.rules.request_recheck import RECHECK_KEY, Creator, creator_of, is_open_request, recheck_day, recheck_is_owed
from backend.deck.service import item_service, read_service
from backend.deck.service.change_result import ChangeResult
from backend.deck.store import event_log
from backend.deck.store.deck_database import DeckDatabase
from backend.deck.vocabulary import EventKind, NoticeKind, State
from backend.deck.writer import CHECK_WRITER

logger = logging.getLogger(__name__)

Look = Callable[[DoneCheck], Verdict]


@dataclass(frozen=True, slots=True)
class RequestNotice:
    """What is owed to the maker of a request: `kind` and `detail` of the notice, `item_id` the row and `creator` who made it (the mouth finds the tab: the tab that made it,
    else the tab that holds its tier). `others` are the notices the close itself made for other tabs (a row that waited for this one)."""

    kind: NoticeKind
    item_id: int
    detail: str
    creator: Creator
    others: tuple[Notice, ...] = ()


def close_met_requests(database: DeckDatabase, look: Look, *, at: str | None = None) -> list[RequestNotice]:
    """Close, as done, each open request whose `done_check` holds. A check that is not met, or could not be looked at, leaves the request open (the look is
    tried again at the next pass); a line that is not a check any more is logged. → the notice of each request closed."""
    items = read_service.list_items(database)
    events = _events_by_row(database)
    told: list[RequestNotice] = []
    for item in items:
        if item.done_check is None or not is_open_request(item):
            continue
        check = done_check_rules.parse_check(item.done_check)
        if isinstance(check, str):
            logger.warning("deck check: row %s has a done_check that is not a check (%s)", item.id, check)
            continue
        verdict = look(check)
        if not verdict.met:
            logger.info("deck check: row %s not met: %s", item.id, verdict.detail)
            continue
        closed = _close(database, item, check, verdict, at)
        if closed is not None:
            proof, result = closed
            told.append(RequestNotice(NoticeKind.CHECKED, item.id or 0, proof, creator_of(item, events.get(item.id or 0, ())) or Creator(item.counterpart_tab or ""), result.notices))
    return told


def mark_owed_rechecks(database: DeckDatabase, *, at: str | None = None) -> list[RequestNotice]:
    """Put the question "is it still needed" for each open request that is past its due day and was not asked for that day: the mark goes into the record of the
    row first, in one write with the check that it was not put by another look, then the notice is returned. A request made by the operator themselves, or whose maker the record
    does not say, is not asked. → the notice of each question put."""
    events = _events_by_row(database)
    today = database.today()
    told: list[RequestNotice] = []
    for item in read_service.list_items(database):
        record = events.get(item.id or 0, ())
        if not recheck_is_owed(item, record, today):
            continue
        creator = creator_of(item, record)
        day = recheck_day(item)
        if creator is None or day is None or not _put_mark(database, item, day, at):
            continue
        told.append(RequestNotice(NoticeKind.RECHECK, item.id or 0, day, creator))
    return told


def _close(database: DeckDatabase, item: Item, check: DoneCheck, verdict: Verdict, at: str | None) -> tuple[str, ChangeResult] | None:
    now = database.stamp(at)
    proof = done_check_rules.proof_line(check, verdict, now)
    try:
        result = item_service.move_state(database, CHECK_WRITER, item.id or 0, State.DONE, evidence=proof, at=at)
    except Refused as refused:
        logger.warning("deck check: row %s met its check but the close was refused: %s", item.id, "; ".join(refused.said()))
        return None
    return proof, result


def _put_mark(database: DeckDatabase, item: Item, day: str, at: str | None) -> bool:
    """Write the line that says the question was put for `day`, unless the record already has it (a look that came in between). → whether it was written."""
    now = database.stamp(at)
    with database.transaction() as connection:
        if any(event.kind is EventKind.NOTED and event.payload.get(RECHECK_KEY) == day for event in event_log.read(connection, item.id)):
            return False
        event_log.append(connection, item.id or 0, now, CHECK_WRITER, EventKind.NOTED, {RECHECK_KEY: day})
    return True


def _events_by_row(database: DeckDatabase) -> dict[int, list]:
    found: dict[int, list] = {}
    for event in read_service.events_of(database):
        found.setdefault(event.item_id, []).append(event)
    return found
