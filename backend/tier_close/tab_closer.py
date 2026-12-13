"""Takes the tabs of a closing tier out of the list with their claude stopped, and puts them back for a reopening. Called by
`close_sequence` and `reopen_sequence`.

This is the close of `DELETE /sessions/{id}` (`terminal/tab_closing.py`) with one difference: a tab's memo stays. The memo of a child lives in the
tier's folder, which goes to the `_archive/` whole, and a reopened tier needs it. The tab's record is returned (not
thrown away) so that the closed tier can write it down first; a reopened tab comes back as a tab with no claude, which
starts when the next message reaches it.
"""
from __future__ import annotations

import logging

from backend._common import state
from backend._common.state import register_session, save_sessions_meta
from backend.terminal.session_resolver import spawn_lock
from backend.terminal.tab_closing import close_tab

logger = logging.getLogger(__name__)

#: The fields of a tab's record that come back with it. What belongs to the claude that ran (a sleep, kept messages, the
#: account moves and holds) does not: the tab starts again with none.
RESTORED_FIELDS = ("notify_mode", "created_at", "list_in_other", "landed_at", "deck_fork", "top_page_sha")


def records_of(tab_ids: list[str]) -> list[dict]:
    """The records of the tabs (a tab that is no longer listed is left out), as `GET /sessions` shows them."""
    return [state.sessions_meta[tab_id].to_dict() for tab_id in tab_ids if tab_id in state.sessions_meta]


async def close_tabs(tab_ids: list[str]) -> None:
    """Stop the claude of each tab and take the tab out of the list, one by one. A tab that is not listed is passed over."""
    for tab_id in tab_ids:
        if tab_id in state.sessions_meta:
            async with spawn_lock(tab_id):
                await close_tab(tab_id, clear_child_memo=False)


def restore_tabs(records: list[dict]) -> int:
    """Put the tabs of `records` back in the list, with no claude. → how many came back (a tab that is listed already, and a
    record of an agent the configuration lost, are passed over)."""
    restored = 0
    for record in records:
        tab_id, agent_id = record.get("id"), record.get("agent_id")
        if not isinstance(tab_id, str) or tab_id in state.sessions_meta or not isinstance(agent_id, str):
            continue
        try:
            meta = register_session(
                agent_id, record.get("title") or None, parent_id=record.get("parent_id"),
                resume_session_id=record.get("resume_session_id"), account_id=record.get("account_id"), sid=tab_id,
                child=record.get("child") is True, tier_tab=record.get("tier_tab"), tier=record.get("tier"),
                account_pinned=record.get("account_pinned") is True, list_folder=record.get("list_folder"),
                child_settings=record.get("child_settings") or {}, child_account=record.get("child_account"),
                parent_home=record.get("parent_home"))
        except ValueError:
            logger.warning("tier reopen: tab %s was not restored, its agent is not in the configuration", tab_id)
            continue
        for name in RESTORED_FIELDS:
            if name in record:
                setattr(meta, name, record[name])
        restored += 1
    save_sessions_meta()
    state.sessions_overview.notify()
    return restored
