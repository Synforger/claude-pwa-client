"""Which tabs a closing tier takes with it, as pure functions: a tab is in the closing tier when it works in the tier or in a
tier below it, and a tab that grew out of such a tab (a fork) goes with it. Called by `close_sequence` for the tabs it
stops, and by `tier_root` for the tier a tab names.

The tier of a tab is the one `terminal/tab_tier.py` knows. The match is by whole folders of the tier (`tiers/A` takes
`tiers/A/tiers/B`, not `tiers/A2`).
"""
from __future__ import annotations

from typing import NamedTuple

from backend.terminal.tier import DEFAULT_TIER, TIERS_FOLDER


class TabPlace(NamedTuple):
    """Where a tab works: its id, its agent, its tier (None while no claude has told it) and the tab it grew out of."""

    tab_id: str
    agent_id: str
    tier: str | None
    parent_id: str | None


def is_closable_tier(tier: str | None) -> bool:
    """Whether `tier` is a folder below the agent's own (the agent's own folder is no tier to close)."""
    return bool(tier) and tier != DEFAULT_TIER and tier.startswith(f"{TIERS_FOLDER}/")


def is_in_tier(tier: str | None, root: str) -> bool:
    """Whether `tier` is the tier `root` or one below it."""
    return tier is not None and (tier == root or tier.startswith(f"{root}/"))


def closed_below(closed_tier_ids: list[str], tier_id: str) -> int:
    """How many of the closed tiers `closed_tier_ids` are below the tier `tier_id` (ids as Deck knows them, `<agent>:<tier>`): the
    tiers closed earlier, whose folders sit in this tier's folder and whose rows stay hidden when this one is reopened."""
    return sum(1 for other in closed_tier_ids if other.startswith(f"{tier_id}/"))


def tabs_in_scope(places: list[TabPlace], agent_id: str, root: str) -> list[str]:
    """The ids of the tabs that go with the closing of the tier `root` of `agent_id`: the tabs working in it or below it, then
    the tabs that grew out of one of them (a fork or a child whose own tier is not known), in the order of `places`."""
    taken = {place.tab_id for place in places if place.agent_id == agent_id and is_in_tier(place.tier, root)}
    grew = True
    while grew:
        grew = False
        for place in places:
            if place.tab_id not in taken and place.parent_id in taken:
                taken.add(place.tab_id)
                grew = True
    return [place.tab_id for place in places if place.tab_id in taken]
