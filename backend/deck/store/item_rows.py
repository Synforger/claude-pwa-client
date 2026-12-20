"""Rows of `items` as `Item` values: read one or all, add one, replace one, move positions. Reads and writes the table
only; judging whether a write is allowed is `rules/`, deciding to write is `service/`. The lists leave out a hidden row (one
with `hidden_at`); a row read by its number or its key is found hidden or not. Used by `service/`.
"""
from __future__ import annotations

import json
import sqlite3
from typing import Any

from backend.deck.item import FIELD_NAMES, Item
from backend.deck.rules.party_form import IDENTITY, PartyForm
from backend.deck.store.deck_database import parties_of
from backend.deck.vocabulary import CLOSED_STATES, Health, Level, State

_COLUMNS = ", ".join(FIELD_NAMES)
_WRITTEN = [name for name in FIELD_NAMES if name != "id"]
#: The fields that hold a tier id: written in the form of the book (`PartyForm`).
TIER_FIELDS = ("owner", "assignee")


def to_item(row: sqlite3.Row, parties: PartyForm = IDENTITY) -> Item:
    values: dict[str, Any] = {name: row[name] for name in FIELD_NAMES}
    for name in TIER_FIELDS:
        values[name] = parties.read(values[name])
    values["level"] = Level(values["level"])
    values["state"] = State(values["state"])
    values["health"] = Health(values["health"]) if values["health"] is not None else None
    values["needs_human"] = bool(values["needs_human"])
    values["candidates"] = tuple(json.loads(values["candidates"]))
    values["outcomes"] = tuple(json.loads(values["outcomes"]))
    return Item(**values)


def _parameters(item: Item, parties: PartyForm) -> dict[str, Any]:
    values: dict[str, Any] = {name: getattr(item, name) for name in FIELD_NAMES}
    for name in TIER_FIELDS:
        values[name] = parties.written(values[name])
    for name in ("level", "state", "health"):
        values[name] = values[name].value if values[name] is not None else None
    values["needs_human"] = int(item.needs_human)
    values["candidates"] = json.dumps(list(item.candidates), ensure_ascii=False)
    values["outcomes"] = json.dumps(list(item.outcomes), ensure_ascii=False)
    return values


def get(connection: sqlite3.Connection, item_id: int) -> Item | None:
    row = connection.execute(f"SELECT {_COLUMNS} FROM items WHERE id = ?", (item_id,)).fetchone()
    return to_item(row, parties_of(connection)) if row is not None else None


def ancestors_of(connection: sqlite3.Connection, parent_id: int | None) -> list[Item]:
    """The row `parent_id` names and the rows above it up to the goal, nearest first; none for no parent. A row that is not there
    or a loop ends the walk."""
    found: list[Item] = []
    seen: set[int] = set()
    while parent_id is not None and parent_id not in seen:
        seen.add(parent_id)
        row = get(connection, parent_id)
        if row is None:
            break
        found.append(row)
        parent_id = row.parent_id
    return found


def list_all(connection: sqlite3.Connection) -> list[Item]:
    """Every row, by id."""
    return [to_item(row, parties_of(connection)) for row in connection.execute(f"SELECT {_COLUMNS} FROM items WHERE hidden_at IS NULL ORDER BY id")]


def list_children(connection: sqlite3.Connection, parent_id: int | None) -> list[Item]:
    """The rows under `parent_id` (the goals for `None`), in their position."""
    rows = connection.execute(
        f"SELECT {_COLUMNS} FROM items WHERE parent_id IS ? AND hidden_at IS NULL ORDER BY position, id", (parent_id,)
    )
    return [to_item(row, parties_of(connection)) for row in rows]


def open_rows_below(connection: sqlite3.Connection, item_id: int) -> list[Item]:
    """The rows under `item_id`, at any depth, that are not closed (a hidden row is not read), in the order they are found."""
    found: list[Item] = []
    seen = {item_id}
    pending = [item_id]
    while pending:
        for child in list_children(connection, pending.pop()):
            if child.id is None or child.id in seen:
                continue
            seen.add(child.id)
            pending.append(child.id)
            if child.state not in CLOSED_STATES:
                found.append(child)
    return found


def find_by_permanent_key(connection: sqlite3.Connection, key: str) -> Item | None:
    row = connection.execute(f"SELECT {_COLUMNS} FROM items WHERE permanent_key = ?", (key,)).fetchone()
    return to_item(row, parties_of(connection)) if row is not None else None


def find_by_source(connection: sqlite3.Connection, source_name: str, source_id: str) -> Item | None:
    row = connection.execute(
        f"SELECT {_COLUMNS} FROM items WHERE source_name = ? AND source_id = ?", (source_name, source_id)
    ).fetchone()
    return to_item(row, parties_of(connection)) if row is not None else None


def list_assigned_open(connection: sqlite3.Connection, assignee: str) -> list[Item]:
    """The rows whose assignee is `assignee` and that are neither done nor cancelled, by id."""
    rows = connection.execute(
        f"SELECT {_COLUMNS} FROM items WHERE assignee = ? AND state NOT IN (?, ?) AND hidden_at IS NULL ORDER BY id",
        (parties_of(connection).written(assignee), State.DONE.value, State.CANCELLED.value),
    )
    return [to_item(row, parties_of(connection)) for row in rows]


def list_open_tasks_under_owner(connection: sqlite3.Connection, owner: str) -> list[Item]:
    """The tasks, neither done nor cancelled, under a project whose owner is `owner`, by id."""
    columns = ", ".join(f"task.{name}" for name in FIELD_NAMES)
    rows = connection.execute(
        f"SELECT {columns} FROM items AS task JOIN items AS project ON task.parent_id = project.id "
        "WHERE project.level = ? AND project.owner = ? AND task.level = ? AND task.state NOT IN (?, ?) AND task.hidden_at IS NULL ORDER BY task.id",
        (Level.PROJECT.value, parties_of(connection).written(owner), Level.TASK.value, State.DONE.value, State.CANCELLED.value),
    )
    return [to_item(row, parties_of(connection)) for row in rows]


def next_position(connection: sqlite3.Connection, parent_id: int | None) -> int:
    row = connection.execute("SELECT COALESCE(MAX(position), -1) + 1 FROM items WHERE parent_id IS ?", (parent_id,)).fetchone()
    return row[0]


def add(connection: sqlite3.Connection, item: Item) -> int:
    """Add a row. → its id."""
    placeholders = ", ".join(f":{name}" for name in _WRITTEN)
    cursor = connection.execute(f"INSERT INTO items ({', '.join(_WRITTEN)}) VALUES ({placeholders})", _parameters(item, parties_of(connection)))
    return int(cursor.lastrowid)


def replace(connection: sqlite3.Connection, item: Item) -> None:
    """Write every field of the row `item.id`."""
    assignments = ", ".join(f"{name} = :{name}" for name in _WRITTEN)
    connection.execute(f"UPDATE items SET {assignments} WHERE id = :id", _parameters(item, parties_of(connection)))
