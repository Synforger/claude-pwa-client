"""A proposal as a value: one bundle a tab puts forward for the operator to decide, and what it holds. Used by `store/proposal_rows.py`,
`service/proposal_service.py` and `doors/proposal_view.py`.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any


class EntryKind(StrEnum):
    """What an entry of a proposal is: a row put forward as provisional, or a change to a row that is there."""

    ADD = "add"
    CHANGE = "change"


@dataclass(frozen=True, slots=True)
class Proposal:
    """`tab` is the tab that put it forward (and whose conversation the operator goes to), `name` the bundle's name (the day when the
    tab gave none), `reason` the one line that says why."""

    id: int
    name: str
    tab: str
    reason: str
    created_at: str


@dataclass(frozen=True, slots=True)
class ProposalEntry:
    """`changes` is, for a `change`, the fields to write when it is confirmed (`title`, `done_condition`, `parent_id`, `deadline`,
    `deadline_with`) and `cancel` (the reason) when the row is to be cancelled; empty for an `add`."""

    id: int
    proposal_id: int
    kind: EntryKind
    item_id: int
    created_at: str
    changes: dict[str, Any] = field(default_factory=dict)
    settled_at: str | None = None
