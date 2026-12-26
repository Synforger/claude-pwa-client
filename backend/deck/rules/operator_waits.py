"""Which rows wait behind the operator: a row whose `depends` lines lead, through open rows, to one that waits for the operator (a question, a thing
for their hands, or a row they are to review). Pure. Used by `rules/marks.py` and `service/read_service.py`.
"""
from __future__ import annotations

from typing import Mapping, Sequence

from backend.deck.item import Item
from backend.deck.link import Link
from backend.deck.rules.operator_do import is_operator_request
from backend.deck.rules.submission_rules import is_review_for_operator
from backend.deck.vocabulary import CLOSED_STATES, OPERATOR, LinkKind, State


def operator_waits(items_by_id: Mapping[int, Item], links: Sequence[Link]) -> dict[int, list[int]]:
    """{row number: the numbers of the rows it waits behind that wait for the operator}, for each open row that has any."""
    needs: dict[int, list[int]] = {}
    for link in links:
        if link.kind is LinkKind.DEPENDS and link.other_id is not None:
            needs.setdefault(link.item_id, []).append(link.other_id)
    found: dict[int, list[int]] = {}
    for number in needs:
        item = items_by_id.get(number)
        if item is None or item.state in CLOSED_STATES:
            continue
        behind, seen, pending = [], {number}, list(needs[number])
        while pending:
            current = pending.pop()
            other = items_by_id.get(current)
            if current in seen or other is None or other.state in CLOSED_STATES:
                continue
            seen.add(current)
            if _waits_for_the_operator(other):
                behind.append(current)
            pending.extend(needs.get(current, []))
        if behind:
            found[number] = sorted(behind)
    return found


def _waits_for_the_operator(item: Item) -> bool:
    on_them = (item.waiting_on or "").strip().lower() == OPERATOR
    return item.state is not State.PROVISIONAL and (on_them or is_operator_request(item) or is_review_for_operator(item))
