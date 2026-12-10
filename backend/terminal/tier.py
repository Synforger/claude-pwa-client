"""What a tier is, as pure functions: the tier a value names, the folder a tier points at, and the grammar of the
tiers an agent's folders make.

A tier is the part of an agent's folder a conversation works in: `normal` for the folder itself, else pairs of a
container folder and a name below it, in one of two forms:

    tiers/<A>/tiers/<B>/…                 (= `tiers/<name>` again below a tier, at any depth)
    projects/<A>/subprojects/<B>/…        (= `subprojects/<name>` again below a project, at any depth)

A tier is in one form from end to end (= `projects/<A>/tiers/<B>` is no tier). Both forms read the same names, so
renaming an agent's folders from one to the other changes no tab's name or place in the list.

The agent's launcher decides a tab's tier and hands it to claude as the environment variable `AGENT_TIER`. Called by
`tab_tier` (reads the variable), `tab_memo` (places a memo) and the tier tabs (`backend/tier_tabs/`), which list the
tiers of an agent's folder and name their tabs.
"""

from __future__ import annotations

from pathlib import Path, PurePosixPath

#: The tier of a conversation that works in the agent's own folder
DEFAULT_TIER = "normal"
#: The forms of a tier: the folder of the agent's folder that holds the outermost tiers, and the folder of a tier that
#: holds the tiers below it. A form is read for as long as its line is here
TIER_FORMS = (
    ("tiers", "tiers"),
    ("projects", "subprojects"),
)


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


def containers_below(tier: str) -> tuple[str, ...]:
    """The folders of `tier`'s folder that hold the tiers just below it: the outermost one of each form for `normal`,
    the one of its own form for another tier, and none for a value that is no tier."""
    if tier == DEFAULT_TIER:
        return tuple(outermost for outermost, _ in TIER_FORMS)
    parts = tier.split("/")
    if len(parts) % 2 or not all(parts):
        return ()
    containers = parts[::2]
    return next(((below,) for outermost, below in TIER_FORMS
                 if containers[0] == outermost and all(container == below for container in containers[1:])), ())


def child_tier(tier: str, container: str, name: str) -> str:
    """The tier of the folder `name` in `container` of `tier`'s folder."""
    return f"{container}/{name}" if tier == DEFAULT_TIER else f"{tier}/{container}/{name}"


def parent_tier(tier: str) -> str | None:
    """The tier `tier` sits in (= one pair up: `tiers/<A>/tiers/<B>` → `tiers/<A>`, and `tiers/<A>` → `normal`), None
    for `normal`."""
    if tier == DEFAULT_TIER:
        return None
    parts = tier.split("/")
    return "/".join(parts[:-2]) if len(parts) > 2 else DEFAULT_TIER


def tier_names(tier: str) -> list[str]:
    """The names of the folders `tier` goes through, outermost first, without the containers (= none for `normal`)."""
    return [] if tier == DEFAULT_TIER else tier.split("/")[1::2]
