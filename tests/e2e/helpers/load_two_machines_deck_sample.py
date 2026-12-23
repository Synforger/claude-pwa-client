"""Fills the notebook of one test backend with a small Deck of its own, for the scenario in which two machines read each other's Deck
(`scenarios/_golden/deck-two-machines.spec.js`, through `helpers/two-machines-deck.js`).

    python load_two_machines_deck_sample.py <notebook file> <label> <tab of the questions>

A goal, a project and a task, two questions of the operator's under the task (the form a question had before it moved to the task, held by the tab
named) and a task that asks the operator itself. Every title starts with `<label>`, so that a row on a screen says which machine's notebook it is from.
A notebook that already has rows is left as it is.
"""
from __future__ import annotations

import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from backend.deck.sample.row_maker import row_maker  # noqa: E402
from backend.deck.sample.ticking_clock import TickingClock  # noqa: E402
from backend.deck.service import question_service, read_service  # noqa: E402
from backend.deck.store.deck_database import DeckDatabase  # noqa: E402
from backend.deck.vocabulary import OPERATOR, Level, WriterKind  # noqa: E402
from backend.deck.writer import Writer  # noqa: E402

TIER = "agent_e2e:tiers/AP/tiers/Deck"
OPERATOR_WRITER = Writer(WriterKind.HUMAN, "operator")


def _day(offset: int) -> str:
    return (date.today() + timedelta(days=offset)).isoformat()


def build_sample(database: DeckDatabase, label: str, tab: str) -> None:
    """Fill an empty file (see the module docstring)."""
    make = row_maker(database)
    goal = make(OPERATOR_WRITER, level=Level.GOAL, owner=TIER, title=f"{label}の目標", deadline=_day(20), deadline_with="自分", due=_day(18), done_condition="終わる")
    project = make(OPERATOR_WRITER, level=Level.PROJECT, origin="https://example.test/talk", parent_id=goal, title=f"{label}のプロジェクト", owner=TIER, deliverable="成果", done_condition="動く",
                   purpose="進める", due=_day(14))
    task = make(OPERATOR_WRITER, level=Level.TASK, parent_id=project, title=f"{label}のタスク", assignee=TIER, done_condition="タスクが一覧に出る", due=_day(5))
    writer = Writer(WriterKind.TAB, tab, tier=TIER)
    for number in (1, 2):
        make(writer, level=Level.SUBTASK, parent_id=task, title=f"{label}の問い {number}", assignee=OPERATOR, counterpart_tab=tab, needs_human=False,
             due=_day(number), conclusion=f"{label}の問い {number} の結論", recommendation="はい", candidates=("はい", "いいえ"), done_condition="操作者の答えが行に書かれる")
    asking = make(OPERATOR_WRITER, level=Level.TASK, parent_id=project, title=f"{label}の席を買う", assignee=TIER, done_condition="買う", due=_day(6))
    question_service.ask_item(database, writer, asking, question=f"{label}はどの席を買いますか", recommendation="小さい方", candidates=("小さい方", "大きい方"),
                              due=_day(3), conclusion="2 つとも入る", needs_human=True,
                              since_last="前に見積もりを見てもらってから、席の値段が出た", now_state="小さい方も大きい方も予算に入る",
                              outcomes=("小さい方を買って、足りなければ後で足す", "大きい方を買って、当分は買い足さずに済む"))


def main(argv: list[str]) -> int:
    """Fill the notebook file named in `argv[0]` when it is empty (see the module docstring)."""
    with DeckDatabase.open(Path(argv[0]), clock=TickingClock()) as database:
        if not read_service.list_items(database):
            build_sample(database, argv[1], argv[2])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
