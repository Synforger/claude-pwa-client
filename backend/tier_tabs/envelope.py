"""The first message of a tier tab and the tab's name, as pure functions. Called by `tier_tabs`.

A tier tab is a tab the backend places for one tier of an agent (= `normal`, or a folder of the agent in the grammar
of `terminal/tier.py`). Its claude starts with an envelope the backend writes, not words of the
operator: the fixed first line (`TAB_OPEN_OPENING`) tells claude and the tools that read the terminal's
input apart from a typed message, and the `tier=` line inside the block is what the agent's launcher reads
to start in that tier (= the same shape as `<session-rollover phase="start">` and `<child-start>`).
"""

from __future__ import annotations

from collections.abc import Sequence

from backend.jsonl.jsonl_predicates import TAB_OPEN_OPENING
from backend.terminal.tier import tier_names

TAG = "tab-open"
#: Joins the names of a tier's folders in the name earlier versions gave a tab (= the same mark the operator's tab names
#: use). `earlier_tab_name` writes it so that the tabs still named so can be found
NAME_JOINER = "・"


def envelope(tier: str, lines: Sequence[str] = ()) -> str:
    """The first message that starts the claude of a tab in `tier`. `lines` follow the tier inside the block (= what
    a child tab's envelope says of the child, `backend/_common/child_role.py`)."""
    body = "\n".join([f"tier={tier}", *lines])
    return f"{TAB_OPEN_OPENING}\n<{TAG}>\n{body}\n</{TAG}>"


def tab_name(tier: str, agent_name: str) -> str:
    """The name of the tab placed for `tier`: the agent's name for `normal`, else the name of the tier's own folder, the
    lowest one (= `music`, `demo`). The list shows a tab under the folders of its tiers, so the names above it are not
    repeated."""
    return (tier_names(tier) or [agent_name])[-1]


def earlier_tab_name(tier: str, agent_name: str) -> str:
    """The name earlier versions gave the tab placed for `tier`: the names of the tier's folders joined, outermost
    first (= `music`, `music・demo`). A tab that still has it was never renamed by a person."""
    return NAME_JOINER.join(tier_names(tier)) or agent_name
