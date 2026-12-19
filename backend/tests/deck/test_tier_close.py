"""The closing of a tier and its opening again (`doors/tier_close.py`): the rows of the tier and of the tiers below it, and what lies
under them, leave every list and stay in the file; a tier next to it stays; a row the tier is only assigned is named and kept shown; a
row hidden before stays hidden; the opening brings back what the closing hid, in the state it had. Uses only temporary folders."""
from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest
from fastapi import HTTPException

from backend._common import config as _config
from backend._common import paths
from backend.deck.doors import open_books, tier_close
from backend.deck.service import item_service, read_service
from backend.deck.sample import legacy_standing
from backend.deck.store import item_rows, stray_standing_rows, tier_close_rows
from backend.deck.store.deck_database import DeckDatabase
from backend.deck.store.migration_list import MIGRATIONS
from backend.deck.store.open_book import open_book
from backend.deck.vocabulary import State
from backend.tests.deck.builders import HUMAN, goal, operator_subtask, project, subtask, tab, task

DECK = "agent_a:tiers/AP/tiers/Deck"
BELOW = f"{DECK}/tiers/Pages"
NEXT_DOOR = "agent_a:tiers/AP/tiers/Deck2"
BOOKS = ("personal", "company")


def fill(database: DeckDatabase) -> dict[str, int]:
    """The rows of one book: the tier's own (a goal, a project, tasks, a subtask, the standing rows and a decision), a tier below it,
    the tier next door, and a task of the tier next door that is assigned to the tier."""
    ids: dict[str, int] = {}
    standing = legacy_standing.ensure_standing_rows(database, tab(DECK), tab_name="deck", tier_id=DECK)
    ids.update(daily_goal=standing.goal_id, standing_project=standing.project_id, waiting=standing.waiting_task_id)
    ids["decision"] = legacy_standing.add_decision_without_parent(
        database, tab(DECK), tab_name="deck", tier_id=DECK, item=operator_subtask()).id or 0
    ids["goal"] = item_service.create_item(database, HUMAN, goal(owner=DECK)).id or 0
    ids["project"] = item_service.create_item(database, HUMAN, project(parent_id=ids["goal"], owner=DECK)).id or 0
    ids["todo"] = item_service.create_item(database, HUMAN, task(parent_id=ids["project"], assignee=DECK, state=State.TODO)).id or 0
    ids["child"] = item_service.create_item(database, HUMAN, subtask(parent_id=ids["todo"], assignee="somebody")).id or 0
    ids["below"] = item_service.create_item(database, HUMAN, project(parent_id=ids["goal"], owner=BELOW)).id or 0
    ids["below_task"] = item_service.create_item(database, HUMAN, task(parent_id=ids["below"], assignee=BELOW)).id or 0
    ids["next_goal"] = item_service.create_item(database, HUMAN, goal(owner=NEXT_DOOR)).id or 0
    ids["next_project"] = item_service.create_item(database, HUMAN, project(parent_id=ids["next_goal"], owner=NEXT_DOOR)).id or 0
    ids["next_task"] = item_service.create_item(database, HUMAN, task(parent_id=ids["next_project"], assignee=NEXT_DOOR)).id or 0
    ids["elsewhere"] = item_service.create_item(database, HUMAN, task(parent_id=ids["next_project"], assignee=DECK)).id or 0
    return ids


IN_TIER = ("standing_project", "waiting", "decision", "goal", "project", "todo", "child", "below", "below_task")
KEPT = ("daily_goal", "next_goal", "next_project", "next_task", "elsewhere")


