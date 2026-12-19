"""Step 10 of the tables: the four amounts of `items` that were dollars (`estimate_head_usd`, `estimate_children_usd`,
`actual_head_usd`, `actual_children_usd`) become `estimate_head_pct`, `estimate_children_pct`, `actual_head_pct` and
`actual_children_pct`, the share of the 7-day window of the account that pays them. Each value is divided by the dollars that make
1% of that account's window (the `usage_yardstick` file, read by `doors/yardstick.py`, which whoever opens the file gives): the head's value by the yardstick
of the account of the tier that holds the row, the children's value by that of the account its children run on. A value that has
no yardstick to be divided by stops the step, and nothing is written (the file stays at step 9): no 0 and no blank is put in its
place. A file with no amounts needs no yardstick, and a file opened by one that gave none is stopped the same way. The lines of the record (`events`) are only added and keep the names they were
written with. Listed in `store/migration_list.py`.
"""
from __future__ import annotations

import sqlite3

from backend.deck.item import Item
from backend.deck.rules.outlook_window import holder_of
from backend.deck.store.migrations import Migration, MigrationInputs, MigrationStopped
from backend.deck.store.scale import ScaleSource

PCT_DECIMALS = 4
# (the column before, the column after, whether the head's yardstick divides it).
COLUMNS = (
    ("estimate_head_usd", "estimate_head_pct", True),
    ("estimate_children_usd", "estimate_children_pct", False),
    ("actual_head_usd", "actual_head_pct", True),
    ("actual_children_usd", "actual_children_pct", False),
)


def convert(connection: sqlite3.Connection, inputs: MigrationInputs) -> None:
    """Rename the four columns and write each value as a % of its account's window."""
    sources = ", ".join(old for old, _new, _head in COLUMNS)
    rows = connection.execute(f"SELECT id, parent_id, owner, assignee, {sources} FROM items").fetchall()
    holding = [row for row in rows if any(row[old] is not None for old, _new, _head in COLUMNS)]
    converted = _converted(holding, rows, _scale_source(inputs)) if holding else []
    for old, new, _head in COLUMNS:
        connection.execute(f"ALTER TABLE items RENAME COLUMN {old} TO {new}")
    for item_id, column, value in converted:
        connection.execute(f"UPDATE items SET {column} = ? WHERE id = ?", (value, item_id))


def _scale_source(inputs: MigrationInputs) -> ScaleSource:
    if inputs.scale_source is None:
        raise MigrationStopped("the amounts cannot be turned into % without a yardstick, and whoever opened the file gave none (step 10 stopped, nothing was written)")
    return inputs.scale_source()


def _converted(holding: list[sqlite3.Row], rows: list[sqlite3.Row], yardstick: ScaleSource) -> list[tuple[int, str, float]]:
    by_id = {row["id"]: Item(id=row["id"], parent_id=row["parent_id"], owner=row["owner"], assignee=row["assignee"]) for row in rows}
    found: list[tuple[int, str, float]] = []
    lacking: list[str] = []
    for row in holding:
        scales = yardstick.scales_of(holder_of(by_id[row["id"]], by_id))
        for old, new, head in COLUMNS:
            if row[old] is None:
                continue
            scale = scales.head if head else scales.children
            pct = scale.pct_of(row[old])
            if pct is None:
                lacking.append(f"row {row['id']} {old}: {scale.lacks()}")
            else:
                found.append((row["id"], new, round(pct, PCT_DECIMALS)))
    if lacking:
        raise MigrationStopped("the amounts cannot be turned into % without a guess (step 10 stopped, nothing was written): " + "; ".join(lacking))
    return found


STEP = Migration(version=10, name="pct", run=convert)
