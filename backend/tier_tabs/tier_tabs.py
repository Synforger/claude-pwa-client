"""Tier tabs: the backend places one tab per tier of an agent in the list. Started by `main.py`
(`tier_tabs_loop`) and called by `routes/tier_tabs.py` (`place_tab`, for `tabs open <tier>`).

An agent turns this on with `tier_tabs: true` in its configuration (it needs `launcher: true`, since only the
launcher reads the tier from the first message). Its tiers are read from its folder (`cwd`) in the grammar of
`terminal/tier.py`: `normal`, and every folder in the `tiers/` of a tier, as deep as they go (= `tiers/<A>/tiers/<B>`;
folders whose name starts with `_` or `.` are not tiers). Every `TICK_SEC` the backend places a tab for each tier that
is not in the record yet (`record.py`).
The same look does two more things, for every agent that can be started from a first message (= `tier_agents`), with
`tier_tabs` or without: it records a tier whose tab is already there (= a tab the operator opened by hand), and it gives
a tab that still has the name earlier versions chose (= the names of its tier's folders joined) the name of its tier's
own folder. Only placing needs `tier_tabs: true`.
A placed tab remembers its tier (`SessionDef.tier_tab`) and starts no claude: the first message sent to it
(by the operator, or a message from another tab) starts its claude in that tier (`terminal/first_message.py`).
A tier that already has a tab when it is first seen is recorded without placing another one. A tab the operator closes
is not placed again: `tabs open <tier>` does that.

A placed tab gets its tier's standing rows in Deck at once (`deck/doors/standing.py`, in the background; a failure there
is logged and does not stop the tab).

A placed tab belongs to the account the table of accounts by tier gives its tier (`accounts/tier_account_settings.py`);
without one, to the account of the nearest tier above it that has a tab.

A tab the operator opened with + and worked in a tier is that tier's tab too: when its tier becomes known
(`terminal/tab_tier.py` `set_tier`) it gets the same mark, if it is not a child tab or a fork and the tier has no
marked tab yet (`mark_started_tab`). A tab that is closed hands its forks to its own parent, and its mark to the oldest
fork in the same tier (`_common/state.py` `release_forks_of`). `settle_records` brings the records already held to that
once, at the first look.

The first look waits `SEED_DELAY_SEC` after the backend starts, so the tiers of the tabs already running are
known by then (= `tab_tier` learns them when the backend finds each tab's claude).
"""

from __future__ import annotations

import asyncio
import logging
from pathlib import Path

from backend._common.agent_roles import child_agent_ids
from backend._common.state import (
    SessionDef,
    register_session,
    rename_session,
    reparent_forks_of_missing_parents,
    save_sessions_meta,
    sessions_meta,
    sessions_overview,
)
from backend.accounts.tier_account_settings import read_table
from backend.accounts.tier_accounts import agent_takes_tier_accounts
from backend.deck.doors.standing import ensure_for_new_tab
from backend.terminal.tab_tier import tab_tier
from backend.terminal.tier import DEFAULT_TIER, TIERS_FOLDER, child_tier, parent_tier
from backend.tier_tabs import record
from backend.tier_tabs.envelope import earlier_tab_name, tab_name

logger = logging.getLogger(__name__)

#: How often the agents' folders are looked at for new tiers
TICK_SEC = 60.0
#: The wait before the first look: the backend finds the running tabs' claude one by one at start (= 0.2 s
#: apart) and gives each up to 60 s, so 1.5 times that
SEED_DELAY_SEC = 90.0


def folder_tiers(folder: Path) -> list[str]:
    """The tiers of the agent whose folder is `folder` (= `normal` first, then each outermost tier followed by the
    tiers below it, depth first)."""
    seen: set[Path] = set()
    return [DEFAULT_TIER, *_tiers_below(folder, DEFAULT_TIER, seen)]


def _tiers_below(tier_folder: Path, tier: str, seen: set[Path]) -> list[str]:
    """Every tier below `tier`, whose folder is `tier_folder`, depth first. A folder reached a second time (= a link
    back up the tree) is left out, so the walk ends."""
    tiers: list[str] = []
    for folder in _tier_folders(tier_folder / TIERS_FOLDER):
        real = folder.resolve()
        if real in seen:
            continue
        seen.add(real)
        below = child_tier(tier, folder.name)
        tiers += [below, *_tiers_below(folder, below, seen)]
    return tiers


def _starts_in_tiers(cfg: dict) -> bool:
    """Whether the agent can be started from a first message, in a tier (= `launcher` with a `launch_alias`, and a `cwd`)."""
    return bool(cfg.get("launcher") and cfg.get("launch_alias") and cfg.get("cwd"))


