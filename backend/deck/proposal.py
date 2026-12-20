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
    """`tab` is the tab that put forward last (and whose conversation the operator goes to), `name` the bundle's name (the day when the
    tab gave none; one bundle of a name for a tier, whichever of its tabs put rows in it), `reason` the one line that says why, `summary` the one sentence that says what the proposal does, `context` the
    gist of the conversation it came out of (the operator's words quoted when there are some, else why the tab saw it was needed), `tier`
    the id of the tier the tab works in, which the backend wrote when the bundle was made. A bundle made before these three were kept
    holds them empty. `since_last` says what happened since the operator last touched the matter and why the proposal comes now, `now_state` how
    things stand now, `if_passed` what the operator would see happen if they pass it; a bundle made before they were kept holds them empty."""

    id: int
    name: str
    tab: str
    reason: str
    created_at: str
    summary: str = ""
    context: str = ""
    tier: str = ""
    since_last: str = ""
    now_state: str = ""
    if_passed: str = ""


@dataclass(frozen=True, slots=True)
class ProposalWords:
    """What a tab writes about a bundle with a command: the texts of it. A `None` is a text the command did not give."""

    reason: str | None = None
    summary: str | None = None
    context: str | None = None
    since_last: str | None = None
    now_state: str | None = None
    if_passed: str | None = None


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
