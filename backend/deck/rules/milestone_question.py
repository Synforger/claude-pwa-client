"""The one question Deck puts to the operator on a milestone: the projects tied to it (and to the milestones under it) are all done or cancelled, so does the operator
close it? Only the operator closes a milestone, and what is still to be raised for it lives in their head, so Deck asks and does not recommend. The question is kept in the
questions table of the milestone's row (`asked_by` Deck), is open until the operator answers, and is taken back if a project opens again. Pure. Used by
`service/milestone_question_service.py`, `rules/question_rules.py` and `service/question_service.py`.
"""
from __future__ import annotations

from datetime import datetime
from typing import Mapping, Sequence

from backend.deck.item import Item
from backend.deck.link import Link
from backend.deck.question import Question
from backend.deck.rules.dates import parse_time
from backend.deck.rules.required_fields import is_blank
from backend.deck.rules.rows_under import rows_under
from backend.deck.vocabulary import CLOSED_STATES, Level, State

# Who asks: no tab, Deck itself.
ASKED_BY = "deck"
# The two ways to answer: close the milestone, or say there is more work. Answering with the first closes it (`service/question_service.py`).
DONE_CANDIDATE = "済にする"
MORE_WORK_CANDIDATE = "まだ仕事がある"
CANDIDATES = (DONE_CANDIDATE, MORE_WORK_CANDIDATE)


def question_title(milestone: Item) -> str:
    """The question as the operator reads it."""
    return f"{milestone.title}の PJ は全部済みました。まだ挙がっていない仕事はありますか。済にしますか"


def is_open_milestone_question(item: Item) -> bool:
    """Whether the milestone `item` holds a question that waits for the operator: open, and asked (candidates kept in its question fields) with no answer yet."""
    return (item.level is Level.MILESTONE and item.state not in CLOSED_STATES and item.state is not State.PROVISIONAL
            and not is_blank(item.candidates) and is_blank(item.answer))


def projects_of(milestone: Item, items: Sequence[Item], links: Sequence[Link]) -> list[Item]:
    """The projects tied to the milestone and to the milestones under it."""
    return [row for row in rows_under(milestone, items, links) if row.level is Level.PROJECT]


def all_projects_closed(milestone: Item, items: Sequence[Item], links: Sequence[Link]) -> bool:
    """Whether the milestone has at least one project and every one of them is done or cancelled."""
    projects = projects_of(milestone, items, links)
    return bool(projects) and all(project.state in CLOSED_STATES for project in projects)


def should_ask(milestone: Item, last: Question | None, items: Sequence[Item], links: Sequence[Link], state_times: Mapping[int, str]) -> bool:
    """Whether Deck puts the question on the open milestone now: its projects are all closed, no question waits, and the last one (if any) was answered before a project
    last moved (so that "there is more work" is not asked again until a project has been closed since)."""
    if milestone.state in CLOSED_STATES or milestone.state is State.PROVISIONAL or not all_projects_closed(milestone, items, links):
        return False
    if last is None:
        return True
    if is_blank(last.answer):
        return False
    answered = parse_time(last.answered_at)
    moved = _latest_move(projects_of(milestone, items, links), state_times)
    return answered is None or (moved is not None and moved > answered)


def should_take_back(milestone: Item, last: Question | None, items: Sequence[Item], links: Sequence[Link]) -> bool:
    """Whether the question that waits on the milestone no longer holds: a project it counts is open again, or none is tied any more."""
    return last is not None and is_blank(last.answer) and last.asked_by == ASKED_BY and not all_projects_closed(milestone, items, links)


def _latest_move(projects: Sequence[Item], state_times: Mapping[int, str]) -> datetime | None:
    stamps = [stamp for project in projects if (stamp := parse_time(state_times.get(project.id or 0))) is not None]
    return max(stamps, default=None)
