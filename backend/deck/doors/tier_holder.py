"""The tab of a tier that a conversation of the operator's goes to when the tab it was about is gone, and it is always some tab while this machine
has one that can hold the book. The tiers are tried near to far, and in each step the tab a tier has before one placed (a tier tab, as `tabs open
<tier>` places it, for a tier whose agent and folder are there): the tiers the row or the bundle names; then the tiers above each of them, up to the
agent's `normal` (a tier whose agent is not started here, or whose folder lost the tier, still has its upper tiers); then the tier that holds the place
the book stands for (the deepest tier of an agent whose folder is the place or a folder above it, which is how a book with a boundary is found when
no tier it names is here); then the `normal` of the agents that can write the book (the agents whose own book it is, and all agents for a book with no
boundary). A tier that cannot read the book (`assignee_book.tier_reads_book`: its own book, or a boundary the guard says its folder reaches) is never a step, as a tab of it could not open the row it is given.
The one place that finds and places it, for a question of the operator's (`row_conversation.py`).
"""
from __future__ import annotations

import asyncio
from pathlib import Path

from backend._common.errors import raise_error
from backend.deck.book_declaration import BookDeclaration
from backend.deck.doors import notice_sender
from backend.deck.doors.assignee_book import tier_reads_book
from backend.deck.doors.tier_id import make_tier_id, split_tier_id, tiers_above
from backend.deck.rules.default_book import default_book
from backend.deck.store.book_declarations import read_declarations
from backend.terminal.tier import DEFAULT_TIER, tier_path
from backend.tier_tabs.tier_tabs import folder_tiers, place_tab, tier_agents


async def holder_tab(tier_ids: list[str], declaration: BookDeclaration, **about: object) -> str:
    """The tab of the nearest tier that has one or can have one placed: `tier_ids` (the tiers named), the tiers above them, the tier that holds the
    place of the book `declaration`, the `normal` of the agents of the book; a tier that cannot read the book is left out. `deck_no_conversation` (409, with `about`: the row) when this machine has none."""
    named = [tier_id for tier_id in dict.fromkeys(tier_ids) if split_tier_id(tier_id) is not None]
    above = [tier_id for named_id in named for tier_id in tiers_above(named_id) if tier_id not in named]
    steps = [named, list(dict.fromkeys(above)), _tier_of_place(declaration), _normals_of_book(declaration)]
    asked: dict[str, bool] = {}
    for step in steps:
        fresh = [tier_id for tier_id in dict.fromkeys(step) if tier_id not in asked]
        asked.update(zip(fresh, await asyncio.gather(*(tier_reads_book(tier_id, declaration) for tier_id in fresh))))
        readers = [tier_id for tier_id in step if asked[tier_id]]
        for tier_id in readers:
            if (tab := notice_sender.tab_for(tier_id)) is not None:
                return tab
        for tier_id in readers:
            if (placed := _place_for(tier_id)) is not None:
                return placed
    raise_error(409, "deck_no_conversation", "この帳面を書けるタブも、 タブを開けるエージェントも、 この機械にありません", book=declaration.name, **about)


def _tier_of_place(declaration: BookDeclaration) -> list[str]:
    """The one tier whose folder is the place of the book or a folder above it, the deepest of all the agents' tiers (= the one nearest to the
    place), as a list of its id; none when no tier's folder holds the place (a book whose place is outside every agent's folder)."""
    place = declaration.place.expanduser().resolve()
    nearest: tuple[int, str] | None = None
    for agent_id, config in tier_agents().items():
        agent_folder = Path(config["cwd"]).expanduser()
        for tier in folder_tiers(agent_folder):
            folder = tier_path(agent_folder, tier).resolve()
            if (folder == place or folder in place.parents) and (nearest is None or len(folder.parts) > nearest[0]):
                nearest = (len(folder.parts), make_tier_id(agent_id, tier))
    return [nearest[1]] if nearest is not None else []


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
