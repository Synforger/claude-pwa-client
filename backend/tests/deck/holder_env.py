"""Helpers of the tests that look for the tab a conversation of the operator's goes to when the tab a thing was about is gone (`tier_holder.py`): an
agent's folder tree, a book that stands in it, the tabs of its tiers, and the placing of a closed tier's tab. Used by `test_row_conversation.py`."""
from __future__ import annotations

from pathlib import Path

from backend._common.state import SessionDef
from backend.deck.doors import tier_holder
from backend.tests.deck.deck_env import AGENT, DECK_TIER

#: The tier of the agent's tree that a book with a boundary stands in (two tiers down, as a company's folder sits in the agent's tree)
PLACE_TIER = "tiers/Company/tiers/Sales"


def record_placing(deck_env, monkeypatch) -> list[tuple[str, str]]:
    """The tab of a tier that was closed is placed by a list: what was asked to be placed (agent, tier) is the list returned."""
    placed: list[tuple[str, str]] = []

    def place(agent_id: str, tier: str) -> SessionDef:
        placed.append((agent_id, tier))
        meta = SessionDef(id="ses_placed", agent_id=agent_id, title="placed", created_at=0, tier=tier, tier_tab=tier)
        deck_env.tabs[meta.id] = meta
        return meta

    monkeypatch.setattr(tier_holder, "place_tab", place)
    return placed


def agent_tree(deck_env, monkeypatch) -> Path:
    """The agent's own folder on disk, with the tiers `tiers/AP/tiers/Deck`, `tiers/Company` and `PLACE_TIER`, as the one agent of this machine."""
    folder = deck_env.root / "agent_tree"
    for tier in (DECK_TIER, PLACE_TIER):
        (folder / tier).mkdir(parents=True)
    monkeypatch.setattr(tier_holder, "tier_agents", lambda: {AGENT: {"cwd": str(folder)}})
    return folder


def stand_book_in(deck_env, place: Path) -> str:
    """Declare the book `hub`, a book with a boundary that stands for the folder `place` as a company's book stands in its folder, over the file of
    the book `personal` (so the rows the tests make are in it). → its name. The agent of this machine is not in its boundary, and `personal` is
    its own book."""
    (deck_env.root / "books" / "hub.txt").write_text(f"hub {deck_env.root / 'state' / 'personal.sqlite'} {place} hub\n")
    return "hub"


def put_tab_in_tier(deck_env, tab_id: str, tier: str) -> None:
    """A tab of the agent that works in `tier`."""
    deck_env.tabs[tab_id] = SessionDef(id=tab_id, agent_id=AGENT, title=tab_id, created_at=0, tier=tier)
