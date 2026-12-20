"""What a question kept on a task is: who waits on the operator, what asking and answering ask of the row, and the day an answered question stays on
the answered group of your turn. Pure over rows, so no book is made."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from backend.deck.event import Event
from backend.deck.rules.question_rules import answer_is_shown, answer_problems, ask_problems, asked_due, is_open_question, waits_on_operator
from backend.deck.vocabulary import EventKind, State, WriterKind
from backend.tests.deck.builders import subtask, task

NOW = datetime(2026, 12, 20, 12, 0, tzinfo=timezone.utc)
ASKED = dict(question="Which?", recommendation="A", candidates=("A", "B"), due="2099-12-01")


def _answered_line(at: datetime, to: str | None = "A") -> Event:
    return Event(1, 1, at.isoformat(), WriterKind.HUMAN, "operator", EventKind.ANSWERED, {"answer": {"from": None, "to": to}})


def test_a_task_waits_on_the_operator_when_its_waiting_on_names_them_whatever_the_case_or_spaces() -> None:
    assert waits_on_operator(task(state=State.WAITING, waiting_on=" Operator "))
    assert not waits_on_operator(task(state=State.WAITING, waiting_on="the client"))
    assert not waits_on_operator(subtask(waiting_on="operator"))


def test_an_open_question_is_a_task_that_waits_on_the_operator_or_a_request_made_for_them_and_nothing_closed_or_provisional() -> None:
    assert is_open_question(task(state=State.WAITING, waiting_on="operator"))
    assert is_open_question(subtask(assignee="operator", state=State.TODO))
    assert not is_open_question(task(state=State.DONE, waiting_on="operator"))
    assert not is_open_question(subtask(assignee="operator", state=State.PROVISIONAL))
    assert not is_open_question(subtask(assignee="operator", state=State.CANCELLED))
    assert not is_open_question(task(state=State.DOING))


def test_the_day_a_question_is_due_is_its_own_for_a_task_and_the_rows_for_a_request() -> None:
    assert asked_due(task(due="2099-01-01", question_due="2099-02-02")) == "2099-02-02"
    assert asked_due(task(due="2099-01-01")) == "2099-01-01"
    assert asked_due(subtask(due="2099-03-03", question_due="2099-02-02")) == "2099-03-03"


def test_a_question_asks_only_a_task_that_waits_on_nobody_and_holds_all_it_must() -> None:
    assert ask_problems(task(state=State.DOING), **ASKED) == []
    assert ask_problems(subtask(), **ASKED) == ["ask_under_not_task"]
    assert ask_problems(task(state=State.WAITING, waiting_on="operator"), **ASKED) == ["already_asking"]
    assert ask_problems(task(state=State.WAITING, waiting_on="CI"), **ASKED) == ["already_waiting:CI"]
    assert ask_problems(task(state=State.DONE), **ASKED) == ["not_askable:done"]
    assert ask_problems(task(state=State.SOMEDAY), **ASKED) == ["not_askable:someday"]
    assert ask_problems(task(), **{**ASKED, "candidates": (), "due": " "}) == ["missing_field:candidates", "missing_field:due"]
    assert ask_problems(task(), **{**ASKED, "due": "20991201"}) == ["invalid_date:question_due"]


def test_a_question_that_only_a_human_answers_wants_the_operator_or_a_quote_of_them() -> None:
    asking = task(state=State.WAITING, waiting_on="operator", needs_human=True)
    assert answer_problems(asking, answers_human_row=False) == ["human_answer_required"]
    assert answer_problems(asking, answers_human_row=True) == []
    assert answer_problems(task(state=State.WAITING, waiting_on="operator"), answers_human_row=False) == []
    assert answer_problems(task(state=State.DOING), answers_human_row=True) == ["not_asking"]


@pytest.mark.parametrize(("age_days", "shown"), [(0, True), (6, True), (7, False), (30, False)])
def test_an_answered_task_stays_among_the_answered_as_long_as_an_answered_request_does(age_days: int, shown: bool) -> None:
    item = task(answer="A")
    assert answer_is_shown(item, [_answered_line(NOW - timedelta(days=age_days))], NOW) is shown


def test_an_answer_that_was_emptied_by_a_new_question_or_a_task_that_waits_again_is_not_shown() -> None:
    line = _answered_line(NOW)
    assert not answer_is_shown(task(answer=None), [line], NOW)
    assert not answer_is_shown(task(answer="A", state=State.WAITING, waiting_on="operator"), [line], NOW)
    assert not answer_is_shown(task(answer="A"), [_answered_line(NOW, to=None)], NOW)
    assert not answer_is_shown(task(answer="A"), [], NOW)
