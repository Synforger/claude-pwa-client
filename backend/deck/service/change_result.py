"""What a write gives back: the row as it is now, whether this write made it, and the tabs to tell (the mouth that took the write sends the words).
Returned by `service/item_service.py`.
"""
from __future__ import annotations

from dataclasses import dataclass

from backend.deck.item import Item
from backend.deck.notice import Notice


@dataclass(frozen=True, slots=True)
class ChangeResult:
    item: Item
    notices: tuple[Notice, ...] = ()
    created: bool = False
