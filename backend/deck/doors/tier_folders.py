"""The folders of a tier on this machine: the folder of the agent it belongs to and the folder of the tier itself. A text that is not a tier id, an agent
or a tier folder that is not here gives none. Used by `doors/assignee_book.py` (which book a tier reads) and `doors/work_door.py` (where a row writes).
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from backend.deck.doors.tier_id import split_tier_id
from backend.terminal.tier import tier_path
from backend.tier_tabs.tier_tabs import folder_tiers, tier_agents


@dataclass(frozen=True, slots=True)
class TierFolders:
    agent_folder: Path
    tier_folder: Path


def agent_folder_of(agent_id: str) -> Path | None:
    """The folder of the agent `agent_id` on this machine, None for an agent that is not here."""
    config = tier_agents().get(agent_id)
    return Path(config["cwd"]).expanduser() if config is not None else None


def folders_of_tier(tier_id: str) -> TierFolders | None:
    """The folders of the tier `tier_id`, None when `tier_id` is not a tier id or its agent or folder is not on this machine."""
    parts = split_tier_id(tier_id)
    if parts is None:
        return None
    agent_id, tier = parts
    agent_folder = agent_folder_of(agent_id)
    if agent_folder is None:
        return None
    return TierFolders(agent_folder, tier_path(agent_folder, tier)) if tier in folder_tiers(agent_folder) else None
