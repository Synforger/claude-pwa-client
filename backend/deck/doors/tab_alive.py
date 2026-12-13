"""Whether a tab is still there: the one judgement of "the tab that put this forward is alive", which the operator's screen reads from the
JSON (`tab_alive` of a proposal, `writer_alive` of a change) and the door of a proposal's conversation asks again. A sleeping tab is alive;
a tab that was closed is not. Used by `doors/proposal_view.py`, `doors/changes_view.py` and `doors/proposal_conversation.py`.
"""
from __future__ import annotations

from backend._common.state import sessions_meta


def tab_is_alive(tab_id: str | None) -> bool:
    """True when `tab_id` names a tab of this machine that has not been closed (asleep or not); false for no name."""
    return bool(tab_id) and tab_id in sessions_meta
