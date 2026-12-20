"""The endpoint that counts one tab's child tabs (= `tabs status`).

An agent reads it when it starts, to know how many child tabs it opened and how long the quietest one has done nothing. The counts
are made now from the tab's children and their conversation records (`backend/tab_status/`).
"""
from __future__ import annotations

import asyncio
import time

from fastapi import APIRouter, Query, Request

from backend._common.errors import raise_error
from backend._common.local_door import require_this_machine
from backend._common.state import sessions_meta
from backend.routes.child_sessions import children_of
from backend.tab_status.child_facts import read_child_facts
from backend.tab_status.status_view import children_view

router = APIRouter()


@router.get("/tab-status")
async def get_tab_status(request: Request, tab: str = Query(...)) -> dict:
    """The tab's child tabs, counted now (`backend/tab_status/status_view.py`).

    query:
        tab (str): the tab that asks
    """
    require_this_machine(request, "tab_status_local_only")
    if tab not in sessions_meta:
        raise_error(404, "session_not_found", f"タブが見つかりません: {tab}", session=tab)
    children = [sessions_meta[child] for child in children_of(tab)]
    facts = await asyncio.to_thread(read_child_facts, children)
    return {"children": children_view(facts, time.time())}
