"""What the operator's confirming would be refused for, said before it is asked: one function, `confirm_problems`, that answers "if this row were confirmed now,
or this change written over it, what would the rules refuse it for?". Pure: it takes the row, the parent it will sit under and the changes, and answers with codes.
The three places that ask it are the same: a tab that puts a row or a change forward (`service/item_insert.py`, `service/item_service.py`,
`service/proposal_service.py`), the decision of the operator that writes it (`service/proposal_service.py`, `service/item_service.py`) and the pass of the
deploy that sets every row of a book against the rules as they are now (`service/follow_service.py`). The rules it leans on are the row's and its parent's own:
`item_problems` (the fields its level holds, its dates, its place) judged in the state the row is confirmed into, the parent a row is moved to
(`given_parent_problems`), and a parent that is closed. What depends on other rows (a dependency, the approval line) the decision still judges.
"""
from __future__ import annotations

from typing import Any, Mapping, Sequence

from backend.deck.item import Item
from backend.deck.rules.required_fields import given_parent_problems, item_problems
from backend.deck.vocabulary import CLOSED_STATES, Level, State

# The state a provisional row is confirmed into.
CONFIRMED_STATE = State.TODO
# The levels that may not be cancelled while an open row stands below them (a standing row is judged by `state_moves`).
CLOSED_WITH_ROWS_BELOW = frozenset({Level.PROJECT, Level.TASK})


def confirm_problems(item: Item, parent: Item | None, *, changes: Mapping[str, Any] | None = None, parent_changed: bool = False) -> list[str]:
    """The codes of what the rules would refuse if `item` were confirmed now (a provisional row, judged as the row in `todo`) or if `changes` were written over it
    (judged in the state it is in), sitting under `parent`. `parent_changed` says `parent` is the new parent the changes move the row to: it is then judged as the
    parent of a row that is moved (`given_parent_problems`: a task goes under a project). A parent that is closed is refused to a row that is
    confirmed under it and to a row that is moved under it. Empty when the row would pass."""
    state = CONFIRMED_STATE if item.state is State.PROVISIONAL else item.state
    after = item.with_changes(**{**(changes or {}), "state": state})
    problems = item_problems(after, parent)
    if parent_changed:
        problems += given_parent_problems(after, parent)
    if parent is not None and parent.state in CLOSED_STATES and (parent_changed or item.state is State.PROVISIONAL):
        problems.append(f"parent_closed:{parent.id}")
    return list(dict.fromkeys(problems))


def open_below_problems(item: Item, open_below: Sequence[Item]) -> list[str]:
    """The codes that name each open row left under `item` when it is closed, done or cancelled (`open_row_below:<number>`): a project or a task is not closed over
    rows that stay open, which would be left under a row that is gone (a request that stays open under a task that is done is the case that made this rule). Empty for the other levels, for a standing row (`permanent_cannot_close` says it) and when
    nothing open is below."""
    if item.level not in CLOSED_WITH_ROWS_BELOW or item.permanent_key is not None:
        return []
    return [f"open_row_below:{row.id}" for row in open_below]
