"""A tier that was closed: what `tabs tier-reopen` needs to bring it back. Kept by `closed_store`.

It holds the mark the operator names it by, the id Deck knows the tier by, where the guard moved the folder to, whether
the folder is back already, and the records of the tabs that were taken out of the list (what `tab_closer` writes back).
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class ClosedTier:
    """One closed tier. `destination` is None while the folder has not been moved (the close is under way) and `folder_restored`
    is set once a reopening put it back, so a reopening that stopped later does not ask the guard twice."""

    mark: str
    tier_id: str
    title: str
    closed_at: float
    destination: str | None = None
    folder_restored: bool = False
    tabs: list[dict] = field(default_factory=list)

    def to_dict(self) -> dict:
        """The form kept in the file."""
        return {"mark": self.mark, "tier_id": self.tier_id, "title": self.title, "closed_at": self.closed_at,
                "destination": self.destination, "folder_restored": self.folder_restored, "tabs": list(self.tabs)}

    @classmethod
    def from_dict(cls, value: object) -> "ClosedTier | None":
        """The tier a kept entry describes, None for an entry that is not one."""
        if not isinstance(value, dict):
            return None
        mark, tier_id = value.get("mark"), value.get("tier_id")
        if not isinstance(mark, str) or not isinstance(tier_id, str) or not mark or not tier_id:
            return None
        tabs = value.get("tabs")
        destination = value.get("destination")
        closed_at = value.get("closed_at")
        return cls(mark=mark, tier_id=tier_id, title=str(value.get("title") or ""),
                   closed_at=float(closed_at) if isinstance(closed_at, (int, float)) else 0.0,
                   destination=destination if isinstance(destination, str) else None,
                   folder_restored=value.get("folder_restored") is True,
                   tabs=[tab for tab in tabs if isinstance(tab, dict)] if isinstance(tabs, list) else [])
