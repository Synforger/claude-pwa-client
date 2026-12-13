"""The standing rows of a book made before the new words: the one-time move at the backend's start gives the goal and the tab
projects their new title (found by `permanent_key`, the record kept by adding a line), makes the goal `provisional` (a tab never
confirms a goal), makes a copy first and places a marker; a second start does nothing. The operator's turn (the open questions and
their way) and the list of the standing rows show the same after the move as before it. Uses only temporary folders."""
from __future__ import annotations

import asyncio
import sqlite3
from pathlib import Path

import pytest

from backend._common import config as _config
from backend._common import paths
from backend.deck.doors import open_books, standing_words
from backend.deck.doors.your_turn import read_your_turn
from backend.deck.item import Item
from backend.deck.rules import permanent_names as names
from backend.deck.service import permanent_service, read_service
from backend.deck.store import item_rows
from backend.deck.store.deck_database import DeckDatabase
from backend.deck.store.open_book import open_book
from backend.deck.vocabulary import EventKind, State
from backend.tests.deck.builders import tab

OLD_GOAL = "日々の用事"
TIERS = (("alpha", "alpha:normal"), ("beta", "beta:normal"))


@pytest.fixture
def book(tmp_path: Path, monkeypatch):
    """A declared book as the old client left it: the goal confirmed and the words with the old names, a question under each tab's waiting task."""
    folder = tmp_path / "books"
    folder.mkdir()
    (folder / "personal.txt").write_text(f"personal {tmp_path}/state/personal.sqlite {tmp_path}/state -\n", encoding="utf-8")
    configuration = {"deck_books_dir": str(folder)}
    monkeypatch.setattr(_config, "get_config", lambda: configuration)
    _config.get_config.cache_clear = lambda: None  # type: ignore[attr-defined]
    monkeypatch.setattr(paths, "DATA_DIR", tmp_path / "data")
    database = open_book("personal", folder=folder)
    ids = {}
    for name, tier_id in TIERS:
        ids[name] = permanent_service.ensure_standing_rows(database, tab(tier_id), tab_name=name, tier_id=tier_id)
    _write_old_words(database, ids)
    yield database, ids, tmp_path
    database.close()
    open_books.close_all()


def _write_old_words(database: DeckDatabase, ids: dict) -> None:
    with database.transaction() as connection:
        connection.execute("UPDATE items SET title = ?, state = 'todo' WHERE permanent_key = ?", (OLD_GOAL, names.DAILY_GOAL_KEY))
        for name, rows in ids.items():
            connection.execute("UPDATE items SET title = ?, deliverable = ? WHERE id = ?",
                               (f"日々の用事 ({name})", f"{name} の日々の用事の記録 (Deck)", rows.project_id))


def _questions(database: DeckDatabase, ids: dict) -> None:
    for name, tier_id in TIERS:
        question = Item(title=f"{name}: spend?", counterpart_tab=f"tab-{name}", needs_human=False, due="2099-12-01", recommendation="yes",
                        candidates=("yes", "no"), done_condition="decided")
        permanent_service.add_decision_without_parent(database, tab(tier_id), tab_name=name, tier_id=tier_id, item=question)


def _turn(database: DeckDatabase) -> dict:
    """The operator's turn without the words that are meant to change: the open questions with the keys of their way, in order."""
    turn = read_your_turn([("personal", database)])
    return {"open": [(entry["item"]["title"], [step["permanent_key"] for step in entry["path"]]) for entry in turn["open"]]}


def _lists(database: DeckDatabase) -> tuple[list, list]:
    """What the list reads (every row with its key, level and the key of the row above) and what `order` ranks (the ids in order)."""
    by_id = {item.id: item for item in read_service.list_items(database)}
    listed = [(item.permanent_key, item.level.value, by_id[item.parent_id].permanent_key if item.parent_id else None) for item in by_id.values()]
    return listed, [item.id for item in read_service.ordered_items(database)]


def _row(database: DeckDatabase, key: str):
    with database.reading() as connection:
        return item_rows.find_by_permanent_key(connection, key)


def test_the_start_gives_the_standing_rows_the_new_words_found_by_key_and_makes_the_goal_provisional(book) -> None:
    database, ids, tmp_path = book
    asyncio.run(standing_words.rename_on_start())
    assert (_row(database, names.DAILY_GOAL_KEY).title, _row(database, names.DAILY_GOAL_KEY).state) == ("単発の用事", State.PROVISIONAL)
    for name, rows in ids.items():
        project = _row(database, names.tab_project_key(name))
        assert (project.title, project.deliverable) == ("単発の用事と判断待ち", "単発の用事と判断待ちの記録 (Deck)")
        assert _row(database, names.waiting_task_key(name)).title == names.WAITING_TASK_TITLE
    assert standing_words.marker_path().is_file()
    (copy,) = (tmp_path / "state" / "backups").glob("*.sqlite")
    assert sqlite3.connect(copy).execute("SELECT title FROM items WHERE permanent_key = ?", (names.DAILY_GOAL_KEY,)).fetchone()[0] == OLD_GOAL


def test_the_move_adds_lines_to_the_record_and_removes_none(book) -> None:
    database, ids, _ = book
    goal_id = ids["alpha"].goal_id
    before = len(read_service.events_of(database, goal_id))
    asyncio.run(standing_words.rename_on_start())
    added = read_service.events_of(database, goal_id)[before:]
    assert [(event.kind, event.payload) for event in added] == [
        (EventKind.FIELDS_CHANGED, {"title": {"from": OLD_GOAL, "to": "単発の用事"}}),
        (EventKind.STATE_CHANGED, {"from": "todo", "to": "provisional"})]
    project_added = read_service.events_of(database, ids["alpha"].project_id)[-2:]
    assert [next(iter(event.payload)) for event in project_added] == ["title", "deliverable"]


def test_a_second_start_and_a_row_already_in_the_new_words_write_nothing(book) -> None:
    database, ids, _ = book
    asyncio.run(standing_words.rename_on_start())
    count = len(read_service.events_of(database, ids["alpha"].goal_id))
    assert standing_words.rename_standing_rows() == {}
    asyncio.run(standing_words.rename_on_start())
    assert len(read_service.events_of(database, ids["alpha"].goal_id)) == count


def test_the_operators_turn_the_list_and_the_order_show_the_same_after_the_goal_is_made_provisional(book) -> None:
    database, ids, _ = book
    _questions(database, ids)
    turn_before, lists_before = _turn(database), _lists(database)
    assert len(turn_before["open"]) == 2 and all(keys[0] == names.DAILY_GOAL_KEY for _, keys in turn_before["open"])
    asyncio.run(standing_words.rename_on_start())
    assert _row(database, names.DAILY_GOAL_KEY).state is State.PROVISIONAL
    assert (_turn(database), _lists(database)) == (turn_before, lists_before)
    assert lists_before[0] and lists_before[1]


def test_the_provisional_goal_is_the_one_new_thing_in_the_operators_turn_a_proposal_to_confirm_once(book) -> None:
    database, ids, _ = book
    _questions(database, ids)
    before, questions = read_your_turn([("personal", database)]), _turn(database)
    asyncio.run(standing_words.rename_on_start())
    after = read_your_turn([("personal", database)])
    assert (before["count"], len(before["proposals"])) == (2, 0)
    assert (after["count"], [[entry["item"]["title"] for entry in bundle["entries"]] for bundle in after["proposals"]]) == (3, [["単発の用事"]])
    assert _turn(database) == questions
