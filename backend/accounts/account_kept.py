"""Whether a tab is kept on the account it belongs to: its tier says `only` for it (`tier_account_settings.OnlyAccounts`),
and the account it belongs to is that one. Such a tab is never moved to a fallback by the account fallback, a new
conversation or a wake-up; it is brought back to where it belongs when it runs elsewhere. A tab pinned by the operator is
a different thing (it is also kept, and the table does not write it).

Reads the table and the tab; asks nothing else. Used by `account_fallback/fallback_patrol.py`,
`account_hold/hold_mail.py`, `account_hold/hold_patrol.py` and `account_hold/new_conversation_account.py`.
"""
from __future__ import annotations

from backend._common.state import SessionDef
from backend.accounts.tier_account_settings import read_table
from backend.accounts.tier_accounts import agent_takes_tier_accounts, home_account, is_child_tab


def kept_account(meta: SessionDef) -> str | None:
    """The account the tier keeps the tab on (`only.parent`, `only.child` for a child), None when it keeps it on none.
    The table speaks only for a tab whose tier is known and whose agent it speaks for (`takes_tier_accounts`)."""
    tier = meta.tier if meta.tier is not None else meta.tier_tab      # the record itself: it may not be registered
    if tier is None or not agent_takes_tier_accounts(meta.agent_id):
        return None
    return read_table().for_tier(tier).kept_account(is_child=is_child_tab(meta))


def keeps_home(meta: SessionDef) -> bool:
    """Whether the tab belongs to the account its tier keeps it on."""
    kept = kept_account(meta)
    return kept is not None and kept == home_account(meta)