@pytest.fixture
def books(tmp_path: Path, monkeypatch):
    """Two declared books, a personal and a company one, each filled with `fill`. → {book name: (database, ids)}."""
    folder = tmp_path / "books"
    folder.mkdir()
    for name in BOOKS:
        (folder / f"{name}.txt").write_text(f"{name} {tmp_path}/state/{name}/deck.sqlite {tmp_path}/state/{name} -\n", encoding="utf-8")
    configuration = {"deck_books_dir": str(folder)}
    configured = lambda: configuration  # noqa: E731
    configured.cache_clear = lambda: None  # type: ignore[attr-defined]  # the fixtures of `backend/tests/conftest.py` clear it
    monkeypatch.setattr(_config, "get_config", configured)
    monkeypatch.setattr(paths, "DATA_DIR", tmp_path / "data")
    opened = {name: open_book(name, folder=folder) for name in BOOKS}
    # `database_of` opens by the declaration; the door must find these very files, so hand them over.
    monkeypatch.setattr(tier_close, "database_of", lambda declaration: opened[declaration.name])
    yield {name: (database, fill(database)) for name, database in opened.items()}
    for database in opened.values():
        database.close()
    open_books.close_all()


def shown(database: DeckDatabase) -> set[int]:
    return {item.id for item in read_service.list_items(database)}


def columns(database: DeckDatabase, item_id: int) -> tuple[str | None, str | None]:
    with database.reading() as connection:
        return tuple(connection.execute("SELECT hidden_at, hidden_by_tier FROM items WHERE id = ?", (item_id,)).fetchone())


def states(database: DeckDatabase) -> dict[int, str]:
    with database.reading() as connection:
        return {row[0]: row[1] for row in connection.execute("SELECT id, state FROM items")}


def test_the_rows_of_the_tier_and_below_it_leave_every_list_and_stay_in_the_file(books) -> None:
    result = tier_close.close_tier_book(DECK)
    assert result["hidden"] == 2 * len(IN_TIER)
    assert result["permanent"] == 2 * 2          # the standing project and its waiting task, in each book
    for database, ids in books.values():
        assert shown(database).isdisjoint(ids[name] for name in IN_TIER)
        assert {ids[name] for name in KEPT} <= shown(database)
        assert {item.id for item, _ in read_service.list_mine(database, DECK)} == {ids["elsewhere"]}    # all it is left holding
        with database.reading() as connection:
            assert all(item_rows.get(connection, ids[name]) is not None for name in IN_TIER)
            assert connection.execute("SELECT COUNT(*) FROM events WHERE item_id = ?", (ids["project"],)).fetchone()[0] == 1
        assert columns(database, ids["project"])[1] == DECK


def test_a_tier_next_door_whose_name_starts_the_same_stays(books) -> None:
    tier_close.close_tier_book(DECK)
    for database, ids in books.values():
        assert {ids["next_goal"], ids["next_project"], ids["next_task"]} <= shown(database)
        assert columns(database, ids["next_project"]) == (None, None)


def test_the_shared_daily_goal_has_no_owner_and_stays(books) -> None:
    tier_close.close_tier_book(DECK)
    for database, ids in books.values():
        assert ids["daily_goal"] in shown(database)


def test_a_row_of_another_tier_assigned_to_the_tier_is_named_and_not_hidden(books) -> None:
    result = tier_close.close_tier_book(DECK)
    assert sorted(result["assigned_elsewhere"]) == sorted(f"{name}#{ids['elsewhere']}" for name, (_, ids) in books.items())
    for database, ids in books.values():
        assert ids["elsewhere"] in shown(database)
        assert {item.id for item in read_service.list_assigned(database, DECK)} == {ids["elsewhere"]}


def test_a_dry_run_counts_and_writes_nothing(books, tmp_path: Path) -> None:
    result = tier_close.close_tier_book(DECK, dry_run=True)
    assert result["hidden"] == 2 * len(IN_TIER) and result["permanent"] == 4 and len(result["assigned_elsewhere"]) == 2
    for database, ids in books.values():
        assert shown(database) >= {ids[name] for name in IN_TIER}
        assert columns(database, ids["project"]) == (None, None)
    assert not list(tmp_path.glob("state/*/backups/*.sqlite"))
    tier_close.close_tier_book(DECK)
    assert tier_close.reopen_tier_book(DECK, dry_run=True) == {"restored": 2 * len(IN_TIER)}
    for database, ids in books.values():
        assert ids["project"] not in shown(database)


