"""Opens the tab a row of the operator's names, so that the screen can move to its conversation at once: the answer comes as soon as the tab is
known, and a tab whose claude is asleep or not running is started in its own conversation (as a message to it would) in the background
(`routes/tab_waking.py`), which the screen shows in the conversation while it lasts (1〜2 minutes for a tab that slept long). A tab that runs is left as it is.
The one place that answers "open the tab of this row"; the operator's screen asks it when a row of "your turn" is pressed (`routes/deck_operator.py`). A tab that is gone
(a fork closed a week after its row was closed or when the row was gone, or a tab the operator closed) is refused with `deck_tab_gone`.
Used by `routes/deck_operator.py`.
"""
from __future__ import annotations

import asyncio

from backend._common.errors import raise_error
from backend._common.state import sessions_meta
from backend.routes import tab_waking
from backend.routes.agent_messages import tab_needs_wake, wake_tab


async def open_tab(tab_id: str) -> dict:
    """Open the tab. → `{ok, tab, title, was, opened, fork}` without waiting for the claude: `was` is `asleep` or `running` (a tab whose claude
    was not running and not asleep counts as `asleep`: it starts the same way), `opened` is true when a claude is being started for it (the tab is
    `waking` until it takes input), `fork` is true for a fork Deck made."""
    meta = sessions_meta.get(tab_id)
    if meta is None:
        raise_error(404, "deck_tab_gone", f"そのタブはもうありません: {tab_id}", tab=tab_id)
    needs = await asyncio.to_thread(tab_needs_wake, tab_id)
    if needs:
        tab_waking.begin(tab_id, lambda: wake_tab(tab_id))
    return {"ok": True, "tab": tab_id, "title": meta.title, "was": "asleep" if needs else "running", "opened": needs,
            "fork": meta.deck_fork is not None}