def tier_agents() -> dict[str, dict]:
    """The agents whose tabs work in tiers (= `_starts_in_tiers`), with or without `tier_tabs`. An agent other agents
    name as their `child_agent` does not count (= it shares the folder but opens child tabs only)."""
    from backend._common.config import AGENTS  # noqa: PLC0415
    children = child_agent_ids(AGENTS)
    return {agent_id: cfg for agent_id, cfg in AGENTS.items() if agent_id not in children and _starts_in_tiers(cfg)}


def enabled_agents() -> dict[str, dict]:
    """The agents of `tier_agents` that have `tier_tabs: true` (= the ones the backend places tabs for)."""
    from backend._common.config import AGENTS  # noqa: PLC0415
    for agent_id, cfg in AGENTS.items():
        if cfg.get("tier_tabs") and not _starts_in_tiers(cfg):
            logger.warning("tier tabs: agent %s needs launcher, launch_alias and cwd; skipped", agent_id)
    return {agent_id: cfg for agent_id, cfg in tier_agents().items() if cfg.get("tier_tabs")}


def agent_for_folder(folder: Path) -> str | None:
    """The agent whose folder is `folder`, or None when none or several are. An agent other agents name as
    their `child_agent` does not count (= it shares the folder but opens child tabs only)."""
    from backend._common.config import AGENTS  # noqa: PLC0415
    children = child_agent_ids(AGENTS)
    target = folder.expanduser().resolve()
    found = [agent_id for agent_id, cfg in AGENTS.items()
             if agent_id not in children and cfg.get("cwd") and Path(cfg["cwd"]).expanduser().resolve() == target]
    return found[0] if len(found) == 1 else None


def tab_of(agent_id: str, tier: str) -> str | None:
    """The tab of `agent_id` already working in `tier` or placed for it (= not a child tab), or None."""
    return next((meta.id for meta in sessions_meta.values()
                 if meta.agent_id == agent_id and not meta.child and tab_tier(meta.id) == tier), None)


def parent_account(agent_id: str, tier: str) -> str | None:
    """The account of the nearest tier above `tier` that has a tab of `agent_id`, so a tab placed for a new folder
    works under the same account as the tiers around it (= None: the default account)."""
    above = parent_tier(tier)
    while above is not None:
        tab = tab_of(agent_id, above)
        if tab is not None:
            return sessions_meta[tab].account_id
        above = parent_tier(above)
    return None


def account_of_new_tab(agent_id: str, tier: str) -> str | None:
    """The account a tab placed for `tier` belongs to: the one the table of accounts by tier names, else the one of the
    tiers around it (`parent_account`)."""
    named = read_table().for_tier(tier).parent if agent_takes_tier_accounts(agent_id) else None
    return named or parent_account(agent_id, tier)


def place_tab(agent_id: str, tier: str) -> SessionDef:
    """Place a tab of `agent_id` for `tier` in the list (= no claude yet) and record the tier."""
    from backend._common.config import AGENTS  # noqa: PLC0415
    cfg = AGENTS[agent_id]
    meta = register_session(agent_id, tab_name(tier, cfg.get("display_name") or agent_id), tier_tab=tier,
                            account_id=account_of_new_tab(agent_id, tier))
    record.add(agent_id, tier)
    ensure_for_new_tab(meta.id)
    logger.info("tier tab placed agent=%s tier=%s session=%s", agent_id, tier, meta.id)
    return meta


def place_new_tiers() -> list[str]:
    """Look at each tier of each agent whose tabs work in tiers that is not in the record yet: a tier with a tab is
    recorded, and a tier with none gets one placed when the agent has `tier_tabs: true` (= left alone, and not recorded,
    otherwise). → the tabs placed."""
    recorded = record.load()
    placing = set(enabled_agents())
    placed: list[str] = []
    for agent_id, cfg in tier_agents().items():
        known = recorded.get(agent_id, set())
        for tier in folder_tiers(Path(cfg["cwd"]).expanduser()):
            if tier in known:
                continue
            if tab_of(agent_id, tier) is not None:
                record.add(agent_id, tier)
            elif agent_id in placing:
                placed.append(place_tab(agent_id, tier).id)
    return placed


def _could_be_main(meta: SessionDef, agents: dict[str, dict]) -> bool:
    """Whether the tab may be marked as a tier's tab: the tab of an agent that works in tiers, not a child tab, not a
    fork, and not marked for a tier yet."""
    return meta.agent_id in agents and not meta.child and not meta.parent_id and meta.tier_tab is None


