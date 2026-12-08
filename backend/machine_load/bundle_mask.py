"""Takes out of the `top` entries of the machine's load (`machine_view.py`) what their reader may not know, for
`tabs capacity` and the load watch. Touches no file and runs no command: the callers judge each tab and folder with
the judgement of `tabs list` (`backend/cli/hidden_tabs.py`) and hand the answers in.

A bundle of a tab the reader does not see in `tabs list` keeps its tab's id, its sizes, its age and whether it is
orphaned; its tier becomes `HIDDEN`, its name the name cell `tabs list` gives that tab, and its working folder and
command are left out (null), since they may hold the path or the name of the boundary. Any other bundle loses its
working folder and command when that folder lies in a boundary the reader does not know, a bundle outside the tabs also
when its folder is unknown; it keeps its name (a tab's, or the program's outside the tabs) and tier. The reader's own
tab's bundles are never hidden: a tab that has just started has not yet read the boundary it works in.
"""
from __future__ import annotations

from collections.abc import Callable

from backend.cli.hidden_tabs import HIDDEN


def masked_top(top: list[dict], *, own_tab: str | None, hidden_name_of: Callable[[dict], str | None],
               is_folder_hidden: Callable[[str], bool]) -> list[dict]:
    """`top` as the reader whose tab is `own_tab` (None: no tab) may read it. `hidden_name_of(entry)` is None when the
    reader sees the entry's tab, else the name cell to show; `is_folder_hidden(cwd)` says whether a working folder lies
    in a boundary the reader does not know."""
    masked = []
    for entry in top:
        cwd = entry["cwd"]
        if entry["outside"]:
            masked.append(hidden_entry(entry, entry["name"]) if cwd is None or is_folder_hidden(cwd) else entry)
            continue
        if own_tab is not None and entry["tab"] == own_tab:
            masked.append(entry)
            continue
        name = hidden_name_of(entry)
        if name is not None:
            masked.append(hidden_entry(entry, name))
        elif cwd is not None and is_folder_hidden(cwd):
            masked.append({**entry, "cwd": None, "command": None})
        else:
            masked.append(entry)
    return masked


def hidden_entry(entry: dict, name: str) -> dict:
    """`entry` without its working folder and command, named `name`; a tab's bundle also with its tier `HIDDEN`."""
    hidden = {**entry, "name": name, "cwd": None, "command": None}
    return hidden if entry["outside"] else {**hidden, "tier": HIDDEN}


def is_hidden_tab_entry(entry: dict) -> bool:
    """Whether `entry` is a tab's bundle whose tab was hidden from its reader (also for an entry read back from the
    state file, which may lack keys)."""
    return entry.get("outside") is False and entry.get("tier") == HIDDEN


def is_kin(entry: dict, me: str | None, my_parent: str | None) -> bool:
    """Whether `entry` is a bundle of the reader's own tab `me`, of a child of it, or of its parent `my_parent`."""
    return ((me is not None and (entry["tab"] == me or entry["parent"] == me))
            or (my_parent is not None and entry["tab"] == my_parent))
