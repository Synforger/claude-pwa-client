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

    def writer_saying(self, operator_said: str | None) -> Writer:
        """The writer of a write that carries the operator's words (`operator_said`) as its ground."""
        return self.writer.saying(operator_said)


def tier_id_of_tab(tab_id: str) -> str:
    """The id of the tier the tab `tab_id` holds rows for. A tab that has a parent (a child tab, a fork) holds its parent's
    work by hand, so it counts under the agent of the tab at the top of its parents, not under the agent it runs as; a tab
    with no parent, or whose parent is gone, under its own. The one place that makes this id from a tab."""
    seen = {tab_id}
    top = sessions_meta[tab_id]
    while top.parent_id is not None and top.parent_id in sessions_meta and top.parent_id not in seen:
        seen.add(top.parent_id)
        top = sessions_meta[top.parent_id]
    return make_tier_id(top.agent_id, tab_tier(tab_id))


def caller_of(tab_id: str) -> Caller:
    """The caller of the tab `tab_id`. `deck_unknown_tab` (400) for an id that is no tab of this backend."""
    if tab_id not in sessions_meta:
        raise_error(400, "deck_unknown_tab", f"タブが見つかりません: {tab_id}", tab=tab_id)
    return Caller(tab_id, tier_id_of_tab(tab_id), tier_folder(tab_id))
