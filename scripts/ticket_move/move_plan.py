"""One ticket's move, as the plan states it before anything is written, and what came of it after. Plain values; `ticket_mover.py`
makes them and `plan_table.py` shows them.
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

CREATE = "create"
#: The row of the ticket is there already (an earlier run made it): only the ticket is left to close
ATTACH = "attach"
SKIP = "skip"
MOVED = "moved"
FAILED = "failed"


@dataclass(frozen=True, slots=True)
class MovePlan:
    """What is to be done with one open ticket. `action` is `create`, `attach` or `skip`; a skip says why in `reason`, and a ticket
    skipped stays open. `row` is the number of the row that is there already (`attach`)."""

    ticket: str
    status: str
    title: str
    action: str
    owner_tab: str = ""
    tier_id: str = ""
    book: str = ""
    kind: str = ""
    row: int | None = None
    fields: Mapping[str, Any] = field(default_factory=dict)
    reason: str = ""


@dataclass(frozen=True, slots=True)
class MoveOutcome:
    """What `--apply` did with one plan: `moved` (row `book#row`, ticket closed), `failed` (`reason`, ticket still open) or `skipped`."""

    ticket: str
    result: str
    book: str = ""
    row: int | None = None
    reason: str = ""
