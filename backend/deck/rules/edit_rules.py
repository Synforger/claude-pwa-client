"""What a write that changes fields (not the state) may do: only fields of `EDITABLE_FIELDS` change, a tab may not write the
answer of, or take the flag off, a row that needs a human answer, the first words of a request are not changed (`request_text_fixed`), a deadline is put with its `deadline_with` and moved only
by a human (`rules/deadline_rules.py`), a task or subtask under a dated row keeps a due day that fits it, and the row after the change must still be sound. Pure. Used by `service/item_service.py`.
"""
from __future__ import annotations

from typing import Iterable, Sequence

from backend.deck.item import EDITABLE_FIELDS, Item
from backend.deck.rules.deadline_rules import deadline_problems, parent_date_problems
from backend.deck.rules.required_fields import item_problems
from backend.deck.writer import Writer

# The code of a field that is kept as it was written, by its name (the others are `field_not_editable:<name>`).
FIXED_FIELD_CODES = {"request_text": "request_text_fixed"}


def unknown_or_fixed_fields(names: Iterable[str]) -> list[str]:
    """`field_not_editable:<name>` for each name that `update_item` does not change; the first words of a request are named
    `request_text_fixed`, since they were written once when the row was made."""
    return [FIXED_FIELD_CODES.get(name, f"field_not_editable:{name}") for name in names if name not in EDITABLE_FIELDS]


def edit_problems(before: Item, after: Item, ancestors: Sequence[Item], writer: Writer) -> list[str]:
    """The codes of everything wrong with changing `before` into `after` by `writer`. `ancestors` are the rows above it, nearest first."""
    problems: list[str] = []
    if before.needs_human and not writer.is_human:
        if after.answer != before.answer and not writer.answers_for_human:
            problems.append("human_answer_required")
        if not after.needs_human:
            problems.append("human_only:needs_human")
    return problems + deadline_problems(before, after, writer) + parent_date_problems(before, after, ancestors) + item_problems(after, ancestors[0] if ancestors else None)
