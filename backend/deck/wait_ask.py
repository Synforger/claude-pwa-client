"""What a write that puts a row into a wait carries beside the fields of the row: the rows to draw a `depends` line to in the same write, why there is
no row to draw one to, and whether whom it waits on is a tab named by its title (only the door knows the tabs). Given by the door to `service/item_service.py`.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class WaitAsk:
    depends: tuple[int, ...] = ()
    no_row: str | None = None
    waits_on_tab: bool = False
