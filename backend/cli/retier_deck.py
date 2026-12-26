"""What changes in the Deck books `cpc retier` moves to new tiers. Reads them and writes nothing; called by `retier_plan.py`.

A book is a SQLite file the declaration files name (`deck/store/book_declarations.py`). The fields that hold a tier are the
tier ids (`<agent id>:<tier>`, `deck/doors/tier_id.py`):

- `items.owner`, `items.assignee` and `items.reviewer`: the rows of the agent whose tier moves
- `pending_notices.to_party`: the notices owed and not yet delivered or given up (= a tier id, or a tab id that stays)
- the key of the standing rows, which is made from the tab name of the tier
  (`retier_deck_standing.py`: also where an old pair of standing rows is folded into the pair the new tier made)

The record (`events`) is only ever added to, and a row's words (title, description, the text of a request, an answer) are
the people's; both stay as they were written (a standing row's title does not hold the tab name, so only its key moves). A row
of another agent, a row held by the operator or by a person's name, and a tier no old head fits stay too.

Like `retier_stores.py` this file loads no state of the backend: it reads the declaration files and the books themselves.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Iterable
from contextlib import closing
from dataclasses import dataclass, field
from pathlib import Path

from backend.cli.retier_changes import FileChange
from backend.cli.retier_deck_standing import StandingRow, standing_changes
from backend.cli.retier_map import RetierMap
from backend.deck.book_declaration import BookDeclaration
from backend.deck.doors.tier_id import make_tier_id, split_tier_id, standing_name
from backend.deck.store.book_declarations import default_declaration_folder, read_declarations

#: The columns of `items` that hold a tier id
TIER_COLUMNS = ("owner", "assignee", "reviewer")
#: How long the read of a book waits for a lock another process holds
BUSY_TIMEOUT_SEC = 5.0


@dataclass
class DeckPlan:
    """What the Deck books need: the changes (one for each book), how many rows get a new owner, assignee or key, how many
    owed notices get a new address, and the standing rows folded, one line each (`<book> #<old id> → #<id it went into>`)."""

    changes: list[FileChange] = field(default_factory=list)
    row_count: int = 0
    notice_count: int = 0
    folds: list[str] = field(default_factory=list)


def declared_books(settings: dict) -> list[BookDeclaration]:
    """The books the declaration files name, in the folder the configuration's `deck_books_dir` gives (else the default)."""
    configured = settings.get("deck_books_dir")
    if isinstance(configured, str) and configured.strip():
        folder = Path(configured).expanduser()
    else:
        folder = default_declaration_folder()
        if folder is None:
            return []
    return list(read_declarations(folder).books)


def plan(retier_map: RetierMap, agents: set[str], declared: list[BookDeclaration], tiers: Iterable[str]) -> DeckPlan:
    """The plan for the `declared` books that exist, one change for each file. `tiers` are the tiers the state names, from
    which the old tab names of the standing rows are made (the old heads of the map are added)."""
    result = DeckPlan()
    renames = standing_renames(retier_map, agents, {*tiers, *retier_map.old_heads})
    seen: set[Path] = set()
    for book in declared:
        file = book.database_file
        if not file.is_file() or file.resolve() in seen:
            continue
        seen.add(file.resolve())
        statements, rows, notices, folds = _statements(file, retier_map, agents, renames)
        if statements:
            result.changes.append(FileChange(file, f"deck/{book.name}.sqlite", statements=tuple(statements)))
            result.row_count += rows
            result.notice_count += notices
            result.folds += [f"{book.name} #{old} → #{new}" for old, new in folds]
    return result


def moved_party(value: str, retier_map: RetierMap, agents: set[str]) -> str | None:
    """The tier id `value` moves to, or None when it is not a tier id of one of the `agents` or no old head fits its tier."""
    parts = split_tier_id(value)
    if parts is None or parts[0] not in agents:
        return None
    tier = retier_map.moved(parts[1])
    return None if tier is None else make_tier_id(parts[0], tier)


def standing_renames(retier_map: RetierMap, agents: set[str], tiers: Iterable[str]) -> dict[str, str]:
    """The tab names of the standing rows that change: the old name → the new one, for each tier of each agent that moves."""
    renames: dict[str, str] = {}
    for agent_id in agents:
        for tier in tiers:
            moved = retier_map.moved(tier)
            if moved is None:
                continue
            old, new = standing_name(make_tier_id(agent_id, tier)), standing_name(make_tier_id(agent_id, moved))
            if old != new:
                renames[old] = new
    return renames


def _statements(file: Path, retier_map: RetierMap, agents: set[str], renames: dict[str, str]
                ) -> tuple[list[tuple[str, tuple[object, ...]]], int, int, list[tuple[int, int]]]:
    """The updates one book needs, how many of its rows and owed notices change, and its folds. Raises `sqlite3.Error` when
    it cannot be read."""
    with closing(sqlite3.connect(f"{file.resolve().as_uri()}?mode=ro", uri=True, timeout=BUSY_TIMEOUT_SEC)) as connection:
        present = {column[1] for column in connection.execute("PRAGMA table_info(items)")}
        # a book no backend has opened since a column was added does not hold it yet
        tier_columns = [column for column in TIER_COLUMNS if column in present]
        item_rows = connection.execute(
            f"SELECT id, parent_id, position, permanent_key, {', '.join(tier_columns)} FROM items").fetchall()
        notice_rows = connection.execute(
            "SELECT id, to_party FROM pending_notices WHERE delivered_at IS NULL AND gave_up_at IS NULL").fetchall()
    standing = standing_changes([StandingRow(*row[:4]) for row in item_rows], renames)
    statements = list(standing.statements)
    moved_rows = set(standing.rekeyed)
    for row in item_rows:
        row_id = row[0]
        if row_id in standing.removed:
            continue
        for column, value in zip(tier_columns, row[4:]):
            moved = moved_party(value, retier_map, agents) if isinstance(value, str) else None
            if moved is not None:
                statements.append((f"UPDATE items SET {column} = ? WHERE id = ?", (moved, row_id)))
                moved_rows.add(row_id)
    notice_count = 0
    for notice_id, address in notice_rows:
        moved = moved_party(address, retier_map, agents) if isinstance(address, str) else None
        if moved is not None:
            statements.append(("UPDATE pending_notices SET to_party = ? WHERE id = ?", (moved, notice_id)))
            notice_count += 1
    return statements, len(moved_rows), notice_count, standing.folds
