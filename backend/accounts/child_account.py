"""Which account a child tab belongs to, whether it starts pinned to it, and whether the account stays the one `tabs new
--account` named. Pure.

The account is the one the tier forces for its children (`only.child` of the table of accounts by tier, `forced`), else
the one `tabs new --account` names, else the one its parent chose for its children (the tab's `child_account`), else the
one the table gives the parent's tier. A forced account overrides the other two; naming the very account that is forced
keeps the name, and `overridden` lists what the forcing took the place of, so the answer can say so.

The child is pinned when it belongs to the account its parent belongs to and the parent is pinned. A child that names an
account with a fallback is pinned too: it was named for what only that account has, and would otherwise start on the
fallback as soon as the account came near its line. Naming an account without a fallback pins nothing, since a pin would
take the child past the account's hold line. A child on a forced account is pinned for neither reason: `only` keeps it
there another way (the fallback never moves it) and a pin would take it past the hold line.

Used by `routes/child_sessions.py`.
"""
from __future__ import annotations

from collections.abc import Collection
from typing import NamedTuple


class ChildAccount(NamedTuple):
    """The account a new child tab belongs to, whether it is pinned to it, whether it is the account `tabs new --account`
    named (a rewrite of the table leaves such a child), and the accounts a forced account took the place of."""

    account: str | None
    pinned: bool
    named: bool = False
    overridden: tuple[str, ...] = ()


def choose_child_account(*, named: str | None, parent_choice: str | None, tier_choice: str | None,
                         parent_home: str | None, parent_pinned: bool, with_fallback: Collection[str],
                         forced: str | None = None) -> ChildAccount:
    """`named` is the account asked for, `parent_choice` the parent's own choice for its children, `tier_choice` the
    one of the parent's tier, `forced` the one the tier forces for its children (None when it forces none); `parent_home`
    the account the parent belongs to, `with_fallback` the accounts whose tabs move elsewhere at their line."""
    if forced is not None and named in (None, forced):
        # naming the forced account is the same as being given it: the name stays, with what it is pinned for
        overridden = tuple(dict.fromkeys(choice for choice in (parent_choice,) if choice not in (None, forced)))
        pinned = named is not None and ((parent_pinned and forced == parent_home) or forced in with_fallback)
        return ChildAccount(forced, pinned, named is not None, overridden)
    if forced is not None:
        overridden = tuple(dict.fromkeys(choice for choice in (named, parent_choice) if choice not in (None, forced)))
        return ChildAccount(forced, False, False, overridden)
    account = named or parent_choice or tier_choice
    inherited = parent_pinned and account == parent_home
    return ChildAccount(account, inherited or (named is not None and named in with_fallback), named is not None)