def _markable_tiers(agent_id: str, agents: dict[str, dict]) -> list[str]:
    """The tiers of the agent's folder that a tab can be marked for (= every tier but `normal`, the folder itself)."""
    return folder_tiers(Path(agents[agent_id]["cwd"]).expanduser())[1:]


def _has_main(agent_id: str, tier: str) -> bool:
    """Whether a tab (not a child tab) of the agent is already marked for `tier`."""
    return any(m.agent_id == agent_id and not m.child and m.tier_tab == tier for m in sessions_meta.values())


def _mark(meta: SessionDef, tier: str, reason: str) -> None:
    meta.tier_tab = tier
    logger.info("tier tab marked session=%s tier=%s reason=%s", meta.id, tier, reason)


def mark_started_tab(meta: SessionDef) -> bool:
    """Mark a tab that has been started in a tier as that tier's tab (`SessionDef.tier_tab`), as a tab the backend placed
    is: the one the operator opened with + and worked in. It is marked when it is not a child tab, not a fork, not
    marked yet, the tier is one of its agent's tiers but `normal`, and no other tab of the agent is marked for the
    tier (= a tier has one main tab). The caller saves. → whether the tab was marked."""
    agents = tier_agents()
    tier = meta.tier
    if tier is None or not _could_be_main(meta, agents) or tier not in _markable_tiers(meta.agent_id, agents):
        return False
    if _has_main(meta.agent_id, tier):
        return False
    _mark(meta, tier, "started")
    return True


def settle_records() -> tuple[int, int]:
    """Bring the records of the tabs the backend already holds to what `mark_started_tab` and `release_forks_of` keep:
    a fork whose parent is gone goes to the top, then each tier with no marked tab gets the mark on the oldest tab
    started in it that may carry it. Nothing is written when there is nothing to settle. → (tabs marked, forks moved)."""
    reparented = reparent_forks_of_missing_parents()
    agents = tier_agents()
    marked = 0
    for agent_id in agents:
        for tier in _markable_tiers(agent_id, agents):
            if _has_main(agent_id, tier):
                continue
            tabs = sorted((m for m in sessions_meta.values()
                           if m.agent_id == agent_id and m.tier == tier and _could_be_main(m, agents)),
                          key=lambda m: m.created_at)
            if tabs:
                _mark(tabs[0], tier, "settled")
                marked += 1
    if marked:
        save_sessions_meta()
        sessions_overview.notify()    # the screens list the tier's tab in its folder's row now, not at the next change
    logger.info("tier tab records settled marked=%d reparented=%d", marked, reparented)
    return marked, reparented


def rename_earlier_names() -> list[str]:
    """Give each tab of a tier that still has the name earlier versions chose the name of its tier's own folder. A name
    a person wrote is left as it is (= it does not equal the earlier name). → the tabs renamed."""
    agents = tier_agents()
    renamed: list[str] = []
    for meta in list(sessions_meta.values()):
        cfg = agents.get(meta.agent_id)
        tier = tab_tier(meta.id) if cfg is not None and not meta.child else None
        if tier is None:
            continue
        agent_name = cfg.get("display_name") or meta.agent_id
        earlier, new = earlier_tab_name(tier, agent_name), tab_name(tier, agent_name)
        if meta.title == earlier and earlier != new and rename_session(meta.id, new):
            logger.info("tier tab renamed session=%s tier=%s", meta.id, tier)
            renamed.append(meta.id)
    return renamed


async def tier_tabs_loop(interval_sec: float = TICK_SEC, first_delay_sec: float = SEED_DELAY_SEC) -> None:
    """Look at the tiers every `interval_sec` (= place and record, then rename), the first time after `first_delay_sec`."""
    logger.info("tier_tabs_loop started (interval=%ds, first look after %ds)", interval_sec, first_delay_sec)
    try:
        await asyncio.sleep(first_delay_sec)
        try:
            settle_records()    # once, when the tiers of the running tabs are known
        except Exception:
            logger.exception("tier_tabs_loop settle_records failed")
        while True:
            for step in (place_new_tiers, rename_earlier_names):
                try:
                    step()
                except Exception:
                    logger.exception("tier_tabs_loop %s failed", step.__name__)
            await asyncio.sleep(interval_sec)
    except asyncio.CancelledError:
        logger.info("tier_tabs_loop cancelled")
        raise


def _tier_folders(parent: Path) -> list[Path]:
    """The folders under `parent` that are tiers (= not starting with `_` or `.`), by name."""
    if not parent.is_dir():
        return []
    return sorted((p for p in parent.iterdir() if p.is_dir() and not p.name.startswith(("_", "."))),
                  key=lambda p: p.name)
