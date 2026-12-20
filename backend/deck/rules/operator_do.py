"""A thing the operator does with their own hands (a "do"): a request assigned to the operator that holds no recommendation. It is not a question: nothing is asked,
so it is not answered and does not fall away with an answer; it stays on the operator's turn until the operator presses "did it", Deck's own look at the machine
(`done_check`) holds, or the tab that made it closes it on the operator's words. A request assigned to the operator that does hold a recommendation is the old
form of a question and stays one (`rules/question_rules.py`). Pure over the rows. Used by `rules/question_rules.py`, `rules/state_moves.py`,
`service/item_insert.py`, `service/question_service.py` and `doors/your_turn.py`.
"""
from __future__ import annotations

from dataclasses import dataclass

from backend.deck.item import Item
from backend.deck.rules.required_fields import is_blank
from backend.deck.vocabulary import CLOSED_STATES, OPERATOR, Level, State

# The note a tab is told when the operator closes a do with no sentence of their own.
DID_NOTE = "やった"


@dataclass(frozen=True, slots=True)
class DoSpec:
    """The do an answer makes under its task (`tabs deck answer --operator-does`): what the operator does, the day by, what makes it done, and the
    machine's own way to see it is done (`done_check`), if there is one."""

    title: str
    due: str | None
    done_condition: str | None
    check: str | None = None


def is_operator_request(item: Item) -> bool:
    """Whether `item` is a request assigned to the operator, of either form."""
    return item.level is Level.SUBTASK and item.assignee == OPERATOR


def holds_question_words(item: Item) -> bool:
    """Whether a request holds a recommendation or candidates: the words that make it a question."""
    return not (is_blank(item.recommendation) and is_blank(item.candidates))


def is_operator_do(item: Item) -> bool:
    """Whether `item` is a do (open or closed): a request assigned to the operator that holds no recommendation and no candidates."""
    return is_operator_request(item) and not holds_question_words(item)


def is_open_do(item: Item) -> bool:
    """Whether `item` is a do that waits for the operator's hand now: not closed and not still a proposal."""
    return is_operator_do(item) and item.state not in CLOSED_STATES and item.state is not State.PROVISIONAL


def made_do_problems(item: Item) -> list[str]:
    """`operator_request_is_a_do` for a request made for the operator that carries a recommendation or candidates: what the operator does is made without
    them, and a decision to put to them is asked with `tabs deck ask`."""
    return ["operator_request_is_a_do"] if is_operator_request(item) and holds_question_words(item) else []


def do_row(task: Item, spec: DoSpec, counterpart_tab: str) -> Item:
    """The do `spec` describes, as a new request under `task`: assigned to the operator, to do, with the tab that made it as its counterpart."""
    return Item(level=Level.SUBTASK, parent_id=task.id, title=spec.title.strip(), assignee=OPERATOR, state=State.TODO, due=spec.due,
                done_condition=spec.done_condition, done_check=spec.check, counterpart_tab=counterpart_tab)
