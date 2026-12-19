"""Step 10 of the tables, the amounts of the rows that were dollars becoming % of the 7-day window: each value divided by the yardstick of the
account of the tier that holds its row (the head's by the head's account, the children's by the children's), the columns renamed, an amount
that has no yardstick stopping the step with nothing written, and a file with no amounts taking the step without any yardstick."""
from __future__ import annotations

import sqlite3
import pytest

from backend.deck.store.deck_database import DeckDatabase
from backend.deck.store.migration_list import MIGRATIONS
from backend.deck.store.migrations import MigrationStopped, current_version
from backend.deck.store.scale import RowScales, Scale

NOW = "2026-12-01T00:00:00+00:00"
DECK_TIER = "agent_a:tiers/AP/tiers/Deck"
COMPANY_TIER = "agent_a:tiers/company"
BEFORE_STEP = 9


class TierYardstick:
    """A yardstick with a scale for each tier id given: `{tier: (head dollars per 1%, children dollars per 1%)}`; `None` is no scale."""

    def __init__(self, scales: dict[str | None, tuple[float | None, float | None]]) -> None:
        self.scales = scales

    def scales_of(self, holder: str | None) -> RowScales:
        head, children = self.scales.get(holder, (None, None))
        return RowScales(Scale("head-account", head), Scale("children-account", children))


def yardstick_of(scales: dict[str | None, tuple[float | None, float | None]]):
    """The reader `DeckDatabase.open` is given, as the doors give `Yardstick.read`."""
    return lambda: TierYardstick(scales)


def file_before_the_step(tmp_path, rows: list[dict]) -> str:
    """A file at step 9 whose `items` hold `rows` (each the columns to write, the amounts under their old names)."""
    path = str(tmp_path / "deck.sqlite")
    DeckDatabase.open(path, migrations_to_take=MIGRATIONS[:BEFORE_STEP]).close()
    connection = sqlite3.connect(path)
    for row in rows:
        values = {"level": "task", "title": "row", "state": "todo", "created_at": NOW, "updated_at": NOW, **row}
        connection.execute(f"INSERT INTO items ({', '.join(values)}) VALUES ({', '.join('?' for _ in values)})", list(values.values()))
    connection.commit()
    connection.close()
    return path


def read_rows(path: str) -> list[sqlite3.Row]:
    connection = sqlite3.connect(path)
    connection.row_factory = sqlite3.Row
    rows = connection.execute("SELECT * FROM items ORDER BY id").fetchall()
    connection.close()
    return rows


def test_each_amount_is_divided_by_the_yardstick_of_the_account_that_pays_it_and_the_columns_are_renamed(tmp_path) -> None:
    path = file_before_the_step(tmp_path, [
        {"assignee": DECK_TIER, "estimate_head_usd": 3.0, "estimate_children_usd": 6.0, "estimate_hours": 2.0,
         "actual_head_usd": 1.5, "actual_children_usd": 0.0, "actual_hours": 1.0},
        {"owner": COMPANY_TIER, "estimate_head_usd": 4.0},
    ])
    DeckDatabase.open(path, scale_source=yardstick_of({DECK_TIER: (30.0, 20.0), COMPANY_TIER: (10.0, 10.0)})).close()
    first, second = read_rows(path)
    assert "estimate_head_usd" not in first.keys() and "actual_children_usd" not in first.keys()
    assert (first["estimate_head_pct"], first["estimate_children_pct"], first["estimate_hours"]) == (0.1, 0.3, 2.0)
    assert (first["actual_head_pct"], first["actual_children_pct"], first["actual_hours"]) == (0.05, 0.0, 1.0)
    assert (second["estimate_head_pct"], second["estimate_children_pct"], second["actual_head_pct"]) == (0.4, None, None)
    connection = sqlite3.connect(path)
    assert connection.execute("SELECT name FROM schema_version WHERE version = 10").fetchone() == ("pct",)
    connection.close()


def test_a_row_below_a_row_that_holds_it_takes_the_scale_of_the_holder_above(tmp_path) -> None:
    path = file_before_the_step(tmp_path, [
        {"id": 1, "level": "project", "owner": DECK_TIER},
        {"id": 2, "parent_id": 1, "estimate_head_usd": 3.0},
    ])
    DeckDatabase.open(path, scale_source=yardstick_of({DECK_TIER: (6.0, 6.0)})).close()
    assert read_rows(path)[1]["estimate_head_pct"] == 0.5


def test_an_amount_with_no_yardstick_stops_the_step_and_nothing_is_written(tmp_path) -> None:
    path = file_before_the_step(tmp_path, [
        {"assignee": DECK_TIER, "estimate_head_usd": 3.0, "estimate_children_usd": 6.0},
        {"assignee": COMPANY_TIER, "estimate_head_usd": 4.0},
    ])
    with pytest.raises(MigrationStopped) as stopped:
        DeckDatabase.open(path, scale_source=yardstick_of({DECK_TIER: (30.0, None), COMPANY_TIER: (10.0, 10.0)}))
    assert "row 1 estimate_children_usd" in str(stopped.value) and "children-account" in str(stopped.value)
    connection = sqlite3.connect(path)
    connection.row_factory = sqlite3.Row
    assert current_version(connection) == BEFORE_STEP
    assert connection.execute("SELECT estimate_head_usd, estimate_children_usd FROM items WHERE id = 1").fetchone()[:] == (3.0, 6.0)
    connection.close()


def test_an_amount_opened_by_one_that_gave_no_yardstick_stops_the_step_the_same_way(tmp_path) -> None:
    path = file_before_the_step(tmp_path, [{"assignee": DECK_TIER, "estimate_head_usd": 3.0}])
    with pytest.raises(MigrationStopped, match="gave none"):
        DeckDatabase.open(path)
    connection = sqlite3.connect(path)
    assert current_version(connection) == BEFORE_STEP
    connection.close()


def test_a_file_with_no_amount_takes_the_step_without_reading_any_yardstick(tmp_path) -> None:
    path = file_before_the_step(tmp_path, [{"title": "no amounts", "estimate_hours": 2.0}])

    def no_reading() -> None:
        raise AssertionError("the yardstick is not needed")

    DeckDatabase.open(path, scale_source=no_reading).close()
    (row,) = read_rows(path)
    assert row["estimate_head_pct"] is None and row["estimate_hours"] == 2.0


def test_a_new_file_has_the_pct_columns_and_the_step_in_its_record(tmp_path) -> None:
    with DeckDatabase.open(tmp_path / "new.sqlite") as database, database.reading() as connection:
        columns = {row[1] for row in connection.execute("PRAGMA table_info(items)")}
        assert {"estimate_head_pct", "estimate_children_pct", "actual_head_pct", "actual_children_pct"} <= columns
        assert not {name for name in columns if name.endswith("_usd")}
        assert current_version(connection) == len(MIGRATIONS)