def test_a_row_hidden_before_is_not_touched_and_stays_hidden_after_the_opening(books) -> None:
    for database, ids in books.values():
        stray_standing_rows.hide_rows(database, [ids["child"]])
    before = {name: columns(database, ids["child"]) for name, (database, ids) in books.items()}
    result = tier_close.close_tier_book(DECK)
    assert result["hidden"] == 2 * (len(IN_TIER) - 1)
    for name, (database, ids) in books.items():
        assert columns(database, ids["child"]) == before[name] and before[name][1] is None
    assert tier_close.reopen_tier_book(DECK) == {"restored": 2 * (len(IN_TIER) - 1)}
    for database, ids in books.values():
        assert ids["child"] not in shown(database) and ids["project"] in shown(database)


def test_the_opening_brings_every_row_back_in_the_state_it_had(books) -> None:
    before = {name: (shown(database), states(database)) for name, (database, _) in books.items()}
    tier_close.close_tier_book(DECK)
    assert tier_close.reopen_tier_book(DECK) == {"restored": 2 * len(IN_TIER)}
    for name, (database, ids) in books.items():
        assert (shown(database), states(database)) == before[name]
        assert columns(database, ids["project"]) == (None, None)
    assert {State.TODO.value, State.DOING.value} <= set(states(books["personal"][0]).values())


def test_the_opening_of_a_tier_leaves_what_the_closing_of_another_tier_hid(books) -> None:
    tier_close.close_tier_book(NEXT_DOOR)
    tier_close.close_tier_book(DECK)
    assert tier_close.reopen_tier_book(DECK) == {"restored": 2 * len(IN_TIER)}
    for database, ids in books.values():
        assert ids["next_project"] not in shown(database) and ids["project"] in shown(database)


def test_a_closing_makes_the_days_copy_of_the_file_first(books, tmp_path: Path) -> None:
    tier_close.close_tier_book(DECK)
    for name, (_, ids) in books.items():
        (copy,) = (tmp_path / "state" / name / "backups").glob("*.sqlite")
        taken = sqlite3.connect(copy)
        assert taken.execute("SELECT hidden_at FROM items WHERE id = ?", (ids["project"],)).fetchone()[0] is None
        taken.close()


def test_a_second_closing_hides_nothing_more(books) -> None:
    tier_close.close_tier_book(DECK)
    assert tier_close.close_tier_book(DECK)["hidden"] == 0


@pytest.mark.parametrize("text", ["", "no_colon", ":tier", "agent:"])
def test_a_text_that_is_not_a_tier_id_is_refused_with_400(text) -> None:
    for call in (tier_close.close_tier_book, tier_close.reopen_tier_book):
        with pytest.raises(HTTPException) as refused:
            call(text)
        assert refused.value.status_code == 400


def test_the_step_takes_a_file_of_the_step_before_as_it_is(tmp_path: Path) -> None:
    path = tmp_path / "old.sqlite"
    with DeckDatabase.open(path, migrations_to_take=MIGRATIONS[:8]) as old:
        with old.transaction() as connection:
            for number, hidden in ((1, None), (2, "2026-12-13T18:00:00+00:00")):
                connection.execute("INSERT INTO items (id, level, title, state, position, created_at, updated_at, hidden_at, owner) VALUES "
                                   "(?, 'task', 'T', 'todo', 0, '2026-12-13T17:00:00+00:00', '2026-12-13T17:00:00+00:00', ?, ?)",
                                   (number, hidden, DECK))
    with DeckDatabase.open(path) as taken:
        assert columns(taken, 1) == (None, None) and columns(taken, 2) == ("2026-12-13T18:00:00+00:00", None)
        assert tier_close_rows.rows_to_hide(taken, DECK).ids == (1,)
