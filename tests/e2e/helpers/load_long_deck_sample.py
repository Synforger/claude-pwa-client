"""Fills the notebook of the test backend with rows whose words are as long as the screens ever meet them, for the scenario that no screen
of Deck lets its content out of its frame (`scenarios/_golden/deck-no-overflow.spec.js`, through `helpers/deck-sample.js`).

    python load_long_deck_sample.py <notebook file>

Every name here is made up. A title runs to 60 characters (once with no break a line could take), a tier is four names of 20 characters,
a label, a reason, a condition and a candidate are as long. Rows of every kind a screen draws are in it: a goal over two projects, tasks in
each state, a subtask that waits for the operator with its candidates, an answered one, two things for the operator to do, a row they asked for that is done, a proposal of a tab (a row put forward and a
change put forward), changes of a tab the operator has not seen, a task with a day and a deadline, and the events of a calendar around
today. A notebook that already has rows is left as it is.
"""
from __future__ import annotations

import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from backend.deck.item import Item  # noqa: E402
from backend.deck.proposal import ProposalWords  # noqa: E402
from backend.deck.sample.row_maker import row_maker  # noqa: E402
from backend.deck.sample.ticking_clock import TickingClock  # noqa: E402
from backend.deck.service import calendar_service, item_service, label_service, link_service, proposal_service, read_service  # noqa: E402
from backend.deck.store.deck_database import DeckDatabase  # noqa: E402
from backend.deck.vocabulary import OPERATOR, Level, LinkKind, State, WriterKind  # noqa: E402
from backend.deck.writer import Writer  # noqa: E402

TITLE_LENGTH = 60
TIER_NAME_LENGTH = 20
LONG_TEXT_LENGTH = 90

# Four names of 20 characters, the outermost first, the way a company, a department, a project and a stage are named.
TIER_SEEDS = ("架空会社", "試験部門", "仮のプロジェクト", "長い段")
LONG_TITLE = ("折り返して読めるはずの長い題名" * 5)[:TITLE_LENGTH]
CHANGED_TITLE = ("書き換えて提案する長い題名" * 5)[:TITLE_LENGTH]
RENAMED_TITLE = ("あとから書き換えた長い題名" * 5)[:TITLE_LENGTH]
UNBROKEN_TITLE = ("UnbrokenTitleOfSixtyCharactersWithNoSpaceAnywhereInIt" * 2)[:TITLE_LENGTH]
REWORDED_TEXT = ("あとから書き換えた長い完了条件です。" * 6)[:LONG_TEXT_LENGTH]
LONG_TEXT = ("枠の中で折り返して読めるはずの長い文です。" * 5)[:LONG_TEXT_LENGTH]
# A purpose of its own: a purpose that repeats the deliverable or the condition is refused (`purpose_restates`).
LONG_PURPOSE = ("幅を試す。" * 30)[:LONG_TEXT_LENGTH]
UNBROKEN_LABEL = "label-with-no-break-" + "x" * 20
LONG_LABEL = ("長いラベル" * 6)[:30]


def _tier_id() -> str:
    names = [(seed * TIER_NAME_LENGTH)[:TIER_NAME_LENGTH] for seed in TIER_SEEDS]
    return "agent_x:" + "/".join(f"tiers/{name}" for name in names)


TIER = _tier_id()
TAB = Writer(WriterKind.TAB, "tab-long", tier=TIER)
TAB_WITH_DEADLINE = TAB.with_operator_said("put the deadline on this task")  # a tab may set a deadline only on the operator's word
OPERATOR_WRITER = Writer(WriterKind.HUMAN, "operator")


def _day(offset: int) -> str:
    return (date.today() + timedelta(days=offset)).isoformat()


