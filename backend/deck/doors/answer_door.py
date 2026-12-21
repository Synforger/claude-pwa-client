"""The one door an answer goes in by: the answer to a question kept on a task (`service/question_service.py`), which also adds its entry
`問い: … / 答え: …` to the task's `log.md` when the task has a folder, and the answer to the question Deck puts on a milestone (`answer_milestone_question`), and the answer to a request made for the operator (the form a question had before
it moved to the task, `service/item_service.py`). Called by `routes/deck.py` (the tab that holds the question) and `routes/deck_operator.py` (the operator).
"""
from __future__ import annotations

from dataclasses import dataclass

from backend.deck.book_declaration import BookDeclaration
from backend.deck.doors import work_door
from backend.deck.refused import Refused
from backend.deck.rules.operator_do import DoSpec
from backend.deck.service import item_service, question_service, read_service
from backend.deck.service.change_result import ChangeResult
from backend.deck.store.deck_database import DeckDatabase
from backend.deck.vocabulary import Level
from backend.deck.writer import Writer


@dataclass(frozen=True, slots=True)
class Answered:
    """What an answer wrote: the change (the row and the tabs to tell) and whether the entry of the question and its answer went into the task's `log.md`."""

    change: ChangeResult
    log_written: bool = False


def answer(database: DeckDatabase, declaration: BookDeclaration, writer: Writer, item_id: int, text: str, *, operator_does: DoSpec | None = None,
           at: str | None = None) -> Answered:
    """Write `text` as the answer to the row `item_id`, and with `operator_does` make the do it describes under the task in the same write. Raises `Refused`
    (`not_found`, `operator_does_only_on_a_task`, and what the service of the row's kind refuses)."""
    found = read_service.get_item(database, item_id)
    if found is None:
        raise Refused(["not_found"])
    if found.level is not Level.TASK:
        if operator_does is not None:
            raise Refused(["operator_does_only_on_a_task"])
        if found.level is Level.MILESTONE:
            return Answered(question_service.answer_milestone_question(database, writer, item_id, text, at=at))
        return Answered(item_service.answer_item(database, writer, item_id, text, at=at))
    result = question_service.answer_question(database, writer, item_id, text, operator_does=operator_does, at=at)
    return Answered(result, work_door.note_answer(database, declaration, result.item, found.wait_condition or "", text))
