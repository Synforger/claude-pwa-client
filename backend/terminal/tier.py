"""What a tier is, as pure functions: the tier a value names, the folder a tier points at, and the grammar of the
tiers an agent's folders make.

A tier is the part of an agent's folder a conversation works in: `normal` for the folder itself, else
`tiers/<A>/tiers/<B>/…` (= `tiers/<name>` again below a tier, at any depth).

The agent's launcher decides a tab's tier and hands it to claude as the environment variable `AGENT_TIER`. Called by
`tab_tier` (reads the variable), `tab_memo` (places a memo) and the tier tabs (`backend/tier_tabs/`), which list the
tiers of an agent's folder and name their tabs.
"""

from __future__ import annotations

from pathlib import Path, PurePosixPath

#: The tier of a conversation that works in the agent's own folder
DEFAULT_TIER = "normal"
#: The folder that holds the tiers just below, in the agent's own folder and in the folder of a tier
TIERS_FOLDER = "tiers"


def parse_tier(value: str | None) -> str | None:
    """The tier `value` names, or `None` when it names none (= unset, empty, absolute, or leaving the folder)."""
    if not value:
        return None
    parts = PurePosixPath(value).parts
    if value.startswith("/") or not parts or ".." in parts:
        return None
    return "/".join(parts)


def tier_path(agent_folder: Path, tier: str | None) -> Path:
    """The folder a tier points at inside `agent_folder` (= the folder itself for `normal` and for an unknown tier)."""
    if tier is None or tier == DEFAULT_TIER:
        return agent_folder
    return agent_folder / tier


def child_tier(tier: str, name: str) -> str:
    """The tier of the folder `name` just below `tier`."""
    below = f"{TIERS_FOLDER}/{name}"
    return below if tier == DEFAULT_TIER else f"{tier}/{below}"


def parent_tier(tier: str) -> str | None:
    """The tier `tier` sits in (= one pair up: `tiers/<A>/tiers/<B>` → `tiers/<A>`, and `tiers/<A>` → `normal`), None
    for `normal`."""
    if tier == DEFAULT_TIER:
        return None
    parts = tier.split("/")
    return "/".join(parts[:-2]) if len(parts) > 2 else DEFAULT_TIER


def tier_names(tier: str) -> list[str]:
    """The names of the folders `tier` goes through, outermost first, without the `tiers` between them (= none for
    `normal`)."""
    return [] if tier == DEFAULT_TIER else tier.split("/")[1::2]
