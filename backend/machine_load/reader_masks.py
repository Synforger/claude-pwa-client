"""Hides the heavy bundles of the machine's load from a reader the backend knows, for the load watch (`load_watch.py`)
and the notice about the bundles a child left (`child_bundles.py`). Blocking (it reads the guard's marks and may ask
the guard); callers on the event loop run it in a thread.

The reader is a tab of the backend's table, or `NOBODY` for the state file that every tab's hooks read. A tab is seen
as `tabs list` shows it to that reader (`backend/cli/hidden_tabs.py`): its place is the tier its claude was started in
(`terminal/tab_tier.py`), that tier's folder and its last conversation, read from the backend's own table where `tabs
list` reads the backend's answer. A tab that is no longer in the table cannot be judged, and its bundles are hidden.
What is hidden of a bundle is `bundle_mask.py`'s.
"""
from __future__ import annotations

from pathlib import Path

from backend._common.state import sessions_meta
from backend.cli.hidden_tabs import NOBODY, Place, Sight, ask_outward_names, hidden_name, read_areas
from backend.machine_load.bundle_mask import masked_top
from backend.terminal.runner import jsonl_path_for_session
from backend.terminal.tab_memo import tier_folder
from backend.terminal.tab_tier import tab_tier


def top_for_tab(top: list[dict], reader: str) -> list[dict]:
    """`top` as the tab `reader` may read it."""
    if reader not in sessions_meta:
        return _masked(top, mine=None, reader=None, outward_folder=None)
    return _masked(top, mine=_conversation(reader), reader=reader, outward_folder=tier_folder(reader))


def top_for_nobody(top: list[dict]) -> list[dict]:
    """`top` as a reader that has read no boundary may read it: every bundle of a tab inside a boundary is hidden."""
    return _masked(top, mine=NOBODY, reader=None, outward_folder=None)


def _masked(top: list[dict], *, mine: str | None, reader: str | None, outward_folder: Path | None) -> list[dict]:
    """`top` as the reader whose claude session is `mine` (tab `reader`, whose tier's folder `outward_folder` the
    guard's outward names are asked for) may read it. One `Sight` judges the whole round, so the guard is asked once
    per conversation and its boundary table is read once."""
    outward: dict[str, str] | None = None
    sight = Sight(mine)

    def hidden_name_of(entry: dict) -> str | None:
        nonlocal outward
        place = _place(entry["tab"])
        if place is not None and sight.is_seen(place, is_self=False):
            return None
        if outward is None:
            outward = ask_outward_names(outward_folder, mine)
        return hidden_name(outward, None if place is None else place.folder)

    return masked_top(top, own_tab=reader, hidden_name_of=hidden_name_of,
                      is_folder_hidden=lambda cwd: sight.works_unknown(Path(cwd)))


def _place(tab_id: str) -> Place | None:
    """Where the tab works, as `tabs list` judges it; None when the tab is not in the table."""
    if tab_id not in sessions_meta:
        return None
    conversation = _conversation(tab_id)
    return Place(tab_tier(tab_id), tier_folder(tab_id), conversation, read_areas(conversation) if conversation else 0)


def _conversation(tab_id: str) -> str | None:
    """The tab's last conversation, None when it has none yet."""
    record = jsonl_path_for_session(tab_id)
    return None if record is None else record.stem
