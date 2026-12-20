"""The id Deck keeps for a tier (what `owner` and `assignee` hold, and the tier of a tab's writer): the agent's id, a colon and
the tier as the client names it (`agent_a:tiers/AP/tiers/Deck`, `agent_a:normal`). The agent is in it because two agents both have a
`normal`. Pure. Used by the mouths that make a writer or a notice's address from a tab, and by the outlook (which looks the
tier up in the table of accounts by tier). Step 5 (renaming the tiers) changes only this file.
"""
from __future__ import annotations

from backend.terminal.tier import DEFAULT_TIER, parent_tier, tier_names

SEPARATOR = ":"


def make_tier_id(agent_id: str, tier: str | None) -> str:
    """The id of `tier` (the agent's own folder for none) of the agent `agent_id`."""
    return f"{agent_id}{SEPARATOR}{tier or DEFAULT_TIER}"


def split_tier_id(text: str) -> tuple[str, str] | None:
    """`(agent id, tier)` of a tier id, None for a text that is not one."""
    agent_id, separator, tier = text.partition(SEPARATOR)
    return (agent_id, tier) if separator and agent_id and tier else None


def tiers_above(tier_id: str) -> list[str]:
    """The ids of the tiers above the tier `tier_id` in its agent's folder, the nearest first and the agent's `normal` last (none for a `normal`
    or for a text that is not a tier id)."""
    parts = split_tier_id(tier_id)
    if parts is None:
        return []
    agent_id, tier = parts
    above: list[str] = []
    while (tier := parent_tier(tier)) is not None:
        above.append(make_tier_id(agent_id, tier))
    return above


def standing_name(tier_id: str) -> str:
    """The name the standing rows of a tier are made under (`agent_a`, `agent_a AP/Deck`): short, and one for each tier."""
    parts = split_tier_id(tier_id)
    if parts is None:
        return tier_id
    agent_id, tier = parts
    names = tier_names(tier)
    return f"{agent_id} {'/'.join(names)}" if names else agent_id
