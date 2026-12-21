"""How the question fields of a row (`recommendation`, `answer` and the rest, see `item.py`) and the questions table (`store/question_rows.py`) go with
each other: which of a row's fields hold a question, what the question row of them is, and whether a write asks a new question or goes on with the
last one. Pure. Used by `store/question_rows.py` and `store/item_rows.py`.
"""
from __future__ import annotations

from backend.deck.item import Item
from backend.deck.question import Question
from backend.deck.rules.required_fields import is_blank

# The fields of a row that hold a question, and that the row's table keeps empty (the questions table holds them).
QUESTION_FIELDS = ("recommendation", "conclusion", "candidates", "answer", "since_last", "now_state", "outcomes", "question_due")


def shown_in_row(question: Question | None) -> dict[str, object]:
    """The values of the question fields a row shows for its last question `question` (`None`: a row never asked shows them empty). A question
    that is answered shows no day it is due: the answer empties it in the row, as it always did."""
    if question is None:
        return {"recommendation": None, "conclusion": None, "candidates": (), "answer": None, "since_last": None, "now_state": None, "outcomes": (),
                "question_due": None}
    return {"recommendation": question.recommendation, "conclusion": question.conclusion, "candidates": question.candidates, "answer": question.answer,
            "since_last": question.since_last, "now_state": question.now_state, "outcomes": question.outcomes,
            "question_due": question.question_due if is_blank(question.answer) else None}


def holds_question(item: Item) -> bool:
    """Whether the row's question fields hold anything: a question is asked on it, or an answer is kept."""
    return any(not is_blank(getattr(item, name)) for name in QUESTION_FIELDS)


def question_of(item: Item, last: Question | None) -> Question:
    """The question row that stands for the question fields of `item` when they are written now (`item.updated_at` is the time of the write):
    the last question of the row with the fields written over it, or a new one when `starts_new_question`. The words of who answered and when
    stay as they were, except the time of an answer that just came."""
    base = last if last is not None and not starts_new_question(item, last) else Question(item_id=item.id or 0, asked_at=item.updated_at)
    answered_now = not is_blank(item.answer) and item.answer != base.answer
    words = {
        "title": (item.wait_condition or "").strip() or base.title or item.title,
        "since_last": item.since_last, "now_state": item.now_state, "outcomes": item.outcomes, "candidates": item.candidates,
        "recommendation": item.recommendation, "conclusion": item.conclusion, "answer": item.answer,
        "asked_by": item.counterpart_tab if base.id is None else base.asked_by,
        "answered_at": item.updated_at if answered_now else (base.answered_at if not is_blank(item.answer) else None),
    }
    if is_blank(item.answer):
        # While it waits, the row's own flag and day are the question's; once answered the row has emptied them and the question keeps what it was asked with.
        words.update(question_due=item.question_due, needs_human=item.needs_human, answered_by=None)
    return base.with_changes(**words)


def starts_new_question(item: Item, last: Question) -> bool:
    """Whether the fields of `item` ask a question after the last one was answered: the answer is empty again while the last holds one, and the row
    holds words of a question."""
    return not is_blank(last.answer) and is_blank(item.answer) and holds_question(item)
