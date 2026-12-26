"""The names a tab writes for who holds a row, turned into what Deck keeps. `me` is the asking tab's tier (for an owner or an
assignee) or the asking tab (for a counterpart_tab); `operator` stays; the id of a tab, or a tab's name that only one tab has, is the
tier that tab works in (or, for a counterpart_tab, that tab); a tier id stays; a tier written without its agent (`normal`,
`tiers/...`) gets the agent of the asking tab. A write that names anyone else is refused (`unknown_assignee:<field>`): a row held by
a name no tab answers to is one nobody can close. A read leaves such a name as it was written (it matches no row).
Used by `routes/deck.py` on the fields of a write and on the filter of a read.
"""
from __future__ import annotations

from typing import Any, Mapping

from backend._common.state import sessions_meta
from backend.deck.doors.caller import Caller, tier_id_of_tab
from backend.deck.doors.tier_id import make_tier_id, split_tier_id
from backend.deck.refused import Refused
from backend.deck.vocabulary import OPERATOR
from backend.terminal.tier import DEFAULT_TIER, TIERS_FOLDER, parse_tier

ME = "me"
TIER_FIELDS = ("owner", "assignee", "reviewer")
TAB_FIELDS = ("counterpart_tab",)


def with_parties_resolved(fields: Mapping[str, Any], caller: Caller) -> dict[str, Any]:
    """`fields` with the parties named in it resolved; a name that is none of them stays as written (for a read)."""
    return _resolved(fields, caller)[0]


def parties_of_a_write(fields: Mapping[str, Any], caller: Caller) -> dict[str, Any]:
    """`fields` with the parties named in it resolved. Raises `Refused` (`unknown_assignee:<field>`) for a name no tab answers to."""
    resolved, unknown = _resolved(fields, caller)
    if unknown:
        raise Refused(unknown)
    return resolved


def names_another_tab(text: str, caller: Caller) -> bool:
    """Whether `text` is, whole, the id or the name of a tab that is not the asking one."""
    found = _tab_named(text.strip())
    return found is not None and found != caller.tab_id


def _resolved(fields: Mapping[str, Any], caller: Caller) -> tuple[dict[str, Any], list[str]]:
    """`(the fields resolved, the codes of the fields whose name no tab answers to)`; such a field stays as written."""
    resolved = dict(fields)
    unknown: list[str] = []
    for names, resolve in ((TIER_FIELDS, _tier_of), (TAB_FIELDS, _tab_of)):
        for name in names:
            text = resolved.get(name)
            if not isinstance(text, str) or not text.strip():
                continue
            found = resolve(text.strip(), caller)
            if found is None:
                unknown.append(f"unknown_assignee:{name}")
            else:
                resolved[name] = found
    return resolved, unknown


def _tier_of(text: str, caller: Caller) -> str | None:
    if text == ME:
        return caller.tier_id
    if text == OPERATOR or split_tier_id(text) is not None:
        return text
    tab = _tab_named(text)
    if tab is not None:
        return tier_id_of_tab(tab)
    return _with_agent_of(text, caller)


def _with_agent_of(text: str, caller: Caller) -> str | None:
    """`text` as a tier of the asking tab's agent when it is written as a tier without its agent (`normal`, `tiers/...`), else None."""
    if parse_tier(text) != text or not (text == DEFAULT_TIER or text.startswith(f"{TIERS_FOLDER}/")):
        return None
    parts = split_tier_id(caller.tier_id)
    return make_tier_id(parts[0], text) if parts is not None else None


def _tab_of(text: str, caller: Caller) -> str | None:
    if text == ME:
        return caller.tab_id
    return _tab_named(text)


def _tab_named(text: str) -> str | None:
    """The id of the tab `text` names: its id, else the one tab with that name."""
    if text in sessions_meta:
        return text
    named = [tab_id for tab_id, meta in sessions_meta.items() if meta.title.casefold() == text.casefold()]
    return named[0] if len(named) == 1 else None
