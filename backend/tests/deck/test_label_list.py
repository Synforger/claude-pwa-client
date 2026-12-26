"""The list of labels a book keeps: what is on it, that a label not on it is not tied, that a row keeps what it holds, the step that made the list, and the
note to the owner of a project that grew (`labels_wanted`)."""
from __future__ import annotations

import pytest

from backend.deck.refused import Refused
from backend.deck.rules.labels_wanted import LABELS_WANTED, labels_wanted
from backend.deck.rules.thresholds import LABELS_WANTED_OVER
from backend.deck.service import follow_service, item_service, label_service, read_service
from backend.deck.store.deck_database import DeckDatabase
from backend.deck.store.migration_list import MIGRATIONS
from backend.deck.vocabulary import EventKind, State
from backend.tests.deck.builders import HUMAN, build_tree, tab, task

ALPHA = tab("alpha", "tab-alpha")


def codes(call) -> list[str]:
    with pytest.raises(Refused) as caught:
        call()
    return caught.value.codes


def test_a_label_goes_on_the_list_once_with_what_it_gathers_and_who_put_it_there(database: DeckDatabase) -> None:
    assert label_service.list_labels(database) == []
    assert label_service.add_to_list(database, ALPHA, " backend ", " work on the backend ", at="2026-12-21T00:00:00+00:00") is True
    assert label_service.add_to_list(database, ALPHA, "backend", "another note") is False
    (listed,) = label_service.list_labels(database)
    assert (listed.name, listed.note, listed.added_by, listed.added_at) == ("backend", "work on the backend", "tab-alpha", "2026-12-21T00:00:00+00:00")
    assert codes(lambda: label_service.add_to_list(database, ALPHA, "  ", "x")) == ["empty_label"]
    assert codes(lambda: label_service.add_to_list(database, ALPHA, "x", "  ")) == ["empty_label_note"]


def test_a_tab_s_addition_is_told_as_a_change_on_the_row_it_names_and_the_operator_s_is_not(database: DeckDatabase) -> None:
    ids = build_tree(database)
    label_service.add_to_list(database, ALPHA, "told", "a tab put it", on=ids["project"])
    label_service.add_to_list(database, HUMAN, "own", "the operator put it", on=ids["project"])
    label_service.add_to_list(database, ALPHA, "quiet", "no row named")
    lines = [event for event in read_service.events_of(database, ids["project"]) if event.kind is EventKind.LABEL_ADDED]
    assert [(line.payload["name"], line.payload.get("review")) for line in lines] == [("told", True), ("own", None)]
    assert codes(lambda: label_service.add_to_list(database, ALPHA, "gone", "x", on=9999)) == ["not_found"]
    assert [label.name for label in label_service.list_labels(database)] == ["own", "quiet", "told"]


def test_a_label_that_is_not_on_the_list_is_refused_and_one_a_row_holds_stays_on_the_row(database: DeckDatabase) -> None:
    ids = build_tree(database)
    assert codes(lambda: label_service.add_label(database, ALPHA, ids["task"], "backend")) == ["label_not_listed:backend"]
    assert read_service.labels_of(database, ids["task"]) == []
    with database.transaction() as connection:
        connection.execute("INSERT INTO item_labels (item_id, name) VALUES (?, 'old')", (ids["task"],))
    assert read_service.labels_of(database, ids["task"]) == ["old"] and label_service.list_labels(database) == []
    assert label_service.remove_label(database, ALPHA, ids["task"], "old") is True
    assert read_service.labels_of(database, ids["task"]) == []


def test_the_step_that_made_the_list_puts_the_labels_the_rows_held_on_it_and_keeps_them_tied(tmp_path) -> None:
    path = tmp_path / "deck.sqlite"
    step = next(step for step in MIGRATIONS if step.name == "label_list")
    with DeckDatabase.open(path, migrations_to_take=tuple(one for one in MIGRATIONS if one.version < step.version)) as old:
        ids = {"task": 1}
        with old.transaction() as connection:
            # written by hand: the columns later steps add to `items` are not there yet, so a row of today's shape cannot be written
            connection.execute("INSERT INTO items (id, level, title, state, created_at, updated_at) VALUES (1, 'task', 'task', 'todo', '', '')")
            connection.execute("INSERT INTO labels (name) VALUES ('backend'), ('unused')")
            connection.execute("INSERT INTO item_labels (item_id, label_id) VALUES (?, 1)", (ids["task"],))
    with DeckDatabase.open(path) as new:
        assert [(label.name, label.note, label.added_by) for label in label_service.list_labels(new)] == [("backend", None, "deck"), ("unused", None, "deck")]
        assert read_service.labels_of(new, ids["task"]) == ["backend"]
        assert read_service.labels_by_item(new) == {ids["task"]: ["backend"]}


def _project_with_open_tasks(database: DeckDatabase, count: int) -> tuple[dict[str, int], list[int]]:
    ids = build_tree(database)
    made = [item_service.create_item(database, ALPHA, task(parent_id=ids["project"], title=f"task {number}")).id or 0 for number in range(count - 1)]
    return ids, [ids["task"], *made]


def _wanted(database: DeckDatabase, project: int) -> bool:
    return any(found.item.id == project and LABELS_WANTED in found.codes for found in follow_service.rows_off_the_rules(database))


def test_a_project_with_more_open_tasks_than_the_line_and_one_without_a_label_is_told_to_its_owner(database: DeckDatabase) -> None:
    ids, tasks = _project_with_open_tasks(database, LABELS_WANTED_OVER)
    assert not _wanted(database, ids["project"])
    more = item_service.create_item(database, ALPHA, task(parent_id=ids["project"], title="one more")).id or 0
    assert _wanted(database, ids["project"])
    (found,) = [found for found in follow_service.rows_off_the_rules(database) if found.item.id == ids["project"]]
    assert found.to == "alpha" and LABELS_WANTED in found.codes
    label_service.add_to_list(database, ALPHA, "backend", "work on the backend")
    for task_id in [*tasks, more]:
        label_service.add_label(database, ALPHA, task_id, "backend")
    assert not _wanted(database, ids["project"])


def test_the_tasks_that_are_closed_or_provisional_or_not_just_under_the_project_are_not_counted() -> None:
    from backend.tests.deck.builders import project

    held = project(id=2)
    under = [task(id=10 + number, parent_id=2) for number in range(LABELS_WANTED_OVER)]
    assert labels_wanted(held, under, set()) == []
    assert labels_wanted(held, [*under, task(id=40, parent_id=2, state=State.DONE), task(id=41, parent_id=2, state=State.CANCELLED),
                                task(id=42, parent_id=2, state=State.PROVISIONAL), task(id=43, parent_id=99)], set()) == []
    assert labels_wanted(held, [*under, task(id=44, parent_id=2)], set()) == [LABELS_WANTED]
    assert labels_wanted(held, [*under, task(id=44, parent_id=2)], {item.id for item in [*under, task(id=44)]}) == []
    assert labels_wanted(task(id=2), [*under, task(id=44, parent_id=2)], set()) == []
