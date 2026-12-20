"""The tier a closing names: from the tab the operator points at, the agent and tier it is the tab of, the id Deck knows the
tier by, and the folder as the guard's script wants it (from the platform root). Called by `close_sequence`.

A tab names a tier only when it is the tab placed for that tier (`tier_tab`): a tab that merely works there, or a child,
is not the tier's tab, and closing a tier by pointing at one would be a slip. Raises the refusals of the door.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from backend._common.errors import raise_error
from backend._common.paths import PLATFORM_ROOT
from backend._common.state import SessionDef, sessions_meta
from backend.deck.doors.tier_id import make_tier_id
from backend.routes.agent_messages import resolve_receiver
from backend.terminal.tier import tier_path
from backend.tier_close.tier_scope import is_closable_tier


@dataclass(frozen=True)
class TierRoot:
    """The tier to close: its agent, the tier as the client names it, Deck's id for it, the tab placed for it, the tab's title
    (what the list shows), the folder from the platform root, and the folder's own path."""

    agent_id: str
    tier: str
    tier_id: str
    tab_id: str
    title: str
    folder: str
    absolute: Path


def tier_root_of(tab: str) -> TierRoot:
    """The tier whose tab is `tab` (an id or a title). 404 for an unknown tab, 409 for a tab that is not placed for a tier or whose
    tier cannot be closed."""
    meta: SessionDef = sessions_meta[resolve_receiver(tab)]
    tier = meta.tier_tab
    if tier is None:
        raise_error(409, "tier_close_not_tier_tab", "段のために置いたタブを指してください (子のタブや、 段で働くだけのタブでは閉じられません)")
    if not is_closable_tier(tier):
        raise_error(409, "tier_close_not_a_tier", "エージェント自身の folder は段として閉じられません")
    return TierRoot(agent_id=meta.agent_id, tier=tier, tier_id=make_tier_id(meta.agent_id, tier), tab_id=meta.id,
                    title=meta.title, folder=folder_from_platform_root(meta.agent_id, tier),
                    absolute=_absolute(meta.agent_id, tier))


def _absolute(agent_id: str, tier: str) -> Path:
    from backend._common.config import AGENTS  # noqa: PLC0415 - read when used, as the configuration may change
    return tier_path(Path(AGENTS[agent_id]["cwd"]).expanduser(), tier)


def folder_from_platform_root(agent_id: str, tier: str) -> str:
    """The folder of `tier` of `agent_id`, from the platform root (`agents/<agent>/tiers/…`); the folder as the configuration
    writes it when it is not under the root."""
    folder = _absolute(agent_id, tier)
    if PLATFORM_ROOT is not None:
        try:
            return str(folder.resolve().relative_to(PLATFORM_ROOT.resolve()))
        except ValueError:
            return str(folder)
    return str(folder)
