"""Fills the notebook of the test backend with the questions of the operator whose "Talk ›" has to reach a conversation, for the scenario that
presses it (`scenarios/_regression/deck-talk.spec.js`, through `helpers/deck-sample.js`).

    python load_talk_deck_sample.py <notebook file> <tab of the first question> <tab of the second question> ...

A goal, a project and a task, and under the task one question of the operator's for each tab named: the row's `counterpart_tab` is that tab (the form a
question had before it moved to the task, which stays until it is answered). A second task of the project asks the operator one question itself (the form
a question has now: the task waits on them), as the third tab named asks it. A notebook that already has rows is left as it is.
"""
from __future__ import annotations

import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from backend.deck.item import Item  # noqa: E402
from backend.deck.sample.row_maker import row_maker  # noqa: E402
from backend.deck.sample.ticking_clock import TickingClock  # noqa: E402
from backend.deck.service import question_service, read_service  # noqa: E402
from backend.deck.store.deck_database import DeckDatabase  # noqa: E402
from backend.deck.vocabulary import OPERATOR, Level, WriterKind  # noqa: E402
from backend.deck.writer import Writer  # noqa: E402

TIER = "agent_e2e:tiers/AP/tiers/Deck"  # the tier the tasks are held by (the head tab of the scenario works in it)
OPERATOR_WRITER = Writer(WriterKind.HUMAN, "operator")
# The tab (by its place in the list) that asks its question on the task itself.
ASKING_TAB_NUMBER = 3


def _day(offset: int) -> str:
    return (date.today() + timedelta(days=offset)).isoformat()


def build_talk_sample(database: DeckDatabase, tabs: list[str]) -> None:
    """Fill an empty file: one question for each of `tabs`, in this order."""
    make = row_maker(database)
    goal = make(OPERATOR_WRITER, level=Level.GOAL, owner=TIER, title="会話へ行ける", deadline=_day(20), deadline_with="自分", due=_day(18), done_condition="押せば会話に移る")
    project = make(OPERATOR_WRITER, level=Level.PROJECT, origin="https://example.test/talk", parent_id=goal, title="会話の口", owner=TIER, deliverable="口", done_condition="動く",
                   purpose="話せる", due=_day(14))
    task = make(OPERATOR_WRITER, level=Level.TASK, parent_id=project, title="押したら移る", assignee=TIER, done_condition="移る", due=_day(5))
    for number, tab in enumerate(tabs, start=1):
        writer = Writer(WriterKind.TAB, tab, tier=TIER)
        make(writer, level=Level.SUBTASK, parent_id=task, title=f"問い {number}", assignee=OPERATOR, counterpart_tab=tab, needs_human=False,
             due=_day(1), conclusion=f"問い {number} の結論", recommendation="はい", candidates=("はい", "いいえ"), done_condition="操作者の答えが行に書かれる")
    if len(tabs) >= ASKING_TAB_NUMBER:
        asking = make(OPERATOR_WRITER, level=Level.TASK, parent_id=project, title="席を買う", assignee=TIER, done_condition="買う", due=_day(6))
        question_service.ask_item(database, Writer(WriterKind.TAB, tabs[ASKING_TAB_NUMBER - 1], tier=TIER), asking, question="どの席を買いますか", recommendation="小さい方",
                                  candidates=("小さい方", "大きい方"), due=_day(2), conclusion="2 つとも入る", needs_human=True,
                                  since_last="前に見積もりを見てもらってから、席の値段が出た", now_state="小さい方も大きい方も予算に入る",
                                  outcomes=("小さい方を買って、足りなければ後で足す", "大きい方を買って、当分は買い足さずに済む"))


def main(argv: list[str]) -> int:
    """Fill the notebook file named in `argv[0]` when it is empty (see the module docstring)."""
    with DeckDatabase.open(Path(argv[0]), clock=TickingClock()) as database:
        if not read_service.list_items(database):
            build_talk_sample(database, argv[1:])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
