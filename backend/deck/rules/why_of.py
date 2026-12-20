"""The why of a row as it is shown: its origin, its purpose and who it is for. A task and a request that write none show the ones of the row above (the nearest row above
that holds one), and say so (`from_above`); a book of the operator's own shows the operator for a project that names no one (`for_whom_is_operator`), while a book of a
company shows nothing there (the field is asked of a project made now). Pure. Used by `doors/row_view.py`.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

from backend.deck.item import Item
from backend.deck.rules.required_fields import is_blank

SHOWN_FIELDS = ("origin", "purpose", "for_whom")


@dataclass(frozen=True, slots=True)
class Why:
    """What a row answers to "why is it made": `origin`, `purpose` and `for_whom` as shown, `from_above` the names of those taken from a row above, and `for_whom_is_operator`
    when `for_whom` is empty only because the book is the operator's own (the screen says the operator there)."""

    origin: str | None
    purpose: str | None
    for_whom: str | None
    from_above: tuple[str, ...]
    for_whom_is_operator: bool


def why_of(item: Item, above: Sequence[Item], *, company_book: bool) -> Why:
    """The why of `item`, `above` being the rows above it, the nearest first."""
    shown: dict[str, str | None] = {}
    taken: list[str] = []
    for name in SHOWN_FIELDS:
        own = getattr(item, name)
        if not is_blank(own):
            shown[name] = own
            continue
        found = next((getattr(row, name) for row in above if not is_blank(getattr(row, name))), None)
        shown[name] = found
        if found is not None:
            taken.append(name)
    return Why(shown["origin"], shown["purpose"], shown["for_whom"], tuple(taken), shown["for_whom"] is None and not company_book)
