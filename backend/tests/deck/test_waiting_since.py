"""When a question began to wait for the operator, read from the record of its row: the last line that put it on them, else the time the row was made; and what "your turn" gives with
each open row (`waiting_since`, and the milestones its project works toward)."""
from __future__ import annotations

from backend.deck.doors.your_turn import read_your_turn
from backend.deck.event import Event
from backend.deck.rules.waiting_since import waiting_since
from backend.deck.service import item_service, link_service
from backend.deck.store.deck_database import DeckDatabase
from backend.deck.vocabulary import OPERATOR, EventKind, LinkKind, State, WriterKind
from backend.tests.deck.builders import HUMAN, build_tree, milestone, tab

ALPHA = tab("alpha", "tab-alpha")


def line(kind: EventKind, at: str, payload: dict) -> Event:
    return Event(id=1, item_id=1, at=at, writer_kind=WriterKind.TAB, writer_id="tab-alpha", kind=kind, payload=payload)


def test_a_question_waits_since_the_last_line_that_put_it_on_the_operator() -> None:
    record = [
        line(EventKind.CREATED, "2026-12-10T09:00:00+09:00", {}),
        line(EventKind.FIELDS_CHANGED, "2026-12-11T09:00:00+09:00", {"waiting_on": {"from": None, "to": "operator"}}),
        line(EventKind.FIELDS_CHANGED, "2026-12-12T09:00:00+09:00", {"waiting_on": {"from": "operator", "to": None}}),
        line(EventKind.FIELDS_CHANGED, "2026-12-14T09:00:00+09:00", {"waiting_on": {"from": None, "to": "Operator"}}),
        line(EventKind.FIELDS_CHANGED, "2026-12-15T09:00:00+09:00", {"title": {"from": "a", "to": "b"}}),
    ]
    assert waiting_since(record) == "2026-12-14T09:00:00+09:00"


def test_a_request_made_or_given_to_the_operator_waits_since_that_line_and_a_row_with_no_such_line_since_it_was_made() -> None:
    given = [line(EventKind.CREATED, "2026-12-10T09:00:00+09:00", {}), line(EventKind.ASSIGNEE_CHANGED, "2026-12-13T09:00:00+09:00", {"assignee": {"from": "alpha", "to": OPERATOR}})]
    assert waiting_since(given) == "2026-12-13T09:00:00+09:00"
    assert waiting_since([line(EventKind.CREATED, "2026-12-10T09:00:00+09:00", {})]) == "2026-12-10T09:00:00+09:00"
    assert waiting_since([], "2026-12-09T09:00:00+09:00") == "2026-12-09T09:00:00+09:00" and waiting_since([]) is None


def test_your_turn_gives_each_open_question_its_waiting_time_and_the_milestones_its_project_works_toward(database: DeckDatabase) -> None:
    ids = build_tree(database)
    event = item_service.create_item(database, HUMAN, milestone(title="Release day", due="2026-12-24")).id
    old = item_service.create_item(database, HUMAN, milestone(title="Old", due="2026-12-01")).id
    item_service.move_state(database, HUMAN, old, State.DONE)
    link_service.add_link(database, ALPHA, ids["project"], LinkKind.MILESTONE, event)
    link_service.add_link(database, ALPHA, ids["project"], LinkKind.MILESTONE, old)
    asked = item_service.create_item(database, ALPHA, item_service.item_from_fields({
        "level": "subtask", "parent_id": ids["task"], "title": "Where?", "assignee": OPERATOR, "due": "2026-12-12", "recommendation": "yes", "candidates": ["yes", "no"],
        "counterpart_tab": "tab-alpha", "done_condition": "decided", "start_planned": "2026-12-01"})).id
    (entry,) = read_your_turn([("personal", database)])["open"]
    assert entry["item"]["id"] == asked and isinstance(entry["waiting_since"], str) and entry["waiting_since"]
    assert entry["milestones"] == [{"id": event, "title": "Release day", "due": "2026-12-24"}]
