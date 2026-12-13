"""Puts the table of accounts by tier (`tier_account_settings.py`) onto the tabs: writes which account a tab belongs to,
and never moves it. The patrols, a wake-up and a rollover move a tab to the account it belongs to as they always do.

`apply_to_tabs` runs after every write of the table, on every tab the table speaks for that is neither a child nor pinned,
so that writing the same table again gives the same result. `return_to_tier` is the same for one tab whose pin the
operator takes off. Both write only `fallback_from`: the account a tab runs on (`account_id`) stays, also for a sleeping
tab, whose conversation is reopened by that account.

The table speaks for a tab whose tier is known and whose agent starts its claude through a launcher and is not set up
for a program to ask.

Used by `routes/settings.py` (also for the `above` of a row), `routes/sessions.py`, `routes/child_sessions.py`, `tier_tabs/tier_tabs.py` and
`settings/settings_view.py`. Logs tab ids, labels and counts, never the path of a tier.
"""
from __future__ import annotations

import logging
from dataclasses import asdict, dataclass

import backend._common.config as config
from backend._common.state import SessionDef, save_sessions_meta, sessions_meta, sessions_overview
from backend.accounts.tab_claim import claimed
from backend.accounts.tier_account_settings import TierTable, known_above, read_table
from backend.terminal.tab_tier import tab_tier

logger = logging.getLogger(__name__)


@dataclass
class Applied:
    """What a write of the table did to the tabs it speaks for."""

    rewritten: int = 0     # now belong to another account
    unchanged: int = 0     # belonged to it already
    pinned: int = 0        # left alone: the operator pinned them
    busy: int = 0          # left alone: another feature was working on them (writing the table again takes them)

    def to_dict(self) -> dict[str, int]:
        return asdict(self)


def home_account(meta: SessionDef) -> str | None:
    """The account the tab belongs to (while the account fallback has moved it, not the one it runs on)."""
    return meta.fallback_from or meta.account_id or config.default_account_id()


def agent_takes_tier_accounts(agent_id: str) -> bool:
    """Whether the table speaks for the tabs of the agent."""
    agent = config.AGENTS.get(agent_id) or {}
    return bool(agent.get("launcher")) and agent.get("ask") is not True


def takes_tier_accounts(meta: SessionDef) -> bool:
    """Whether the table speaks for the tab."""
    return tab_tier(meta.id) is not None and agent_takes_tier_accounts(meta.agent_id)


def tabs_known_above() -> dict[str, tuple[str, ...]]:
    """The marks of the tiers above each tier the tabs work in, and above each tier that holds one (`known_above`): what
    tells a row of the table its `above`."""
    return known_above(tab_tier(meta.id) for meta in list(sessions_meta.values()))


def _named_for(meta: SessionDef, table: TierTable) -> str | None:
    """The account the table gives the tab (a child takes the one of children), None when it leaves the tab where it
    is."""
    accounts = table.for_tier(tab_tier(meta.id))
    return accounts.child if meta.child else accounts.parent


def _belong_to(meta: SessionDef, account: str) -> bool:
    """Write that the tab belongs to `account`. → whether that changed anything."""
    running_on = meta.account_id or config.default_account_id()
    moved_from = account if running_on != account else None
    if meta.fallback_from == moved_from:
        return False
    meta.fallback_from = moved_from
    return True


def apply_to_tabs() -> Applied:
    """Write on every tab the table speaks for, but the children and the pinned ones, the account its tier names."""
    table, applied = read_table(), Applied()
    for meta in list(sessions_meta.values()):
        if meta.child or not takes_tier_accounts(meta):
            continue
        account = _named_for(meta, table)
        if account is None:
            continue
        if meta.account_pinned:
            applied.pinned += 1
            continue
        with claimed(meta.id) as mine:
            if not mine:
                applied.busy += 1
            elif _belong_to(meta, account):
                applied.rewritten += 1
                logger.info("tier accounts: tab session=%s label=%s now belongs to account=%s", meta.id,
                            table.for_tier(tab_tier(meta.id)).label or "default", account)
            else:
                applied.unchanged += 1
    if applied.rewritten:
        save_sessions_meta()
        sessions_overview.notify()
    logger.info("tier accounts: applied rewritten=%d unchanged=%d pinned=%d busy=%d", applied.rewritten,
                applied.unchanged, applied.pinned, applied.busy)
    return applied


def return_to_tier(session_id: str) -> bool:
    """Take the pin off the tab, and have it belong to the account its tier names again (a child: the one of the tier's
    children). A tab the table does not speak for keeps the account it belongs to. → False when the account has to be
    written and another feature is working on the tab: then nothing changes."""
    meta = sessions_meta[session_id]
    account = _named_for(meta, read_table()) if takes_tier_accounts(meta) else None
    if account is None or account == home_account(meta):
        meta.account_pinned = False
    else:
        with claimed(session_id) as mine:
            if not mine:
                return False
            meta.account_pinned = False
            _belong_to(meta, account)
        logger.info("tier accounts: unpinned tab session=%s now belongs to account=%s", session_id, account)
    save_sessions_meta()
    sessions_overview.notify()
    return True
