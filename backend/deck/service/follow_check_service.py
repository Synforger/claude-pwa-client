"""The look at the days of the rows that the backend does with the look at the requests (`doors/check_door.py`, every ten minutes; no timer of its own): a waiting row whose next-check day has
passed is told to the tier that holds it, once for each day; a row whose due day was fitted to a deadline, an event or the due day of the row it comes after is told to the tier that holds it when that moved
(`rules/follow_moves.py`). Each telling is written first as a line of the record in one write with the check that it was not written by another look. It decides and writes the book; whom to tell is
returned as `RequestNotice` (the mouth finds the tab). Used by `doors/check_door.py`.
"""
from __future__ import annotations

from backend.deck.item import Item
from backend.deck.rules.follow_moves import (
    FOLLOW_KEY, NEXT_CHECK_KEY, followed_row, followed_value, last_seen, moved_detail, next_check_was_told,
)
from backend.deck.rules.operator_do import is_operator_do
from backend.deck.rules.request_recheck import Creator
from backend.deck.rules.wait_rules import is_asked_a_day, next_check_has_passed
from backend.deck.service import read_service
from backend.deck.service.check_service import RequestNotice
from backend.deck.service.follow_service import holder_of
from backend.deck.store import calendar_rows, event_log
from backend.deck.store.deck_database import DeckDatabase
from backend.deck.vocabulary import EventKind, NoticeKind
from backend.deck.writer import CHECK_WRITER


def mark_passed_next_checks(database: DeckDatabase, *, at: str | None = None) -> list[RequestNotice]:
    """Tell, for each waiting row that is past its next-check day and was not told for that day, the tier that holds it. → the notice of each."""
    events = _events_by_row(database)
    today = database.today()
    told: list[RequestNotice] = []
    for item in read_service.list_items(database):
        day = item.next_check
        holder = holder_of(item)
        if day is None or not holder or is_operator_do(item) or not is_asked_a_day(item) or not next_check_has_passed(item, today):
            continue
        if next_check_was_told(day, events.get(item.id or 0, ())) or not _put_mark(database, item, {NEXT_CHECK_KEY: day}, at, lambda record: next_check_was_told(day, record)):
            continue
        told.append(RequestNotice(NoticeKind.NEXT_CHECK, item.id or 0, day, Creator(tier=holder)))
    return told


def mark_moved_follows(database: DeckDatabase, *, at: str | None = None) -> list[RequestNotice]:
    """Look at what the due day of each open row is fitted to. A first look only notes where it stands; a later look that finds it elsewhere tells the tier that holds the row. → the notice of each move."""
    items = read_service.list_items(database)
    by_id = {item.id: item for item in items}
    wanted = [(item, follow) for item in items if (follow := followed_row(item)) is not None]
    if not wanted:
        return []
    events = _events_by_row(database)
    event_times = _event_times(database, [follow.target for _, follow in wanted if follow.kind == "event"])
    told: list[RequestNotice] = []
    for item, follow in wanted:
        record = events.get(item.id or 0, ())
        now_value = followed_value(follow, by_id, event_times)
        before = last_seen(follow, record)
        if before == now_value:
            continue
        mark = {FOLLOW_KEY: {"target": follow.line, "seen": now_value}}
        if not _put_mark(database, item, mark, at, lambda found, target=follow: last_seen(target, found) == now_value):
            continue
        holder = holder_of(item)
        if before is not None and holder:
            told.append(RequestNotice(NoticeKind.DUE_FOLLOW, item.id or 0, moved_detail(follow, before, now_value), Creator(tier=holder)))
    return told


def _put_mark(database: DeckDatabase, item: Item, payload: dict, at: str | None, already) -> bool:
    """Write the line of the record that says what was seen, unless the record already holds it (`already` reads the record again inside the write: a look that came in between). → whether it was written."""
    now = database.stamp(at)
    with database.transaction() as connection:
        if already(event_log.read(connection, item.id)):
            return False
        event_log.append(connection, item.id or 0, now, CHECK_WRITER, EventKind.PATROLLED, payload)
    return True


def _event_times(database: DeckDatabase, entry_ids: list[str]) -> dict[str, tuple[str, str]]:
    with database.reading() as connection:
        found = {entry_id: calendar_rows.entry_times_of(connection, entry_id) for entry_id in dict.fromkeys(entry_ids)}
    return {entry_id: times for entry_id, times in found.items() if times is not None}


def _events_by_row(database: DeckDatabase) -> dict[int, list]:
    found: dict[int, list] = {}
    for event in read_service.events_of(database):
        found.setdefault(event.item_id, []).append(event)
    return found
