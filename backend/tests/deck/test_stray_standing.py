"""The standing rows of a tier whose agent the machine does not have: which are strays, and the one-time hiding at the backend's
start (a copy first, the touched ones kept, the rows left out of the lists and their record kept, a marker placed, a second start does
nothing). Uses only temporary folders."""
from __future__ import annotations

import asyncio
import sqlite3
from pathlib import Path

import pytest

from backend._common import config as _config
from backend._common import paths
from backend.deck.doors import open_books, stray_standing
from backend.deck.doors import tier_id
from backend.deck.rules import stray_standing as rule
from backend.deck.rules.stray_standing import BookRow, stray_ids
from backend.deck.service import item_service, read_service
from backend.deck.sample import legacy_standing
from backend.deck.store import item_rows
from backend.deck.store.deck_database import DeckDatabase
from backend.deck.store.open_book import open_book
from backend.tests.deck.builders import HUMAN, task, tab

AGENTS = frozenset({"real_agent"})


def row(row_id, parent, tier_id, standing=True, untouched=True) -> BookRow:
    return BookRow(row_id, parent, tier_id, standing, untouched)


def test_the_rule_splits_a_tier_id_where_the_door_does() -> None:
    assert rule.SEPARATOR == tier_id.SEPARATOR


def test_a_standing_row_of_a_missing_agent_that_nobody_touched_is_a_stray() -> None:
    rows = [row(1, None, None, standing=False), row(2, 1, "agent_a:normal"), row(3, 2, "agent_a:normal"),
            row(4, 1, "real_agent:normal"), row(5, 4, "real_agent:normal")]
    assert stray_ids(rows, AGENTS) == [2, 3]


@pytest.mark.parametrize("changed", [dict(untouched=False), dict(standing=False), dict(tier_id=None), dict(tier_id="nowhere")])
def test_a_row_that_fails_one_condition_is_kept(changed) -> None:
    base = dict(parent=None, tier_id="agent_a:normal")
    assert stray_ids([row(2, **{**base, **changed})], AGENTS) == []


def test_a_task_a_person_put_under_a_stray_project_keeps_the_project_and_its_waiting_task() -> None:
    rows = [row(2, None, "agent_a:normal"), row(3, 2, "agent_a:normal"), row(9, 2, None, standing=False)]
    assert stray_ids(rows, AGENTS) == []


def test_a_touched_waiting_task_keeps_its_project() -> None:
    rows = [row(2, None, "agent_a:normal"), row(3, 2, "agent_a:normal", untouched=False)]
    assert stray_ids(rows, AGENTS) == []


def test_no_row_is_a_stray_where_the_machine_names_no_agent() -> None:
    assert stray_ids([row(2, None, "agent_a:normal")], frozenset()) == []


@pytest.fixture
def book(tmp_path: Path, monkeypatch):
    """A declared book with the standing rows of a real tier, of an invented agent, and of another invented agent that was touched."""
    folder = tmp_path / "books"
    folder.mkdir()
    (folder / "personal.txt").write_text(f"personal {tmp_path}/state/personal.sqlite {tmp_path}/state -\n", encoding="utf-8")
    configuration = {"deck_books_dir": str(folder), "agents": {"real_agent": {}}}
    monkeypatch.setattr(_config, "get_config", lambda: configuration)
    _config.get_config.cache_clear = lambda: None  # type: ignore[attr-defined]
    monkeypatch.setattr(paths, "DATA_DIR", tmp_path / "data")
    database = open_book("personal", folder=folder)
    ids = {}
    for name, tier_id in (("real", "real_agent:normal"), ("stray", "agent_a:tiers/A"), ("touched", "agent_b:normal")):
        ids[name] = legacy_standing.ensure_standing_rows(database, tab(tier_id), tab_name=name, tier_id=tier_id)
    item_service.create_item(database, HUMAN, task(parent_id=ids["touched"].project_id))
    yield database, ids, tmp_path
    database.close()
    open_books.close_all()


def listed(database: DeckDatabase) -> list[int]:
    with database.reading() as connection:
        return [item.id for item in item_rows.list_all(connection)]


def test_the_start_hides_the_strays_after_a_copy_keeps_their_record_and_places_the_marker(book) -> None:
    database, ids, tmp_path = book
    before = listed(database)
    asyncio.run(stray_standing.hide_on_start())
    stray = {ids["stray"].project_id, ids["stray"].waiting_task_id}
    assert listed(database) == [row for row in before if row not in stray]
    assert {item.id for item in read_service.list_items(database)}.isdisjoint(stray)
    with database.reading() as connection:
        assert item_rows.get(connection, ids["stray"].project_id) is not None
        assert connection.execute("SELECT COUNT(*) FROM events WHERE item_id = ?", (ids["stray"].project_id,)).fetchone()[0] == 1
        key = item_rows.get(connection, ids["stray"].project_id).permanent_key
        assert key and item_rows.find_by_permanent_key(connection, key).id == ids["stray"].project_id
    (copy,) = (tmp_path / "state" / "backups").glob("*.sqlite")
    taken = sqlite3.connect(copy)
    assert taken.execute("SELECT hidden_at FROM items WHERE id = ?", (ids["stray"].project_id,)).fetchone()[0] is None
    taken.close()
    assert stray_standing.marker_path().is_file()


def test_with_the_marker_there_a_start_does_nothing(book) -> None:
    database, _, _ = book
    asyncio.run(stray_standing.hide_on_start())
    legacy_standing.ensure_standing_rows(database, tab("agent_c:normal"), tab_name="c", tier_id="agent_c:normal")
    after_new = listed(database)
    asyncio.run(stray_standing.hide_on_start())
    assert listed(database) == after_new


def test_a_start_with_no_stray_places_the_marker_and_makes_no_copy(book) -> None:
    database, ids, tmp_path = book
    asyncio.run(stray_standing.hide_on_start())
    stray_standing.marker_path().unlink()
    for copy in (tmp_path / "state" / "backups").glob("*.sqlite"):
        copy.unlink()
    asyncio.run(stray_standing.hide_on_start())
    assert stray_standing.marker_path().is_file() and not list((tmp_path / "state" / "backups").glob("*.sqlite"))
