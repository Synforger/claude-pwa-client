"""Fills the notebook of the test backend with the rows the pictures of the gantt, the list and the calendar's tasks are taken over
(`scenarios/_golden/deck-picture-fixes.spec.js`, through `helpers/deck-sample.js`).

    python load_picture_deck_sample.py <notebook file>

Every day is counted from today, so the picture is the same on any day. A goal with a project holds: bars that cross the left edge, the right edge and both edges
of the days the gantt shows (the picture's width is the gantt's default of three months), bars that lie wholly outside either edge, rows that wait for another row
(one held by a tab, one held by the operator, one in a notebook that is not here), a row whose due day is in next year (the list's column of due days has to hold it
on one line), and rows that are being done or due today and this week (the tasks beside the calendar's grid). The tasks are held by tiers, as the rows of the real
notebooks are. A notebook that already has rows is left as it is.
"""
from __future__ import annotations

import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from backend.deck.item import Item  # noqa: E402
from backend.deck.sample.ticking_clock import TickingClock  # noqa: E402
from backend.deck.service import item_service, link_service, read_service  # noqa: E402
from backend.deck.store.deck_database import DeckDatabase  # noqa: E402
from backend.deck.vocabulary import OPERATOR, Level, LinkKind, State, WriterKind  # noqa: E402
from backend.deck.writer import Writer  # noqa: E402

DECK = "agent_x:tiers/AP/tiers/Deck"
CLIENT = "agent_x:tiers/AP/tiers/Client"
OPERATOR_WRITER = Writer(WriterKind.HUMAN, "operator")
DECK_TAB = Writer(WriterKind.TAB, "tab-deck", tier=DECK)
CLIENT_TAB = Writer(WriterKind.TAB, "tab-client", tier=CLIENT)
# The goal and the project end after every day a row below them is given, the far one in next year included.
GOAL_END_DAYS = 520
PROJECT_END_DAYS = 500
ESTIMATE = dict(estimate_hours=3.0, estimate_head_pct=0.5, estimate_children_pct=1.0)


def _day(offset: int) -> str:
    return (date.today() + timedelta(days=offset)).isoformat()


def _next_year_day() -> str:
    """The ninth of January of next year: a day whose year is not today's, so the list writes the year with it."""
    return date(date.today().year + 1, 1, 9).isoformat()


def build_picture_sample(database: DeckDatabase) -> None:
    """Fill an empty file (see the module docstring)."""
    make = lambda writer, **fields: item_service.create_item(database, writer, Item(**fields)).id or 0  # noqa: E731
    goal = make(OPERATOR_WRITER, level=Level.GOAL, owner=DECK, title="目標: 絵を撮る", deadline=_day(GOAL_END_DAYS + 10), deadline_with="自分", due=_day(GOAL_END_DAYS), done_condition="絵が揃う")
    project = make(OPERATOR_WRITER, level=Level.PROJECT, origin="https://example.test/talk", parent_id=goal, title="PJ: 絵の行", owner=DECK, deliverable="絵", done_condition="絵が揃う", purpose="形を見る",
                   start_planned=_day(-40), due=_day(PROJECT_END_DAYS))

    def task(title, writer=DECK_TAB, assignee=DECK, **fields):
        base = dict(level=Level.TASK, parent_id=project, title=title, assignee=assignee, done_condition=f"{title} が済", **ESTIMATE)
        base.update(fields)
        return make(writer, **base)

    # Bars that cross an edge of the days the gantt shows (-7 to +83 from today at its default width).
    task("左の端をまたぐ棒", start_planned=_day(-20), due=_day(10))
    task("右の端をまたぐ棒", start_planned=_day(5), due=_day(150))
    task("両方の端をまたぐ棒", start_planned=_day(-30), due=_day(120))
    task("端の中の棒", start_planned=_day(2), due=_day(20))
    task("左の外へ丸ごと出た行", start_planned=_day(-40), due=_day(-20))
    task("右の外へ丸ごと出た行", start_planned=_day(100), due=_day(130))
    # Rows that wait for another row, and the rows they wait for.
    held_by_tab = task("依存の先 A", start_planned=_day(0), due=_day(6))
    held_by_operator = task("あなたの返事 D", assignee=OPERATOR, writer=OPERATOR_WRITER, start_planned=_day(0), due=_day(5))
    on_time = task("依存で待つ B (間に合う)", start_planned=_day(8), due=_day(15))
    too_late = task("依存で待つ C (間に合わない)", start_planned=_day(2), due=_day(5))
    on_operator = task("依存で待つ E (あなたの返事)", start_planned=_day(7), due=_day(14), assignee=CLIENT, writer=CLIENT_TAB)
    link_service.add_link(database, DECK_TAB, on_time, LinkKind.DEPENDS, held_by_tab)
    link_service.add_link(database, DECK_TAB, too_late, LinkKind.DEPENDS, held_by_tab)
    link_service.add_link(database, CLIENT_TAB, on_operator, LinkKind.DEPENDS, held_by_operator)
    # A row whose due day is in next year.
    task("年をまたぐ due", start_planned=_day(1), due=_next_year_day())
    # Rows that are being done or due in the week, with the rank the backend gives them, and a subtask of one of them.
    doing = task("進行中の行", start_planned=_day(-3), due=_day(9))
    item_service.start_item(database, DECK_TAB, doing, "session-picture")
    task("今日が due の行", start_planned=_day(-1), due=_day(0))
    task("今週が due の行", start_planned=_day(0), due=_day(2))
    make(DECK_TAB, level=Level.SUBTASK, parent_id=doing, title="進行中の行の依頼", assignee=DECK, done_condition="済", start_planned=_day(-2), due=_day(1), **ESTIMATE)
    done = task("済んだ行", start_planned=_day(-12), due=_day(-3))
    item_service.start_item(database, DECK_TAB, done, "session-done")
    item_service.record_actual(database, DECK_TAB, done, head_pct=0.4, children_pct=0.8, hours=2.5)
    item_service.move_state(database, DECK_TAB, done, State.DONE, evidence="commit abc1234")


def main(argv: list[str]) -> int:
    """Fill the notebook file named in `argv` when it is empty (see the module docstring)."""
    with DeckDatabase.open(Path(argv[0]), clock=TickingClock()) as database:
        if not read_service.list_items(database):
            build_picture_sample(database)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
