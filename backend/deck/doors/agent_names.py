"""The names the screen writes for the agents of this machine: the first part of a tier id (`<agent id>:<tier>`) is the id the settings give an agent (`agents.<id>`), and the
screen writes its `display_name` (the id in capitals when none is set, as the settings' view says it). The other machine gives its own table (an agent id means an agent of that
machine's settings), so a row of another machine is named by that machine's table. A machine is written the same way: by the `machine_display_name` of its settings
(`machine_name` itself when none is set), the other machines' by what each gave (`peer_machine_names`). Used by `routes/deck_operator.py` and `routes/deck_peer.py`; `peer_books.py` reads the other machine's.
"""
from __future__ import annotations

from backend._common import config as _config


def agent_names() -> dict[str, str]:
    """`{agent id: the name the screen writes}` for every agent of the settings."""
    names: dict[str, str] = {}
    for agent_id, entry in _config.AGENTS.items():
        shown = entry.get("display_name") if isinstance(entry, dict) else None
        names[agent_id] = shown.strip() if isinstance(shown, str) and shown.strip() else agent_id.upper()
    return names


def machine_display_name() -> str:
    """The name the screen writes for this machine: `machine_display_name` of the settings, else `machine_name`."""
    return _config.MACHINE_DISPLAY_NAME


def machine_name_of(value: object) -> str:
    """The display name another machine gave for itself, as far as it is text; empty when a version before this gave none (the screen then writes the machine's name)."""
    return value.strip() if isinstance(value, str) else ""


def table_of(value: object) -> dict[str, str]:
    """A table of agent names another machine gave, as far as it is well formed (`{id: name}` of text); a version that gave none, or a wrong shape, gives an empty one."""
    if not isinstance(value, dict):
        return {}
    return {key: name.strip() for key, name in value.items() if isinstance(key, str) and key and isinstance(name, str) and name.strip()}
