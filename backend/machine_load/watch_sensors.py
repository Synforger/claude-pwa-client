"""Reads what the load watch needs about the tabs: whether a tab exists, whether its claude runs, its parent, and the
platform's tab. Blocking (the process table); callers on the event loop run it in a thread.

The platform's tab is the last one told what no other tab can be: a tab that is not a child and works in the tier the
settings name (`platform_tier` of `[notify]` in `load-line.toml`, `line_config.py`), an awake one first. It is looked up
in the tab list by the tier each tab works in (`terminal/tab_tier.tab_tier`, which the tier tabs of
`backend/tier_tabs/` are found by too). Without that setting there is no platform's tab. Used by `load_watch.py`
and `child_bundles.py`.
"""
from __future__ import annotations

import os

from backend._common.state import sessions_meta
from backend.machine_load.line_config import LineConfig
from backend.machine_load.notice_routing import TabPresence
from backend.terminal.pty_discover import claude_in_pane
from backend.terminal.tab_tier import tab_tier


def presence(tab_id: str | None) -> TabPresence | None:
    """The tab `tab_id` with whether its claude runs; None when there is no such tab. A tab whose claude was put to
    sleep, or has none running, is not awake. The test backend (`CPC_E2E=1`) has no claude, so its tabs that are not
    asleep count as awake, as its delivery of messages does."""
    meta = sessions_meta.get(tab_id) if tab_id else None
    if meta is None:
        return None
    if meta.sleep is not None:
        return TabPresence(meta.id, is_awake=False)
    return TabPresence(meta.id, is_awake=os.environ.get("CPC_E2E") == "1" or claude_in_pane(meta.id))


def parent_id_of(tab_id: str | None, named_parent: str | None) -> str | None:
    """The parent of the tab: the tab list's, for a child tab, else the one the bundle's environment named
    (`PWA_PARENT_SID`)."""
    meta = sessions_meta.get(tab_id) if tab_id else None
    if meta is not None and meta.child and meta.parent_id:
        return meta.parent_id
    return named_parent


def platform_tab(config: LineConfig) -> str | None:
    """The platform's tab (see the module docstring); None without `platform_tier` or a tab that works in it."""
    if config.platform_tier is None:
        return None
    found = [meta.id for meta in sessions_meta.values()
             if not meta.child and tab_tier(meta.id) == config.platform_tier]
    for tab_id in found:
        tab = presence(tab_id)
        if tab is not None and tab.is_awake:
            return tab_id
    return found[0] if found else None


def is_tab(tab_id: str) -> bool:
    """Whether a tab with this id exists."""
    return tab_id in sessions_meta
