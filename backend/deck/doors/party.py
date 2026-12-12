"""The names a tab writes for who holds a row, turned into what Deck keeps. `me` is the asking tab's tier (for an owner or an
assignee) or the asking tab (for a counterpart_tab); `operator` stays; the id of a tab, or a tab's name that only one tab has, is the
tier that tab works in (or, for a counterpart_tab, that tab); a tier id stays; anything else is a person's name and stays.
Used by `routes/deck.py` on the fields of a write.
"""
from __future__ import annotations

from typing import Any, Mapping

from backend._common.state import sessions_meta
from backend.deck.doors.caller import Caller
from backend.deck.doors.tier_id import make_tier_id, split_tier_id
from backend.deck.vocabulary import OPERATOR
from backend.terminal.tab_tier import tab_tier

ME = "me"
TIER_FIELDS = ("owner", "assignee")
TAB_FIELDS = ("counterpart_tab",)


def with_parties_resolved(fields: Mapping[str, Any], caller: Caller) -> dict[str, Any]:
    """`fields` with the parties named in it resolved."""
    resolved = dict(fields)
    for name in TIER_FIELDS:
        if isinstance(resolved.get(name), str):
            resolved[name] = _tier_of(resolved[name].strip(), caller)
    for name in TAB_FIELDS:
        if isinstance(resolved.get(name), str):
            resolved[name] = _tab_of(resolved[name].strip(), caller)
    return resolved


def _tier_of(text: str, caller: Caller) -> str:
    if text == ME:
        return caller.tier_id
    if text == OPERATOR or split_tier_id(text) is not None:
        return text
    tab = _tab_named(text)
    if tab is not None:
        return make_tier_id(sessions_meta[tab].agent_id, tab_tier(tab))
    return text


def _tab_of(text: str, caller: Caller) -> str:
    if text == ME:
        return caller.tab_id
    return _tab_named(text) or text


def _tab_named(text: str) -> str | None:
    """The id of the tab `text` names: its id, else the one tab with that name."""
    if text in sessions_meta:
        return text
    named = [tab_id for tab_id, meta in sessions_meta.items() if meta.title.casefold() == text.casefold()]
    return named[0] if len(named) == 1 else None
