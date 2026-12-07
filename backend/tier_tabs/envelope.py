"""The first message of a tier tab and the tab's name, as pure functions. Called by `tier_tabs`.

A tier tab is a tab the backend places for one tier of an agent (= `normal`, `orgs/<O>`, `[orgs/<O>/]projects/<P>`,
and `subprojects/<S>` below a project or a subproject at any depth; the grammar is `terminal/tier.py`). Its claude
starts with an envelope the backend writes, not words of the
operator: the fixed first line (`TAB_OPEN_OPENING`) tells claude and the tools that read the terminal's
input apart from a typed message, and the `tier=` line inside the block is what the agent's launcher reads
to start in that tier (= the same shape as `<session-rollover phase="start">` and `<child-start>`).
"""

from __future__ import annotations

from collections.abc import Sequence

from backend.jsonl.jsonl_predicates import TAB_OPEN_OPENING
from backend.terminal.tier import tier_steps

TAG = "tab-open"
#: Joins the outermost name and the tier's own name in a tab's name (= the same mark the operator's tab names use)
NAME_JOINER = "・"


def envelope(tier: str, lines: Sequence[str] = ()) -> str:
    """The first message that starts the claude of a tab in `tier`. `lines` follow the tier inside the block (= what
    a child tab's envelope says of the child, `backend/_common/child_role.py`)."""
    body = "\n".join([f"tier={tier}", *lines])
    return f"{TAB_OPEN_OPENING}\n<{TAG}>\n{body}\n</{TAG}>"


def tab_name(tier: str, agent_name: str) -> str:
    """The name of the tab placed for `tier`: the agent's name for `normal`, the organisation's or the root project's
    name for that tier itself, and below it that name joined with the tier's own folder name, however deep the tier
    is (= `org-a`, `org-a・proj`, `org-a・sub`, `music・demo`). The list already puts the tab in the folder of that
    outermost name, so the steps between are left out."""
    names = [name for _, name in tier_steps(tier) or []]
    if not names:
        return agent_name
    return names[0] if len(names) == 1 else NAME_JOINER.join((names[0], names[-1]))
