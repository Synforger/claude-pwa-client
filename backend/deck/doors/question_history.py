"""The questions put on a row as the screen reads them, the newest first: what each asked, how it was asked, and its answer once there is one. Reads
only. Used by `routes/deck_operator.py` (`GET /deck/operator/items/{book}/{item}/questions`).
"""
from __future__ import annotations

from typing import Any

from backend.deck.question import Question
from backend.deck.store import question_rows
from backend.deck.store.deck_database import DeckDatabase


def read_history(database: DeckDatabase, item_id: int) -> list[Question]:
    """Every question put on the row `item_id`, the newest first; none for a row that was never asked."""
    with database.reading() as connection:
        return question_rows.history_of(connection, item_id)


def read_unanswered(database: DeckDatabase) -> list[Question]:
    """The questions that wait for an answer in the book, by the row's number: the last question of each row that has none yet."""
    with database.reading() as connection:
        return question_rows.unanswered(connection)


def question_json(question: Question) -> dict[str, Any]:
    """One question with every field, the lists as lists (the shape of `contracts/schema/http-endpoints.yaml`)."""
    return {"id": question.id, "item_id": question.item_id, "title": question.title, "since_last": question.since_last,
            "now_state": question.now_state, "outcomes": list(question.outcomes), "candidates": list(question.candidates),
            "recommendation": question.recommendation, "conclusion": question.conclusion, "question_due": question.question_due,
            "needs_human": question.needs_human, "asked_by": question.asked_by, "asked_at": question.asked_at, "answer": question.answer,
            "answered_by": question.answered_by, "answered_at": question.answered_at}
