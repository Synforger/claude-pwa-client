"""The tab of a tier that a conversation of the operator's goes to when the tab it was about is gone: the tab of the first of the tiers that
has one, else one placed (a tier tab, as `tabs open <tier>` places it) for the first of them whose agent and folder are there. The one
place that finds and places it, for a question of the operator's (`row_conversation.py`) and for a proposal (`proposal_conversation.py`).
"""
from __future__ import annotations

from pathlib import Path

from backend._common.errors import raise_error
from backend.deck.doors import notice_sender
from backend.deck.doors.tier_id import split_tier_id
from backend.tier_tabs.tier_tabs import folder_tiers, place_tab, tier_agents


def holder_tab(tier_ids: list[str], **about: object) -> str:
    """The tab of the first tier of `tier_ids` that has one, else a tab placed for the first that can have one. `deck_no_conversation`
    (409, with `about` in its parameters: the row or the proposal) when no tier has a tab and none can be placed."""
    for tier_id in tier_ids:
        if (tab := notice_sender.tab_for(tier_id)) is not None:
            return tab
    for tier_id in tier_ids:
        if (placed := _place_for(tier_id)) is not None:
            return placed
    raise_error(409, "deck_no_conversation", "これを持つタブがなく、 開ける段もありません", **about)


def _place_for(tier_id: str) -> str | None:
    """Place the tab of the tier `tier_id` names, None when the agent or the folder of the tier is not there."""
    agent_id, tier = split_tier_id(tier_id)
    config = tier_agents().get(agent_id)
    if config is None or tier not in folder_tiers(Path(config["cwd"]).expanduser()):
        return None
    return place_tab(agent_id, tier).id
