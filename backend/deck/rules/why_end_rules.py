"""What a write may not leave unsaid about why a row is made and when it is done, and what a row that stands now still lacks of it. Three questions, all pure:
`write_problems` (a row made, or fields of it changed: the purpose says again what the row says, the done condition names no place and no receiver, a
project has no origin or, in a book of a company, no one it is for, a row is put into a wait with no day to look at it again), `done_problems` (a task done with a proof that names no place) and `standing_problems` (every one of those a row
that was made before them still holds, listed to its holder as off the rules and never refused, since nothing of it was written now). A row is judged only for the
fields it is writing: a row made before these rules is mended when its holder writes the field, not stopped when it writes another. The refusals are for the writes of a tab, which
would fill what it does not know with words; the callers do not ask them of the operator's own writes (a person on the screen). Used by `service/item_insert.py`,
`service/item_service.py` and `service/follow_service.py`.
"""
from __future__ import annotations

from backend.deck.item import Item
from backend.deck.rules.evidence_place import names_a_place
from backend.deck.rules.formal_done_condition import is_formal
from backend.deck.rules.required_fields import is_blank
from backend.deck.rules.restated_purpose import restated_by
from backend.deck.rules.wait_rules import standing_wait_problems, wait_problems
from backend.deck.vocabulary import Level, State

# The fields a purpose is compared with, so that a change of one of them judges the purpose again.
PURPOSE_COMPARED = ("purpose", "title", "deliverable", "done_condition")
# The levels whose done condition must name what is put where and who receives it.
END_LEVELS = frozenset({Level.PROJECT, Level.TASK, Level.SUBTASK})


def write_problems(before: Item | None, after: Item, *, company_book: bool) -> list[str]:
    """The codes of what the write that makes `after` (`before` is `None`) or changes `before` into it leaves unsaid: `purpose_restates:<fields>`,
    `done_condition_formal`, `missing_field:origin` and `missing_field:for_whom` (the last only of a project made, or whose field is emptied, in a book of a company). Only
    the fields that change are judged. A standing row, a cancelled one and a milestone or a goal are not."""
    if after.permanent_key is not None or after.state is State.CANCELLED:
        return []

    def changed(*names: str) -> bool:
        return before is None or any(getattr(before, name) != getattr(after, name) for name in names)

    problems: list[str] = []
    if after.level is Level.PROJECT:
        if changed(*PURPOSE_COMPARED):
            problems += _restating_problems(after)
        if changed("origin") and is_blank(after.origin):
            problems.append("missing_field:origin")
        if company_book and changed("for_whom") and is_blank(after.for_whom):
            problems.append("missing_field:for_whom")
    if after.level in END_LEVELS and changed("done_condition") and is_formal(after.done_condition):
        problems.append("done_condition_formal")
    return problems + wait_problems(before, after)


def done_problems(after: Item, evidence: str | None) -> list[str]:
    """`evidence_without_place` for a task that is done with a proof (`evidence`, the one written with the move) that names no URL, path, commit or pull request. A request, a do and
    every other level are not asked."""
    if after.level is not Level.TASK or after.permanent_key is not None or evidence is None or names_a_place(evidence):
        return []
    return ["evidence_without_place"]


def standing_problems(item: Item, *, company_book: bool) -> list[str]:
    """The codes of what `item`, as it stands, would be refused for if it were written now (`write_problems` of a row that is made): what its holder is to mend."""
    return [*write_problems(None, item, company_book=company_book), *standing_wait_problems(item)]


def _restating_problems(item: Item) -> list[str]:
    if is_blank(item.purpose):
        return []
    said = restated_by(item)
    return [f"purpose_restates:{','.join(said)}"] if said else []
