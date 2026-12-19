"""Makes the rows of a sample notebook that is built by hand, one call for each row: a project, task or request with a due day gets a
start day when it names none (the latest start above it, else well before today), since a row under a dated row holds a start and a due day (`rules/deadline_rules.py`) and
these notebooks name the dates they are about. Used by the scripts that fill the notebooks of the end-to-end scenarios
(`tests/e2e/helpers/load_*.py`).
"""
from __future__ import annotations

from datetime import date, timedelta
from typing import Any, Callable

from backend.deck.item import Item
from backend.deck.service import item_service, read_service
from backend.deck.store.deck_database import DeckDatabase
from backend.deck.vocabulary import OPERATOR, Level
from backend.deck.writer import Writer

# How long before today a row without a start is said to have started: before every due day the notebooks use.
START_DAYS_BEFORE = 60
STARTED_LEVELS = frozenset({Level.PROJECT, Level.TASK, Level.SUBTASK})


def row_maker(database: DeckDatabase, today: date | None = None) -> Callable[..., int]:
    """`make(writer, **fields)` that adds the row and gives its number; a row with a due day and no start gets the latest start above it, or
    `START_DAYS_BEFORE` days before `today` (today when left out) when none stands above, as its start, except a question of the operator's,
    which holds none."""
    earliest = ((today or date.today()) - timedelta(days=START_DAYS_BEFORE)).isoformat()

    def start_under(parent_id: int | None) -> str:
        found = []
        while parent_id is not None and (row := read_service.get_item(database, parent_id)) is not None:
            if row.start_planned:
                found.append(row.start_planned)
            parent_id = row.parent_id
        return max(found, default=earliest)

    def make(writer: Writer, **fields: Any) -> int:
        asks_start = fields.get("level") in STARTED_LEVELS and fields.get("due") and fields.get("assignee") != OPERATOR
        if asks_start and not fields.get("start_planned"):
            fields = {**fields, "start_planned": start_under(fields.get("parent_id"))}
        return item_service.create_item(database, writer, Item(**fields)).id or 0

    return make
