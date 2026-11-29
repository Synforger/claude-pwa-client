"""What an agent of the configuration is for, judged from the configuration alone.

Read by the agents view (`routes/accounts.py`), the tabs of tiers (`tier_tabs/tier_tabs.py`) and the language of a
tab's prose (`_common/state.py`).
"""
from __future__ import annotations

from collections.abc import Mapping


def child_agent_ids(agents: Mapping[str, dict]) -> set[str]:
    """The agents another agent names as its `child_agent`. An agent that names itself is not one of them."""
    return {cfg["child_agent"] for name, cfg in agents.items() if cfg.get("child_agent") not in (None, "", name)}


def is_offered_for_new_tab(name: str, cfg: dict, child_ids: set[str]) -> bool:
    """Whether a person starts conversations with the agent: not one for child tabs, and not one a program asks."""
    return name not in child_ids and cfg.get("ask") is not True


def is_asked_by_program(name: str, cfg: dict, child_ids: set[str]) -> bool:
    """Whether the agent's tabs are there for a program to ask: one with `ask`, that opens no child tabs."""
    return name not in child_ids and cfg.get("ask") is True
