"""Fills the notebook of the test backend with the rows the gantt draws in its different ways, for the scenario of the rows that have only a start day or
only a due day (`scenarios/_golden/deck-gantt-ends.spec.js`, through `helpers/deck-sample.js`).

    python load_gantt_ends_deck_sample.py <notebook file>

A goal with a project of tasks, one for each way a row's days can stand: both days, a due day only (also one that is late and one far to the right), a start day
only (one that has begun and one that is still ahead), one day, and no day at all. The rules of a new row ask a task for a start day and a due day when a row above it has a
date, so the rows without one of them are written the way the rows made before that rule are kept: without the rules (`insert_with_record`). A notebook that already
has rows is left as it is.
"""
from __future__ import annotations

import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from backend.deck.item import Item  # noqa: E402
from backend.deck.sample.ticking_clock import TickingClock  # noqa: E402
from backend.deck.service import item_service, read_service  # noqa: E402
from backend.deck.service.item_insert import insert_with_record  # noqa: E402
from backend.deck.store.deck_database import DeckDatabase  # noqa: E402
from backend.deck.vocabulary import Level, WriterKind  # noqa: E402
from backend.deck.writer import Writer  # noqa: E402

TIER = "agent_x:tiers/Ends"
OPERATOR_WRITER = Writer(WriterKind.HUMAN, "operator")


def _day(offset: int) -> str:
    return (date.today() + timedelta(days=offset)).isoformat()


def build_gantt_ends_sample(database: DeckDatabase) -> None:
    """Fill an empty file (see the module docstring)."""
    make = lambda **fields: item_service.create_item(database, OPERATOR_WRITER, Item(**fields)).id or 0  # noqa: E731
    goal = make(level=Level.GOAL, owner=TIER, title="Gantt ends goal", deadline=_day(100), deadline_with="自分", due=_day(95), done_condition="every shape is read")
    project = make(level=Level.PROJECT, origin="https://example.test/talk", parent_id=goal, title="Gantt ends project", owner=TIER, deliverable="the gantt", done_condition="drawn",
                   purpose="show how a row's days stand", start_planned=_day(-6), due=_day(90))
    task = lambda title, **days: Item(level=Level.TASK, parent_id=project, title=title, assignee=TIER, done_condition=f"{title} is read", **days)  # noqa: E731
    for item in (task("Both days", start_planned=_day(-3), due=_day(9)), task("One day", start_planned=_day(4), due=_day(4))):
        item_service.create_item(database, OPERATOR_WRITER, item)
    with database.transaction() as connection:
        for item in (task("Due only", due=_day(12)), task("Due only, late", due=_day(-2)), task("Due only, far right", due=_day(60)),
                     task("Start only, begun", start_planned=_day(-5)), task("Start only, ahead", start_planned=_day(6)), task("No days")):
            insert_with_record(connection, database.stamp(None), OPERATOR_WRITER, item)


def main(argv: list[str]) -> int:
    """Fill the notebook file named in `argv` when it is empty (see the module docstring)."""
    with DeckDatabase.open(Path(argv[0]), clock=TickingClock()) as database:
        if not read_service.list_items(database):
            build_gantt_ends_sample(database)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
