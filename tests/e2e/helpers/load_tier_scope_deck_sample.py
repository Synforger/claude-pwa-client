"""Fills the notebook of the test backend with a company's rows, for the scenario of the tier choice and of the goal that holds only proposals
(`scenarios/_golden/deck-tier-scope.spec.js`, through `helpers/deck-sample.js`).

    python load_tier_scope_deck_sample.py <notebook file>

A goal of a company agent's tier with a project and its tasks (the second notebook of the list, beside the sample's), and a goal that holds nothing but two
provisional rows a tab put forward in one proposal (it would look empty). A notebook that already has rows is left as it is.
"""
from __future__ import annotations

import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from backend.deck.item import Item  # noqa: E402
from backend.deck.proposal import ProposalWords  # noqa: E402
from backend.deck.sample.row_maker import row_maker  # noqa: E402
from backend.deck.sample.ticking_clock import TickingClock  # noqa: E402
from backend.deck.service import item_service, read_service  # noqa: E402
from backend.deck.store.deck_database import DeckDatabase  # noqa: E402
from backend.deck.vocabulary import Level, State, WriterKind  # noqa: E402
from backend.deck.writer import Writer  # noqa: E402

GUARD_TIER = "agent_company:tiers/Guard"
OPERATOR_WRITER = Writer(WriterKind.HUMAN, "operator")
TAB_WRITER = Writer(WriterKind.TAB, "ses_scopetab00001", tier=GUARD_TIER)


def _day(offset: int) -> str:
    return (date.today() + timedelta(days=offset)).isoformat()


def build_tier_scope_sample(database: DeckDatabase) -> None:
    """Fill an empty file (see the module docstring)."""
    make = row_maker(database)
    goal = make(OPERATOR_WRITER, level=Level.GOAL, owner=GUARD_TIER, title="Company goal with its rows", deadline=_day(20), deadline_with="自分", due=_day(18),
                done_condition="the guard runs")
    project = make(OPERATOR_WRITER, level=Level.PROJECT, origin="https://example.test/talk", parent_id=goal, title="Guard project", owner=GUARD_TIER, deliverable="the guard",
                   done_condition="the guard is on", purpose="keep the line", due=_day(14))
    for title, offset in (("Guard task one", 1), ("Guard task two", 2)):
        make(TAB_WRITER, level=Level.TASK, parent_id=project, title=title, assignee=GUARD_TIER, done_condition=f"{title} is done", due=_day(offset))

    empty_looking = make(OPERATOR_WRITER, level=Level.GOAL, owner=GUARD_TIER, title="Company goal that holds only proposals", deadline=_day(30), deadline_with="自分",
                         due=_day(28), done_condition="the rows are decided")
    words = ProposalWords(reason="nothing is under the goal yet", summary="Put two projects under the goal", context="The tab saw an empty goal",
                          since_last="The goal was made and nobody has put a project under it", now_state="The goal holds no row",
                          if_passed="Two projects stand under the goal and the tab starts on them")
    for title in ("Proposed project one", "Proposed project two"):
        item_service.make_item(database, TAB_WRITER, Item(level=Level.PROJECT, origin="https://example.test/talk", parent_id=empty_looking, title=title, owner=GUARD_TIER,
                                                           deliverable=title, done_condition=f"{title} is done", purpose="fill the goal", due=_day(10),
                                                           state=State.PROVISIONAL),
                               proposal="fill the goal", words=words)


def main(argv: list[str]) -> int:
    """Fill the notebook file named in `argv` when it is empty (see the module docstring)."""
    with DeckDatabase.open(Path(argv[0]), clock=TickingClock()) as database:
        if not read_service.list_items(database):
            build_tier_scope_sample(database)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
