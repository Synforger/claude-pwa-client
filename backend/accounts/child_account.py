"""Which account a child tab belongs to, and whether it starts pinned to it. Pure.

The account is the one `tabs new --account` names, else the one its parent chose for its children (the tab's
`child_account`), else the one the table of accounts by tier gives the parent's tier. The child is pinned when it
belongs to the account its parent belongs to and the parent is pinned. A child that names an account with a fallback is
pinned too: it was named for what only that account has, and would otherwise start on the fallback as soon as the
account came near its line. Naming an account without a fallback pins nothing, since a pin would take the child past
the account's hold line.

Used by `routes/child_sessions.py`.
"""
from __future__ import annotations

from collections.abc import Collection
from typing import NamedTuple


class ChildAccount(NamedTuple):
    """The account a new child tab belongs to, and whether it is pinned to it."""

    account: str | None
    pinned: bool


def choose_child_account(*, named: str | None, parent_choice: str | None, tier_choice: str | None,
                         parent_home: str | None, parent_pinned: bool,
                         with_fallback: Collection[str]) -> ChildAccount:
    """`named` is the account asked for, `parent_choice` the parent's own choice for its children, `tier_choice` the
    one of the parent's tier; `parent_home` the account the parent belongs to, `with_fallback` the accounts whose tabs
    move elsewhere at their line."""
    account = named or parent_choice or tier_choice
    inherited = parent_pinned and account == parent_home
    return ChildAccount(account, inherited or (named is not None and named in with_fallback))
