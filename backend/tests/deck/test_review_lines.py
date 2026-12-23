"""What the operator is told of: the lines of the record that a tab wrote on its own (marked `review`) and the operator has not seen,
newest first, the sittings they make (one for each tab and day, the number on the band), and the mark that they were seen (a `reviewed`
line the operator writes, that names the line)."""
from __future__ import annotations

import time

import pytest

from backend.deck.doors.changes_view import read_changes
from backend.deck.doors.your_turn import read_your_turn
from backend.deck.event import Event
from backend.deck.rules.review_lines import sitting_count, unseen_lines
from backend.deck.service import item_service, read_service, review_service
from backend.deck.store.deck_database import DeckDatabase
from backend.deck.vocabulary import EventKind, State, WriterKind
from backend.tests.deck.builders import HUMAN, build_tree, project, tab, tab_project

ALPHA = tab("alpha", "tab-alpha")
BETA = tab("beta", "tab-beta")


def line(number: int, at: str, writer: str = "tab-alpha", kind: EventKind = EventKind.FIELDS_CHANGED, **payload) -> Event:
    return Event(number, 7, at, WriterKind.TAB, writer, kind, payload)


def test_the_lines_not_yet_seen_are_those_marked_for_review_that_no_reviewed_line_names_newest_first() -> None:
    lines = [line(1, "2026-12-01T09:00:00+09:00", review=True), line(2, "2026-12-01T10:00:00+09:00"), line(3, "2026-12-02T09:00:00+09:00", review=True),
             line(4, "2026-12-02T10:00:00+09:00", review=True), line(5, "2026-12-02T11:00:00+09:00", kind=EventKind.REVIEWED, event_id=4)]
    assert [found.id for found in unseen_lines(lines)] == [3, 1]


def test_the_sittings_are_the_pairs_of_a_tab_and_a_day() -> None:
    lines = [line(1, "2026-12-01T09:00:00+09:00", review=True), line(2, "2026-12-01T23:00:00+09:00", review=True),
             line(3, "2026-12-01T10:00:00+09:00", "tab-beta", review=True), line(4, "2026-12-02T09:00:00+09:00", review=True)]
    assert sitting_count(lines) == 3
    assert sitting_count([]) == 0


def test_the_day_of_a_sitting_is_the_day_on_this_machine_not_the_first_ten_characters_of_the_time(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TZ", "Asia/Tokyo")
    time.tzset()
    try:
        # 02:00 on 12-14 in Japan is 17:00 on 12-13 in UTC: it sits with the other 12-14 change, and the 12-12 one is a sitting of its own
        # (the first ten characters of the times would say 12-13, 12-14 and 12-12: three)
        lines = [line(1, "2026-12-13T17:00:00+00:00", review=True), line(2, "2026-12-14T03:00:00+09:00", review=True), line(3, "2026-12-12T10:00:00+09:00", review=True)]
        assert sitting_count(lines) == 2
    finally:
        monkeypatch.undo()
        time.tzset()


def test_a_tabs_own_change_is_unseen_until_the_operator_marks_it_and_a_second_mark_changes_nothing(database: DeckDatabase) -> None:
    ids = build_tree(database)
    made = tab_project(database, ALPHA, parent_id=ids["goal"], title="tab's project")
    item_service.update_item(database, ALPHA, made, {"title": "renamed", "deliverable": "a new repo"})
    unseen = review_service.unseen_changes(database)
    assert [(found.kind, found.item_id) for found in unseen] == [(EventKind.FIELDS_CHANGED, made)] * 2
    assert review_service.mark_seen(database, HUMAN, [unseen[0].id, unseen[0].id, 999_999, ids["task"]]) == 1
    assert review_service.mark_seen(database, HUMAN, [unseen[0].id]) == 0
    assert [found.id for found in review_service.unseen_changes(database)] == [unseen[1].id]
    marked = [event for event in read_service.events_of(database, made) if event.kind is EventKind.REVIEWED]
    assert [(event.writer_kind, event.payload) for event in marked] == [(WriterKind.HUMAN, {"event_id": unseen[0].id})]


def test_a_tab_that_writes_the_overview_of_a_theme_writes_it_at_once_and_the_operator_is_told(database: DeckDatabase) -> None:
    ids = build_tree(database)
    item_service.update_item(database, ALPHA, ids["goal"], {"overview": "what is under it and why it was put up"})
    assert read_service.get_item(database, ids["goal"]).overview == "what is under it and why it was put up"
    assert [(found.kind, found.item_id, found.payload.get("review")) for found in review_service.unseen_changes(database)] == [
        (EventKind.FIELDS_CHANGED, ids["goal"], True)]
    item_service.update_item(database, HUMAN, ids["goal"], {"overview": "the operator's own words"})
    assert len(review_service.unseen_changes(database)) == 1


def test_the_operators_own_writes_and_a_tab_on_their_word_leave_nothing_to_see(database: DeckDatabase) -> None:
    ids = build_tree(database)
    item_service.create_item(database, HUMAN, project(parent_id=ids["goal"]))
    item_service.update_item(database, HUMAN, ids["task"], {"title": "other"})
    item_service.update_item(database, ALPHA.with_operator_said("rename it"), ids["task"], {"title": "again"})
    item_service.move_state(database, ALPHA.with_operator_said("drop it"), ids["task"], State.CANCELLED, reason="not needed")
    assert review_service.unseen_changes(database) == []


def test_the_changes_come_with_their_row_and_as_sittings_that_the_band_does_not_count(database: DeckDatabase) -> None:
    ids = build_tree(database)
    made = tab_project(database, ALPHA, parent_id=ids["goal"], title="tab's project")
    item_service.update_item(database, ALPHA, made, {"title": "renamed"})
    other = tab_project(database, BETA, parent_id=ids["goal"], title="another")
    item_service.update_item(database, BETA, other, {"title": "renamed too"})
    changes = read_changes([("personal", database)])
    assert [(change["writer_id"], change["kind"]) for change in changes] == [("tab-beta", "fields_changed"), ("tab-alpha", "fields_changed")]
    assert {(change["writer_id"], change["item"]["book"]) for change in changes} == {("tab-alpha", "personal"), ("tab-beta", "personal")}
    assert all(change["payload"]["review"] is True and change["item"]["id"] == change["item_id"] for change in changes)
    picture = read_your_turn([("personal", database)])
    assert (picture["changed_count"], picture["count"]) == (2, 0)
    review_service.mark_seen(database, HUMAN, [change["event_id"] for change in changes if change["writer_id"] == "tab-alpha"])
    assert read_your_turn([("personal", database)])["changed_count"] == 1
