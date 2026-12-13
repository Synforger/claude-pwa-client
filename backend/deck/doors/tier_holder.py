"""The tab of a tier that a conversation of the operator's goes to when the tab it was about is gone, and it is always some tab while this machine
has one that can hold the book. The tiers are tried near to far, and in each step the tab a tier has before one placed (a tier tab, as `tabs open
<tier>` places it, for a tier whose agent and folder are there): the tiers the row or the bundle names; then the tiers above each of them, up to the
agent's `normal` (a tier whose agent is not started here, or whose folder lost the tier, still has its upper tiers); then the `normal` of the agents
that can write the book (the agents whose own book it is, and all agents for a book with no boundary). The one place that finds and places it, for a
question of the operator's (`row_conversation.py`) and for a proposal (`proposal_conversation.py`).
"""
from __future__ import annotations

from pathlib import Path

from backend._common.errors import raise_error
from backend.deck.book_declaration import BookDeclaration
from backend.deck.doors import notice_sender
from backend.deck.doors.tier_id import make_tier_id, split_tier_id, tiers_above
from backend.deck.rules.default_book import default_book
from backend.deck.store.book_declarations import read_declarations
from backend.terminal.tier import DEFAULT_TIER
from backend.tier_tabs.tier_tabs import folder_tiers, place_tab, tier_agents


def holder_tab(tier_ids: list[str], declaration: BookDeclaration, **about: object) -> str:
    """The tab of the nearest tier that has one or can have one placed: `tier_ids` (the tiers named), the tiers above them, the `normal` of the
    agents of the book `declaration`. `deck_no_conversation` (409, with `about`: the row or the proposal) when this machine has none."""
    named = [tier_id for tier_id in dict.fromkeys(tier_ids) if split_tier_id(tier_id) is not None]
    above = [tier_id for named_id in named for tier_id in tiers_above(named_id) if tier_id not in named]
    steps = [named, list(dict.fromkeys(above)), _normals_of_book(declaration)]
    for step in steps:
        for tier_id in step:
            if (tab := notice_sender.tab_for(tier_id)) is not None:
                return tab
        for tier_id in step:
            if (placed := _place_for(tier_id)) is not None:
                return placed
    raise_error(409, "deck_no_conversation", "この帳面を書けるタブも、 タブを開けるエージェントも、 この機械にありません", book=declaration.name, **about)


def _normals_of_book(declaration: BookDeclaration) -> list[str]:
    """The `normal` tier ids of the agents that start tabs here and can write the book: the agents whose own book it is first, then (for a book
    with no boundary, which every tab reads) the others."""
    declared = read_declarations()
    own: list[str] = []
    others: list[str] = []
    for agent_id, config in tier_agents().items():
        if default_book(declared, Path(config["cwd"]).expanduser()) == declaration.name:
            own.append(make_tier_id(agent_id, DEFAULT_TIER))
        elif declaration.boundary is None:
            others.append(make_tier_id(agent_id, DEFAULT_TIER))
    return own + others


def _place_for(tier_id: str) -> str | None:
    """Place the tab of the tier `tier_id` names, None when the agent or the folder of the tier is not there."""
    agent_id, tier = split_tier_id(tier_id)
    config = tier_agents().get(agent_id)
    if config is None or tier not in folder_tiers(Path(config["cwd"]).expanduser()):
        return None
    return place_tab(agent_id, tier).id
