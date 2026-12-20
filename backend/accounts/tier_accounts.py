"""Puts the table of accounts by tier (`tier_account_settings.py`) onto the tabs: writes which account a tab belongs to,
and never moves it. The patrols, a wake-up and a rollover move a tab to the account it belongs to as they always do.

`apply_to_tabs` runs after every write of the table, on every tab the table speaks for that is not pinned (a child and a
fork of one too), so that writing the same table again gives the same result. `return_to_tier` is the same for one tab
whose pin the operator takes off. The account each tab belongs to is `home_for`, one formula for both. They write only
`fallback_from`: the account a tab runs on (`account_id`) stays, also for a sleeping tab, whose conversation is reopened
by that account; `parent_home` is not written either (it is what the parent belonged to when it opened the child).
A child that `tabs new --account` named, a child whose parent is gone and a child opened before these were kept are
left as they are (`kept`); the pin of the operator is left (`pinned`).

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
    kept: int = 0          # left alone: a child named by `--account`, with no parent to ask, or opened before these were kept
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


def is_child_tab(meta: SessionDef) -> bool:
    """Whether the tab is a child, or a fork of one (the table gives both the account of children)."""
    return meta.child or meta.parent_home is not None


def _opener_of(meta: SessionDef) -> SessionDef | None:
    """The tab that opened the child `meta` is or forks, None when it is gone or the chain does not lead to a child."""
    node: SessionDef | None = meta
    for _ in range(len(sessions_meta) + 1):
        if node is None or node.child:
            break
        node = sessions_meta.get(node.parent_id) if node.parent_id else None
    if node is None or not node.child or not node.parent_id:
        return None
    return sessions_meta.get(node.parent_id)


def home_for(meta: SessionDef, table: TierTable) -> str | None:
    """The account the table says the tab belongs to, None when it leaves the tab where it is. A tab that is not a child
    takes the account of its tier. A child (or a fork of one) takes what its tier forces for children (`only.child`),
    else its parent's own choice for its children (`child_account`, when that is an account of the configuration), else
    what the tier gives children; a child whose parent is gone has no choice to ask, so only a forced account reaches
    it."""
    accounts = table.for_tier(tab_tier(meta.id))
    if not is_child_tab(meta):
        return accounts.parent
    if accounts.force_child is not None:
        return accounts.force_child
    opener = _opener_of(meta)
    if opener is None:
        return None
    own = opener.child_account if opener.child_account in config.ACCOUNTS else None
    return own or accounts.child


def _is_left_as_it_is(meta: SessionDef, table: TierTable) -> bool:
    """Whether the rewrite leaves the tab though the table speaks for it: a child opened before the account of a child's
    parent and the name of an account were kept, or a child whose account `--account` named (unless the tier forces
    another one on children, which takes the place of the name)."""
    if not is_child_tab(meta):
        return False
    if meta.child and meta.parent_home is None:
        return True
    forced = table.for_tier(tab_tier(meta.id)).force_child
    return meta.account_named and (forced is None or forced == home_account(meta))


def _belong_to(meta: SessionDef, account: str) -> bool:
    """Write that the tab belongs to `account`. → whether that changed anything."""
    running_on = meta.account_id or config.default_account_id()
    moved_from = account if running_on != account else None
    if meta.fallback_from == moved_from:
        return False
    meta.fallback_from = moved_from
    return True


def apply_to_tabs() -> Applied:
    """Write on every tab the table speaks for, but the pinned ones and the ones it leaves, the account `home_for` gives."""
    table, applied = read_table(), Applied()
    for meta in list(sessions_meta.values()):
        if not takes_tier_accounts(meta):
            continue
        if meta.account_pinned:
            applied.pinned += 1
        elif _is_left_as_it_is(meta, table):
            applied.kept += 1
        elif (account := home_for(meta, table)) is None:
            if is_child_tab(meta):
                applied.kept += 1
        else:
            _write_home(meta, table, account, applied)
    if applied.rewritten:
        save_sessions_meta()
        sessions_overview.notify()
    logger.info("tier accounts: applied rewritten=%d unchanged=%d pinned=%d kept=%d busy=%d", applied.rewritten,
                applied.unchanged, applied.pinned, applied.kept, applied.busy)
    return applied


def _write_home(meta: SessionDef, table: TierTable, account: str, applied: Applied) -> None:
    """Write that the tab belongs to `account` and count what that did. The pin is read again inside the claim: one put
    on after the first look still keeps the tab where it is."""
    with claimed(meta.id) as mine:
        if not mine:
            applied.busy += 1
        elif meta.account_pinned:
            applied.pinned += 1
        elif _belong_to(meta, account):
            meta.account_named = False         # a child the tier forced onto another account is no longer the named one
            applied.rewritten += 1
            logger.info("tier accounts: tab session=%s label=%s now belongs to account=%s", meta.id,
                        table.for_tier(tab_tier(meta.id)).label or "default", account)
        else:
            applied.unchanged += 1


def return_to_tier(session_id: str) -> bool:
    """Take the pin off the tab, and have it belong to the account its tier names again (`home_for`). A tab the table
    does not speak for keeps the account it belongs to. → False when the account has to be written and another feature
    is working on the tab: then nothing changes."""
    meta = sessions_meta[session_id]
    account = home_for(meta, read_table()) if takes_tier_accounts(meta) else None
    if account is None or account == home_account(meta):
        meta.account_pinned = False
    else:
        with claimed(session_id) as mine:
            if not mine:
                return False
            meta.account_pinned = False
            meta.account_named = False
            _belong_to(meta, account)
        logger.info("tier accounts: unpinned tab session=%s now belongs to account=%s", session_id, account)
    save_sessions_meta()
    sessions_overview.notify()
    return True
