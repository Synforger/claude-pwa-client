"""Whether the tier a row names as its assignee can read the book the row is in. A book that declares a boundary is read only by the tiers
whose folder lies in that boundary (`default_book`: the book a tier uses is the book of the boundary its folder is in), so a row in it
that names any other tier as its assignee is one that tier can be told about (`assigned`) and cannot open. The write is refused as
`assignee_cannot_read_book:<tier id>`. What cannot be judged passes: a book with no boundary, an assignee that is not a tier id
(`operator`), a tier whose agent or folder is not on this machine. Used by `routes/deck.py`, after the parties of a write are resolved.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Mapping

from backend.deck.book_declaration import BookDeclaration
from backend.deck.doors.tier_id import split_tier_id
from backend.deck.refused import Refused
from backend.deck.rules.default_book import default_book
from backend.deck.store.book_declarations import read_declarations
from backend.terminal.tier import tier_path
from backend.tier_tabs.tier_tabs import folder_tiers, tier_agents

REFUSED_CODE = "assignee_cannot_read_book"


def refuse_assignee_who_cannot_read(fields: Mapping[str, Any], declaration: BookDeclaration) -> None:
    """Raise `Refused` (`assignee_cannot_read_book:<tier id>`) when `fields` (parties already resolved) name as `assignee` a tier of this
    machine that does not read the book `declaration`. A write that does not name an assignee passes."""
    assignee = fields.get("assignee")
    if not isinstance(assignee, str) or declaration.boundary is None:
        return
    folder = _folder_of_tier(assignee.strip())
    if folder is not None and default_book(read_declarations(), folder) != declaration.name:
        raise Refused([f"{REFUSED_CODE}:{assignee.strip()}"])


def _folder_of_tier(tier_id: str) -> Path | None:
    """The folder the tier `tier_id` works in, None when `tier_id` is not a tier id or its agent or folder is not on this machine."""
    parts = split_tier_id(tier_id)
    if parts is None:
        return None
    agent_id, tier = parts
    config = tier_agents().get(agent_id)
    if config is None:
        return None
    agent_folder = Path(config["cwd"]).expanduser()
    return tier_path(agent_folder, tier) if tier in folder_tiers(agent_folder) else None
