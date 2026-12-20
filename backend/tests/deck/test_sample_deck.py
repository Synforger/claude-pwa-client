"""The sample notebook has every kind of row the screens and the tests need, and is made through the real mouths."""
from __future__ import annotations

from backend.deck.service import read_service
from backend.deck.sample.sample_deck import open_sample, SAMPLE_TODAY
from backend.deck.vocabulary import OPERATOR, EventKind, Level, LinkKind, State


def test_the_sample_has_the_four_levels(sample) -> None:
    database, _ = sample
    # the four levels of the tree of goals; the milestone is on an axis of its own and the sample holds none
    assert {item.level for item in read_service.list_items(database)} == set(Level) - {Level.MILESTONE}


def test_the_sample_has_a_row_in_every_state(sample) -> None:
    database, _ = sample
    assert {item.state for item in read_service.list_items(database)} == set(State)


def test_the_sample_has_a_dependency_a_wait_on_another_file_a_question_an_answer_and_a_mirrored_row(sample) -> None:
    database, rows = sample
    kinds = {(link.kind, link.other_id is None) for link in read_service.links_of(database, rows.task_blocked)}
    assert kinds == {(LinkKind.DEPENDS, False), (LinkKind.DEPENDS, True)}
    assert read_service.get_item(database, rows.subtask_question).assignee == OPERATOR
    assert read_service.get_item(database, rows.subtask_answered).answer == "items"
    assert read_service.get_item(database, rows.task_from_source).source_name == "outside-list"
    assert read_service.labels_of(database, rows.task_blocking) == ["backend"]


def test_the_record_of_the_sample_holds_every_kind_of_line_the_service_writes_by_itself(sample) -> None:
    database, _ = sample
    kinds = {event.kind for event in read_service.events_of(database)}
    assert {EventKind.CREATED, EventKind.STATE_CHANGED, EventKind.STARTED, EventKind.ACTUAL_CHANGED, EventKind.EVIDENCE_CHANGED,
            EventKind.LINK_ADDED, EventKind.LABEL_ADDED, EventKind.ANSWERED, EventKind.FIELDS_CHANGED} <= kinds


def test_the_sample_can_be_made_into_a_file_and_read_again(tmp_path) -> None:
    database, rows = open_sample(tmp_path / "sample.sqlite")
    count = len(read_service.list_items(database))
    database.close()
    from backend.deck.store.deck_database import DeckDatabase
    with DeckDatabase.open(tmp_path / "sample.sqlite") as again:
        assert len(read_service.list_items(again)) == count
        assert read_service.get_item(again, rows.goal).deadline == "2026-12-31"
    assert SAMPLE_TODAY.isoformat() == "2026-12-12"
