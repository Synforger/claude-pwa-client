"""Put a task or a request out to its reviewer, and pass it or send it back: each in one transaction with its lines of the record, giving back the tab to
tell. The judgement is `rules/submission_rules.py` (and the rules of a move for the way into review); a refused write raises `Refused` and writes
nothing. Called by the HTTP mouths of the tabs and of the operator's screen.
"""
from __future__ import annotations

import sqlite3

from backend.deck.item import Item
from backend.deck.refused import Refused
from backend.deck.rules.approval_line import writer_words
from backend.deck.rules.notices import review_asked_notice, review_verdict_notice
from backend.deck.rules.submission_rules import VERDICT_KEY, note_problems, submit_problems, verdict_problems
from backend.deck.service import item_service
from backend.deck.service.change_result import ChangeResult
from backend.deck.store import event_log, item_rows
from backend.deck.store.deck_database import DeckDatabase
from backend.deck.vocabulary import EventKind, State
from backend.deck.writer import Writer

PASS = "pass"
FIX = "fix"


def submit(database: DeckDatabase, writer: Writer, item_id: int, note: str | None, *, reviewer: str | None = None,
           at: str | None = None) -> ChangeResult:
    """Put the row out: it goes from `doing` into `review` with `note` (what to look at: a sentence and a link) and no pass, for `reviewer` when one
    is named, else the one the row holds. Only the tier that holds the row."""
    now = database.stamp(at)
    with database.transaction() as connection:
        held = _load(connection, item_id)
        _refuse(submit_problems(held, writer) or note_problems(note))
        if reviewer is not None and reviewer.strip():
            item_service.update_within(connection, now, writer, item_id, {"reviewer": reviewer})
        before = _load(connection, item_id)
        noted = before.with_changes(review_note=(note or "").strip(), review_passed_at=None, updated_at=now)
        item_rows.replace(connection, noted)
        event_log.append(connection, item_id, now, writer, EventKind.FIELDS_CHANGED,
                         {"review_note": {"from": before.review_note, "to": noted.review_note}})
        moved = item_service.move_within(connection, now, writer, item_id, State.REVIEW)
        notice = review_asked_notice(before, moved.item, writer)
        return ChangeResult(moved.item, (notice,) if notice else ())


def judge(database: DeckDatabase, writer: Writer, item_id: int, verdict: str, *, reason: str | None = None, at: str | None = None) -> ChangeResult:
    """Pass the row (`PASS`: it goes back to work with the time it was passed, and may be done) or send it back (`FIX`: it goes back to work, the
    `reason` kept in the record). Only its reviewer and the operator."""
    if verdict not in (PASS, FIX):
        raise Refused([f"invalid_value:{verdict}"])
    words = (reason or "").strip() if verdict == FIX else None
    now = database.stamp(at)
    with database.transaction() as connection:
        before = _load(connection, item_id)
        _refuse(verdict_problems(before, writer) or (["missing_field:reason"] if words == "" else []))
        after = before.with_changes(state=State.DOING, review_passed_at=now if verdict == PASS else None, updated_at=now)
        item_rows.replace(connection, after)
        event_log.append(connection, item_id, now, writer, EventKind.STATE_CHANGED, {
            "from": before.state.value, "to": after.state.value, VERDICT_KEY: verdict, **({"reason": words} if words else {}), **writer_words(writer)})
        notice = review_verdict_notice(after, writer, words)
        return ChangeResult(after, (notice,) if notice else ())


def _load(connection: sqlite3.Connection, item_id: int) -> Item:
    item = item_rows.get(connection, item_id)
    if item is None:
        raise Refused(["not_found"])
    return item


def _refuse(problems: list[str]) -> None:
    if problems:
        raise Refused(problems)
