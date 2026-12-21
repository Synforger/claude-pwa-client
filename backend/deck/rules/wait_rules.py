"""The day a waiting row is looked at next (`next_check`). A project, a task and a request that enters `waiting`, or is given whom it waits on, says on which day it is
looked at again: a wait with no day is a row nobody comes back to. The question of a task that waits on the operator is asked with its own day (`question_due`) and a request
the operator is to do holds its due day, so neither is asked. Pure. Used by `rules/why_end_rules.py` (what a tab's write is refused for), `service/follow_service.py` (the rows that
wait with no day now), `service/follow_check_service.py` (the days that have passed) and `rules/marks.py` (the mark of a day that has passed).
"""
from __future__ import annotations

from datetime import date

from backend.deck.item import Item
from backend.deck.rules.dates import parse_date
from backend.deck.rules.operator_do import is_operator_do
from backend.deck.rules.question_rules import holds_asked_question
from backend.deck.rules.required_fields import is_blank
from backend.deck.vocabulary import Level, State

# The levels whose wait has a day to come back on.
WAIT_LEVELS = frozenset({Level.PROJECT, Level.TASK, Level.SUBTASK})


def is_asked_a_day(item: Item) -> bool:
    """Whether a wait of `item` is one that needs a next check: a row of a level that waits, that is no standing row, no request for the operator to do and no question put to the
    operator (that has its own day)."""
    return (item.level in WAIT_LEVELS and item.permanent_key is None and not is_operator_do(item)
            and not holds_asked_question(item) and is_blank(item.question_due))


def enters_wait(before: Item | None, after: Item) -> bool:
    """Whether the write that makes `after` out of `before` (`None` for a row that is made) puts the row into a wait: it enters `waiting`, or it is given whom it waits on."""
    if after.state is State.WAITING and (before is None or before.state is not State.WAITING):
        return True
    return not is_blank(after.waiting_on) and (before is None or before.waiting_on != after.waiting_on)


def wait_problems(before: Item | None, after: Item) -> list[str]:
    """`missing_field:next_check` for a write that puts a row into a wait with no day to look at it again."""
    if is_asked_a_day(after) and enters_wait(before, after) and is_blank(after.next_check):
        return ["missing_field:next_check"]
    return []


def standing_wait_problems(item: Item) -> list[str]:
    """`missing_field:next_check` for a row that waits now and has no day (it stands under the rules as a row that was made before them)."""
    waits = item.state is State.WAITING or not is_blank(item.waiting_on)
    return ["missing_field:next_check"] if waits and is_asked_a_day(item) and is_blank(item.next_check) else []


def next_check_has_passed(item: Item, today: date) -> bool:
    """Whether a waiting row has a next-check day that is before `today`."""
    day = parse_date(item.next_check)
    return item.state is State.WAITING and day is not None and day < today
