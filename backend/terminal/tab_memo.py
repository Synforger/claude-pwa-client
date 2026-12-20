"""Where a tab's memo (= the 📋 file) lives: `<tier folder>/pages/<tab id>/memo.md`.

The tier folder is the agent's folder with the tab's tier added (see `tier`; a tab whose tier is not known
is placed like `normal`). The same folder holds the tab's other pages, so a tab's memo and its top page sit
side by side (`page_path`). A tab whose tier is known but whose folder is not there (= the folder was renamed or
removed) has no place: `memo_path` and `page_path` answer None, and what writes there makes nothing, since a memo or a
page made in the agent's own folder instead would be left behind there. Called by `runner` (to tell the tab's agent
where the memo is), by the memo routes, by `tab_page` (to place the top page), and by the move of the memos an earlier
version kept elsewhere (`memo_migration`).
"""

from __future__ import annotations

import logging
from pathlib import Path

import backend._common.config as _config
from backend._common import state
from backend.terminal.tab_tier import tab_tier
from backend.terminal.tier import DEFAULT_TIER, tier_path

logger = logging.getLogger(__name__)

PAGES_FOLDER = "pages"
MEMO_NAME = "memo.md"
PAGE_NAME = "index.html"


def memo_file(tier_folder: Path, session_id: str) -> Path:
    """The memo of tab `session_id` inside `tier_folder`. The id must be one the backend issued (= an id with a
    separator would point outside the folder)."""
    if not session_id or Path(session_id).name != session_id:
        raise ValueError(f"not a session id: {session_id!r}")
    return tier_folder / PAGES_FOLDER / session_id / MEMO_NAME


def agent_folder(session_id: str) -> Path:
    """The folder of the agent a tab runs (= its `cwd` in the config; the home folder when the config names none)."""
    meta = state.sessions_meta.get(session_id)
    if meta is None:
        raise ValueError(f"unknown session: {session_id!r}")
    cwd = (_config.AGENTS.get(meta.agent_id) or {}).get("cwd")
    return Path(cwd).expanduser() if cwd else Path.home()


def memo_folder(session_id: str) -> Path | None:
    """The folder a tab's memo and pages are put in: the agent's folder for a tab whose tier is `normal` or not known, the
    tier's folder otherwise. None when the tab's tier is known and its folder is not there."""
    folder = agent_folder(session_id)
    tier = tab_tier(session_id)
    if tier is None or tier == DEFAULT_TIER:
        return folder
    below = tier_path(folder, tier)
    return below if below.is_dir() else None


def tier_folder(session_id: str) -> Path:
    """The folder of the tier a tab works in, for what only reads (= the agent's folder when the tier is not known or has no
    folder). What writes asks `memo_folder`."""
    return memo_folder(session_id) or agent_folder(session_id)


def memo_path(session_id: str) -> Path | None:
    """The memo file of a tab, or None when its tier folder is not there (= there is no place to put one)."""
    folder = memo_folder(session_id)
    return None if folder is None else memo_file(folder, session_id)


def page_file(tier_folder: Path, session_id: str) -> Path:
    """The top page of tab `session_id` inside `tier_folder` (= next to its memo)."""
    return memo_file(tier_folder, session_id).with_name(PAGE_NAME)


def page_path(session_id: str) -> Path | None:
    """The top page file of a tab (= where it lives, whether or not it exists yet), or None when its tier folder is not
    there."""
    folder = memo_folder(session_id)
    return None if folder is None else page_file(folder, session_id)


def log_not_made(session_id: str, what: str) -> None:
    """Say in the log that `what` (= the memo or the top page) of a tab was not made, since its tier folder is not there."""
    logger.info("%s not made: the tier folder of the tab has none session=%s tier=%s", what, session_id, tab_tier(session_id))
