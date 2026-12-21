"""A question of the operator's kept on a task: the task waits (`waiting_on` the operator, the question in `wait_condition`), and the answer puts
it back to work. What an open question is (a task that waits on the operator, or a request made for the operator before questions moved to the
task), what asking and answering ask of the row, and the day an answer is due. Pure over the rows. Used by `service/question_service.py`,
`doors/your_turn.py`, `doors/row_conversation.py` and `rules/notices.py`.
"""
from __future__ import annotations

from datetime import datetime, timedelta
from typing import Sequence

from backend.deck.event import Event
from backend.deck.item import Item
from backend.deck.rules.dates import is_valid_date, parse_time
from backend.deck.rules.fork_keeping import FORK_KEEP_DAYS
from backend.deck.rules.milestone_question import is_open_milestone_question
from backend.deck.rules.operator_do import holds_question_words, is_operator_request
from backend.deck.rules.readable_words import unreadable_problems
from backend.deck.rules.required_fields import is_blank
from backend.deck.vocabulary import CLOSED_STATES, OPERATOR, EventKind, Level, State

# The states a task is asked under: a task that is not taken up yet, one at work, and one that waits for something that is not the operator.
ASKABLE_STATES = frozenset({State.TODO, State.DOING, State.WAITING})
# The state a task returns to when its question is answered.
STATE_AFTER_ANSWER = State.DOING


def waits_on_operator(item: Item) -> bool:
    """Whether the task `item` waits on the operator: its `waiting_on` names them."""
    return item.level is Level.TASK and (item.waiting_on or "").strip().lower() == OPERATOR


def holds_asked_question(item: Item) -> bool:
    """Whether the task `item` waits on the operator with a question put by `ask`: it holds a recommendation, candidates or a day the answer is due.
    A row that only names the operator in `waiting_on` and holds none of them waits for the operator's hand, not for an answer, and may be put back."""
    return waits_on_operator(item) and not (is_blank(item.recommendation) and is_blank(item.candidates) and is_blank(item.question_due))


def is_open_question(item: Item) -> bool:
    """Whether `item` is a question that waits for the operator now: a task that waits on them, or a request made for them that holds a recommendation or
    candidates and is not closed (the form questions had before they moved to the task, kept until its answer is in). A request made for them with none
    is a do (`rules/operator_do.py`), not a question. A milestone holds the one question Deck asks of it (`rules/milestone_question.py`)."""
    if item.level is Level.MILESTONE:
        return is_open_milestone_question(item)
    if item.state in CLOSED_STATES or item.state is State.PROVISIONAL:
        return False
    if item.level is Level.SUBTASK:
        return is_operator_request(item) and holds_question_words(item)
    return waits_on_operator(item)


def asked_due(item: Item) -> str | None:
    """The day the question of `item` is to be answered by: the day it was asked with, else the row's own due day (a request for the operator
    holds the question's day in `due`)."""
    return item.question_due if item.level is Level.TASK and not is_blank(item.question_due) else item.due


def form_problems(*, question: str | None, recommendation: str | None, conclusion: str | None, since_last: str | None, now_state: str | None,
                  outcomes: Sequence[str], candidates: Sequence[str]) -> list[str]:
    """The codes of what a question lacks of the form the operator reads it in: the four things it says (what happened since the operator last
    touched it, how things stand now, what each candidate would do, the recommendation and why: `missing_field:since_last`, `now_state`, `outcomes`,
    `recommendation`, `conclusion`), a sentence for each candidate in the same order (`outcomes_per_candidate:<sentences>/<candidates>`), and words the
    operator cannot read in the question or in any of those (`unreadable_words:<field>:<words>`, `rules/readable_words.py`)."""
    wanted = {"since_last": since_last, "now_state": now_state, "outcomes": outcomes, "recommendation": recommendation, "conclusion": conclusion}
    problems = [f"missing_field:{name}" for name, value in wanted.items() if is_blank(value)]
    kept = [part for part in outcomes if not is_blank(part)]
    if kept and candidates and len(kept) != len(candidates):
        problems.append(f"outcomes_per_candidate:{len(kept)}/{len(candidates)}")
    return problems + unreadable_problems({"question": question, "since_last": since_last, "now_state": now_state, "outcomes": outcomes,
                                           "recommendation": recommendation, "conclusion": conclusion})


def ask_problems(task: Item, *, question: str, recommendation: str, candidates: Sequence[str], due: str | None, conclusion: str | None,
                 since_last: str | None, now_state: str | None, outcomes: Sequence[str], rewrite: bool = False) -> list[str]:
    """The codes of everything that stops `task` from being asked a question: it is not a task that can wait (`ask_under_not_task`,
    `not_askable:<state>`), it already waits on the operator (`already_asking`) or on someone else (`already_waiting:<whom>`), or the question
    lacks what one holds (`missing_field:<name>`, `invalid_date:question_due`) or is not in the form the operator reads (`form_problems`). A question
    that is written again (`rewrite`) is one the task asks now (`not_asking` when it asks none), and is judged by the same form."""
    if task.level is not Level.TASK:
        return ["ask_under_not_task"]
    if rewrite:
        if not waits_on_operator(task) or task.state in CLOSED_STATES:
            return ["not_asking"]
    else:
        if waits_on_operator(task):
            return ["already_asking"]
        if task.state not in ASKABLE_STATES:
            return [f"not_askable:{task.state.value}"]
        if not is_blank(task.waiting_on):
            return [f"already_waiting:{task.waiting_on}"]
    wanted = {"question": question, "candidates": candidates, "due": due}
    problems = [f"missing_field:{name}" for name, value in wanted.items() if is_blank(value)]
    problems += form_problems(question=question, recommendation=recommendation, conclusion=conclusion, since_last=since_last, now_state=now_state,
                              outcomes=outcomes, candidates=candidates)
    return problems + (["invalid_date:question_due"] if not is_blank(due) and not is_valid_date(due) else [])


def answer_problems(task: Item, *, answers_human_row: bool) -> list[str]:
    """The codes of everything that stops the question of `task` from being answered: it asks nothing now (`not_asking`), or only a human may
    answer it and the write is neither the operator's own nor one that quotes them (`human_answer_required`)."""
    if not waits_on_operator(task) or task.state in CLOSED_STATES:
        return ["not_asking"]
    return [] if answers_human_row or not task.needs_human else ["human_answer_required"]


def answered_at(events: Sequence[Event]) -> datetime | None:
    """When the question of a task was last answered (the last line of its record that wrote an answer); None when none was."""
    stamps = [parse_time(event.at) for event in events
              if event.kind is EventKind.ANSWERED and (event.payload.get("answer") or {}).get("to")]
    found = [stamp for stamp in stamps if stamp is not None]
    return max(found) if found else None


def answer_is_shown(item: Item, events: Sequence[Event], now: datetime) -> bool:
    """Whether a task whose question was answered is in the answered group of your turn at `now`: it holds an answer, waits on the operator for
    nothing now, and the answer is less than `FORK_KEEP_DAYS` old (the same days a request answered stays)."""
    if item.level is not Level.TASK or is_blank(item.answer) or waits_on_operator(item):
        return False
    stamp = answered_at(events)
    return stamp is not None and now - stamp < timedelta(days=FORK_KEEP_DAYS)
