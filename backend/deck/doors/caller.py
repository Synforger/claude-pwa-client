"""Who calls a door of the tabs: the tab (by the id it sends), the agent and the tier it works in, the folder it works in, and
the writer a write of it is recorded under. The backend finds all of it from its own record of the tab; a caller never
says who it is. Used by `routes/deck.py` and by `doors/book_access.py`, `doors/party.py`.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from backend._common.errors import raise_error
from backend._common.state import sessions_meta
from backend.deck.doors.tier_id import make_tier_id
from backend.deck.vocabulary import WriterKind
from backend.deck.writer import Writer
from backend.terminal.tab_memo import tier_folder
from backend.terminal.tab_tier import tab_tier

OPERATOR_WRITER = Writer(WriterKind.HUMAN, "operator")


@dataclass(frozen=True, slots=True)
class Caller:
    tab_id: str
    tier_id: str
    working_folder: Path

    @property
    def writer(self) -> Writer:
        return Writer(WriterKind.TAB, self.tab_id, tier=self.tier_id)


def caller_of(tab_id: str) -> Caller:
    """The caller of the tab `tab_id`. `deck_unknown_tab` (400) for an id that is no tab of this backend."""
    meta = sessions_meta.get(tab_id)
    if meta is None:
        raise_error(400, "deck_unknown_tab", f"タブが見つかりません: {tab_id}", tab=tab_id)
    return Caller(tab_id, make_tier_id(meta.agent_id, tab_tier(tab_id)), tier_folder(tab_id))