def build_long_sample(database: DeckDatabase) -> None:
    """Fill an empty file with the long rows (see the module docstring)."""
    make = row_maker(database)
    goal = make(OPERATOR_WRITER, level=Level.GOAL, title=LONG_TITLE, owner=OPERATOR, deadline=_day(20), deadline_with=LONG_TEXT, due=_day(18),
                done_condition=LONG_TEXT)
    project = make(OPERATOR_WRITER, level=Level.PROJECT, origin="https://example.test/talk", parent_id=goal, title=UNBROKEN_TITLE, owner=TIER, deliverable=LONG_TEXT,
                   done_condition=LONG_TEXT, purpose=LONG_PURPOSE, start_planned=_day(-2), due=_day(9))
    other = make(OPERATOR_WRITER, level=Level.PROJECT, origin="https://example.test/talk", parent_id=goal, title=LONG_TITLE, owner=TIER, deliverable=LONG_TEXT, done_condition=LONG_TEXT,
                 purpose=LONG_PURPOSE, due=_day(12))
    todo = make(TAB_WITH_DEADLINE, level=Level.TASK, parent_id=project, title=LONG_TITLE, assignee=TIER, done_condition=LONG_TEXT, due=_day(0),
                deadline=_day(3), deadline_with=LONG_TEXT, estimate_hours=6.0, estimate_head_pct=3.0, estimate_children_pct=8.0)
    unbroken = make(TAB, level=Level.TASK, parent_id=project, title=UNBROKEN_TITLE, assignee=TIER, done_condition=LONG_TEXT, due=_day(1))
    blocked = make(TAB_WITH_DEADLINE, level=Level.TASK, parent_id=project, title=LONG_TITLE, assignee=TIER, done_condition=LONG_TEXT, due=_day(2),
                   deadline=_day(4), deadline_with="the operator")
    link_service.add_link(database, TAB, blocked, LinkKind.DEPENDS, todo)
    waiting = make(TAB, level=Level.TASK, parent_id=project, title=LONG_TITLE, assignee=TIER, done_condition=LONG_TEXT, due=_day(3),
                   waiting_on=LONG_TEXT, next_check=_day(5))
    item_service.move_state(database, TAB, waiting, State.WAITING)
    item_service.update_item(database, TAB, waiting, {"wait_condition": LONG_TEXT})
    doing = make(TAB, level=Level.TASK, parent_id=other, title=LONG_TITLE, assignee=TIER, done_condition=LONG_TEXT, due=_day(4),
                 estimate_hours=2.0, estimate_head_pct=1.0, estimate_children_pct=1.0)
    item_service.start_item(database, TAB, doing, "session-long")
    done = make(TAB, level=Level.TASK, parent_id=other, title=LONG_TITLE, assignee=TIER, done_condition=LONG_TEXT, due=_day(-1),
                estimate_hours=2.0, estimate_head_pct=1.0, estimate_children_pct=1.0)
    item_service.start_item(database, TAB, done, "session-done")
    item_service.record_actual(database, TAB, done, head_pct=1.0, children_pct=1.0, hours=2.0)
    item_service.move_state(database, TAB, done, State.DONE, evidence=f"{LONG_TEXT} https://example.test/proof")
    cancelled = make(TAB, level=Level.TASK, parent_id=other, title=LONG_TITLE, assignee=TIER, done_condition=LONG_TEXT, due=_day(5))
    item_service.move_state(database, OPERATOR_WRITER, cancelled, State.CANCELLED, reason=LONG_TEXT)
    make(TAB, level=Level.TASK, parent_id=other, title=UNBROKEN_TITLE, assignee=TIER, done_condition=LONG_TEXT, state=State.PROVISIONAL)  # a tab puts forward only a row that could be confirmed
    someday = make(TAB, level=Level.TASK, parent_id=other, title=LONG_TITLE, assignee=TIER, done_condition=LONG_TEXT, state=State.PROVISIONAL)
    item_service.move_state(database, OPERATOR_WRITER, someday, State.SOMEDAY)
    for name in (LONG_LABEL, UNBROKEN_LABEL, "ラベル"):
        label_service.add_to_list(database, OPERATOR_WRITER, name, "a label of the long notebook")
        label_service.add_label(database, TAB, todo, name)
    label_service.add_label(database, TAB, unbroken, UNBROKEN_LABEL)
    for title, due in ((LONG_TITLE, 0), (UNBROKEN_TITLE, 1)):
        make(TAB, level=Level.SUBTASK, parent_id=todo, title=title, assignee=TIER, done_condition=LONG_TEXT, due=_day(due))
    for title, due in ((LONG_TITLE, 0), (UNBROKEN_TITLE, 2)):
        make(TAB, level=Level.SUBTASK, parent_id=todo, title=title, assignee=OPERATOR, counterpart_tab="tab-long", needs_human=True,
             due=_day(due), conclusion=LONG_TEXT, recommendation=LONG_TEXT, done_condition=LONG_TEXT,
             candidates=(LONG_TEXT, UNBROKEN_TITLE, "short"))
    answered = make(TAB, level=Level.SUBTASK, parent_id=todo, title=LONG_TITLE, assignee=OPERATOR, counterpart_tab="tab-long",
                    due=_day(-1), recommendation=LONG_TEXT, candidates=(LONG_TEXT, "short"), done_condition=LONG_TEXT)
    item_service.answer_item(database, OPERATOR_WRITER, answered, LONG_TEXT)
    for title, due in ((LONG_TITLE, 1), (UNBROKEN_TITLE, 3)):
        make(TAB, level=Level.SUBTASK, parent_id=todo, title=title, assignee=OPERATOR, counterpart_tab="tab-long", needs_human=title == UNBROKEN_TITLE,
             due=_day(due), done_condition=LONG_TEXT)
    asked_for = make(TAB, level=Level.TASK, parent_id=other, title=LONG_TITLE, assignee=TIER, done_condition=LONG_TEXT, due=_day(-1), request_text=LONG_TEXT,
                     estimate_hours=2.0, estimate_head_pct=1.0, estimate_children_pct=1.0)
    item_service.start_item(database, TAB, asked_for, "session-asked")
    item_service.record_actual(database, TAB, asked_for, head_pct=1.0, children_pct=1.0, hours=2.0)
    item_service.move_state(database, TAB, asked_for, State.DONE, evidence=f"{LONG_TEXT} https://example.test/proof")
    # A tab rewrites the words of tasks it made itself: the operator is told of each, as a change to look at.
    for item_id, changes in ((unbroken, {"title": RENAMED_TITLE, "done_condition": REWORDED_TEXT}), (waiting, {"done_condition": REWORDED_TEXT}),
                             (doing, {"title": RENAMED_TITLE})):
        item_service.update_item(database, TAB, item_id, changes)
    # a bundle that is not there yet comes with the three texts (what it does, why, the conversation it came out of); each is as long as they run
    words = ProposalWords(reason=LONG_TEXT, summary=LONG_TEXT, context=(LONG_TEXT + "\n") * 3)
    proposal_service.propose_change(database, TAB, todo, {"title": UNBROKEN_TITLE, "done_condition": LONG_TEXT}, words=words)
    proposal_service.propose_change(database, TAB, blocked, {"title": CHANGED_TITLE})
    _add_events(database)


def _add_events(database: DeckDatabase) -> None:
    """Events of the calendar around today: a long title in a timed slot, over a whole day, and across several days."""
    now = datetime.now(timezone.utc).astimezone().replace(minute=0, second=0, microsecond=0)
    for title, start_hours, length_hours in ((LONG_TITLE, 1, 2), (UNBROKEN_TITLE, 3, 1), (LONG_TEXT, 24, 3)):
        start = now + timedelta(hours=start_hours)
        calendar_service.add_deck_entry(database, title=title, starts_at=start.isoformat(), ends_at=(start + timedelta(hours=length_hours)).isoformat())
    first = date.today()
    calendar_service.add_deck_entry(database, title=LONG_TITLE, starts_at=first.isoformat(), ends_at=(first + timedelta(days=3)).isoformat(),
                                    all_day=True)


def main(argv: list[str]) -> int:
    """Fill the notebook file named in `argv` when it is empty (see the module docstring)."""
    with DeckDatabase.open(Path(argv[0]), clock=TickingClock()) as database:
        if not read_service.list_items(database):
            build_long_sample(database)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
