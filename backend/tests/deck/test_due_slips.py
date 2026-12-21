"""The mark `due_slipping`: the pushes of a due day are counted from the record (a push is a line that moved a due day later), and
a row whose due day was pushed 3 times, or by more than 7 days all together, is marked. A due day brought forward, set where there
was none or dropped is not a push."""
from __future__ import annotations

from backend.deck.event import Event
from backend.deck.rules.due_slips import DueSlip, due_slips
from backend.deck.service import item_service, read_service
from backend.deck.store.deck_database import DeckDatabase
from backend.deck.vocabulary import EventKind, Mark, State, WriterKind
from backend.tests.deck.builders import ESTIMATES, build_tree, tab, task

ALPHA = tab("alpha", "tab-alpha")


def line(item_id: int, old: str | None, new: str | None) -> Event:
    return Event(1, item_id, "2026-12-01T00:00:00+00:00", WriterKind.TAB, "tab-alpha", EventKind.DATES_CHANGED, {"due": {"from": old, "to": new}})


def test_only_a_due_day_moved_later_is_a_push() -> None:
    events = [line(1, "2026-12-10", "2026-12-12"), line(1, "2026-12-12", "2026-12-11"), line(1, None, "2026-12-20"),
              line(1, "2026-12-20", None), line(1, "2026-12-11", "2026-12-14"), line(2, "2026-12-10", "2026-12-11")]
    assert due_slips(events) == {1: DueSlip(2, 5), 2: DueSlip(1, 1)}
    assert due_slips([Event(1, 3, "t", WriterKind.TAB, "x", EventKind.DATES_CHANGED, {"deadline": {"from": "2026-12-01", "to": "2026-12-09"}})]) == {}


def test_a_row_is_slipping_after_three_pushes_or_more_than_seven_days() -> None:
    assert not DueSlip(2, 7).is_slipping
    assert DueSlip(3, 3).is_slipping and DueSlip(1, 8).is_slipping and DueSlip(2, 8).is_slipping


def push(database: DeckDatabase, item_id: int, due: str) -> None:
    item_service.update_item(database, ALPHA, item_id, {"due": due})


def test_a_row_whose_due_day_slips_again_and_again_is_marked_and_the_mark_goes_when_the_row_is_closed(database: DeckDatabase) -> None:
    ids = build_tree(database)
    ids_by_name = {"slow": ids["task"], "far": item_service.create_item(database, ALPHA, task(parent_id=ids["project"], title="far", **ESTIMATES)).id,
                   "few": item_service.create_item(database, ALPHA, task(parent_id=ids["project"], title="few", **ESTIMATES)).id}
    for due in ("2026-12-21", "2026-12-22"):
        push(database, ids_by_name["slow"], due)
    push(database, ids_by_name["far"], "2026-12-28")
    push(database, ids_by_name["few"], "2026-12-22")
    assert Mark.DUE_SLIPPING not in read_service.marks_of_all(database).get(ids_by_name["slow"], [])
    push(database, ids_by_name["slow"], "2026-12-23")
    marks = read_service.marks_of_all(database)
    assert Mark.DUE_SLIPPING in marks[ids_by_name["slow"]] and Mark.DUE_SLIPPING in marks[ids_by_name["far"]]
    assert Mark.DUE_SLIPPING not in marks.get(ids_by_name["few"], [])
    item_service.update_item(database, ALPHA, ids_by_name["slow"], {"next_check": "2026-12-23"})
    item_service.move_state(database, ALPHA, ids_by_name["slow"], State.WAITING)
    assert Mark.DUE_SLIPPING in read_service.marks_of_all(database)[ids_by_name["slow"]]
    item_service.move_state(database, ALPHA.with_operator_said("drop it"), ids_by_name["slow"], State.CANCELLED, reason="not needed")
    assert ids_by_name["slow"] not in read_service.marks_of_all(database)
