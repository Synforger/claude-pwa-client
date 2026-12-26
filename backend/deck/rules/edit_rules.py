"""What a write that changes fields (not the state) may do: only fields of `EDITABLE_FIELDS` change, a tab may not take the flag
off a row that needs a human answer, nor write its answer without a quote of the operator, the first words of a request are not changed (`request_text_fixed`), a deadline is put with its `deadline_with` and moved only
on the operator's word (`rules/deadline_rules.py`), what a tab may not change by itself is left to the operator's word and a due day
stays inside every deadline (`rules/approval_line.py`), the reviewer of a row is taken off or replaced only by those `rules/submission_rules.py` names, a task or subtask under a dated row keeps a due day that fits it, and the row
after the change must still be sound; the estimate of a row is not written by hand while rows under it hold one (`rules/estimate_rollup.py`). Pure. Used by `service/item_service.py`.
"""
from __future__ import annotations

from typing import Iterable, Sequence

from backend.deck.item import EDITABLE_FIELDS, Item
from backend.deck.rules import approval_line
from backend.deck.rules.approval_line import Requester
from backend.deck.rules.estimate_rollup import hand_written_problems
from backend.deck.rules.deadline_rules import deadline_problems, parent_date_problems
from backend.deck.rules.operator_do import is_operator_do, made_do_problems
from backend.deck.rules.required_fields import item_problems
from backend.deck.rules.submission_rules import lock_problems
from backend.deck.writer import Writer

# The code of a field that is kept as it was written, by its name (the others are `field_not_editable:<name>`).
FIXED_FIELD_CODES = {"request_text": "request_text_fixed"}


def unknown_or_fixed_fields(names: Iterable[str]) -> list[str]:
    """`field_not_editable:<name>` for each name that `update_item` does not change; the first words of a request are named
    `request_text_fixed`, since they were written once when the row was made."""
    return [FIXED_FIELD_CODES.get(name, f"field_not_editable:{name}") for name in names if name not in EDITABLE_FIELDS]


def edit_problems(before: Item, after: Item, ancestors: Sequence[Item], writer: Writer, requester: Requester | None = None,
                  children: Sequence[Item] = (), *, from_outside_list: bool = False) -> list[str]:
    """The codes of everything wrong with changing `before` into `after` by `writer`. `ancestors` are the rows above it, nearest first;
    `children` are the rows under it (an estimate is the sum of theirs while they hold one). `requester` is who asked for the row (`approval_line.requester_of`, `None` when the record does not say). A row mended from
    an outside list takes the list's title and conditions as they are (they are not the tab's words to change)."""
    problems: list[str] = []
    if before.needs_human and not writer.is_human:
        if after.answer != before.answer and not writer.answers_human_row:
            problems.append("human_answer_required")
        if not after.needs_human:
            problems.append("human_only:needs_human")
    if is_operator_do(before) and not from_outside_list:
        problems += made_do_problems(after)
    if not from_outside_list:
        problems += approval_line.edit_problems(before, after, requester, writer)
    problems += lock_problems(before, after, writer, requester.tier if requester is not None else None)
    problems += hand_written_problems(before, after, children)
    problems += deadline_problems(before, after, writer)
    problems += approval_line.due_range_problems(before, after, ancestors, writer) + parent_date_problems(before, after, ancestors)
    return list(dict.fromkeys(problems + item_problems(after, ancestors[0] if ancestors else None)))
