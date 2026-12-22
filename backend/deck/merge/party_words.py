"""How an agent's id is written after the move: the head of a tier id (`old:tiers/X` → `new:tiers/X`), the head of the name a standing row's key is
made under (`project:daily:old AP/Deck` → `project:daily:new AP/Deck`), and the tier ids a record line holds. Pure. Used by `merge_plan.py` for the rows
of both books, by `merge_rows.py` for the lines of the record and by `destination_rewrite.py`.
"""
from __future__ import annotations

import re
from typing import Any, Mapping

SEPARATOR = ":"
#: The words of a record line that hold a tier id: the tier that wrote, and the two sides of a change of the owner or the assignee (`store/event_log.py` turns the same).
TIER_WORD = "by_tier"
TIER_CHANGES = ("owner", "assignee")
#: What stands before the name of a standing row's tab in its key, and between the agent's id and the folder names in that name
STANDING_KEY_HEADS = ("project:daily:", "task:waiting:")
STANDING_NAME_SEPARATOR = " "


#: The id a tab has (`ses_` and 12 lowercase hex digits: `_new_session_id` of `backend/_common/state.py`, read by `cli_spool/spool_keep.py` the same way)
TAB_ID = re.compile(r"^ses_[0-9a-f]{12}$")


def mark_tab(value: str | None, machine: str) -> str | None:
    """`<machine>:<tab id>` when `value` is the id of a tab (how a row written through the other machine records its tab); a tier id, `operator`, a person's name, the
    writers of Deck's own looks and an id that already names a machine stay as they are."""
    return f"{machine}{SEPARATOR}{value}" if value and TAB_ID.match(value) else value


def rewrite_party(value: str | None, agent_ids: Mapping[str, str]) -> str | None:
    """`value` with the id of its agent written as it is now when it is a tier id of an agent in `agent_ids`; any other text (`operator`, a tab's id, a person's name) as it is."""
    if not value:
        return value
    agent_id, separator, tier = value.partition(SEPARATOR)
    if not separator or not tier or agent_id not in agent_ids:
        return value
    return f"{agent_ids[agent_id]}{SEPARATOR}{tier}"


def rewrite_standing_key(key: str | None, agent_ids: Mapping[str, str]) -> str | None:
    """The key of a standing row with the agent's id in the name of its tab written as it is now (`goal:daily` and every key with no agent in it stay)."""
    if not key:
        return key
    for head in STANDING_KEY_HEADS:
        if key.startswith(head):
            name = key[len(head):]
            agent_id, space, rest = name.partition(STANDING_NAME_SEPARATOR)
            if agent_id in agent_ids:
                return f"{head}{agent_ids[agent_id]}{space}{rest}"
    return key


def rewrite_record_parties(payload: dict[str, Any], agent_ids: Mapping[str, str]) -> dict[str, Any]:
    """`payload` of a record line with the tier ids it holds written as they are now (`by_tier` and the two sides of an owner or assignee change)."""
    turned = dict(payload)
    if isinstance(turned.get(TIER_WORD), str):
        turned[TIER_WORD] = rewrite_party(turned[TIER_WORD], agent_ids)
    for name in TIER_CHANGES:
        change = turned.get(name)
        if isinstance(change, dict):
            turned[name] = {side: rewrite_party(value, agent_ids) if isinstance(value, str) else value for side, value in change.items()}
    return turned
