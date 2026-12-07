"""What a tier is, as pure functions: the tier a value names, the folder a tier points at, and the grammar of the
tiers an agent's folders make.

A tier is the part of an agent's folder a conversation works in: `normal` for the folder itself, else pairs of a
container folder and a name below it. The grammar has one form, with the organisation optional:

    normal
    orgs/<O>
    [orgs/<O>/]projects/<P>
    [orgs/<O>/]projects/<P>/subprojects/<S>      (= `subprojects/<S>` again below a subproject, at any depth)

So an agent without organisations keeps its projects at the root of its folder, and one with them keeps them under
each organisation; both are read the same way. The agent's launcher decides a tab's tier and hands it to claude as
the environment variable `AGENT_TIER`. Called by `tab_tier` (reads the variable), `tab_memo` (places a memo) and
the tier tabs (`backend/tier_tabs/`), which list the tiers of an agent's folder and name their tabs.
"""

from __future__ import annotations

from pathlib import Path, PurePosixPath

#: The tier of a conversation that works in the agent's own folder
DEFAULT_TIER = "normal"
#: The container folders of the grammar: an organisation, a project, and a subproject
ORGS = "orgs"
PROJECTS = "projects"
SUBPROJECTS = "subprojects"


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


def tier_steps(tier: str) -> list[tuple[str, str]] | None:
    """The (container, name) pairs of `tier`, outermost first (= `[]` for `normal`), or `None` when `tier` does not
    follow the grammar (= `orgs/O/projects/P` → `[("orgs", "O"), ("projects", "P")]`)."""
    if tier == DEFAULT_TIER:
        return []
    parts = tier.split("/")
    if len(parts) % 2 or not all(parts):
        return None
    steps = list(zip(parts[::2], parts[1::2]))
    containers = [container for container, _ in steps]
    if containers[0] == ORGS:
        containers = containers[1:]
    if containers and (containers[0] != PROJECTS or any(c != SUBPROJECTS for c in containers[1:])):
        return None
    return steps


def parent_tier(tier: str) -> str | None:
    """The tier `tier` sits in: one pair up (= `orgs/<O>/projects/<P>` → `orgs/<O>`, a subproject → the tier above
    it), `normal` for an organisation, a project at the root and a value outside the grammar, None for `normal`."""
    if tier == DEFAULT_TIER:
        return None
    steps = tier_steps(tier)
    if not steps or len(steps) == 1:
        return DEFAULT_TIER
    return _joined(steps[:-1])


def containers_below(tier: str) -> tuple[str, ...]:
    """The container folders that hold the tiers just below `tier`: organisations and projects below `normal`,
    projects below an organisation, subprojects below a project or a subproject (= none for a value outside the
    grammar)."""
    steps = tier_steps(tier)
    if steps is None:
        return ()
    if not steps:
        return (ORGS, PROJECTS)
    return (PROJECTS,) if steps[-1][0] == ORGS else (SUBPROJECTS,)


def child_tier(tier: str, container: str, name: str) -> str:
    """The tier of the folder `name` in `container` below `tier`."""
    return f"{container}/{name}" if tier == DEFAULT_TIER else f"{tier}/{container}/{name}"


def _joined(steps: list[tuple[str, str]]) -> str:
    return "/".join(f"{container}/{name}" for container, name in steps)
