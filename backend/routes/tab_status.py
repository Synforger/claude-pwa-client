"""The endpoint that counts one tab's own tickets and child tabs (= `tabs status`).

An agent reads it when it starts, to know what it still holds. Everything is counted when it is asked: no patrol and no
kept figure. Numbers only, no title and no text (`backend/tab_status/status_view.py`).
"""
from __future__ import annotations

import asyncio
import time
from datetime import datetime, timezone

from fastapi import APIRouter, Query, Request

from backend._common.errors import raise_error
from backend._common.local_door import require_this_machine
from backend._common.state import sessions_meta
from backend.routes.child_sessions import children_of
from backend.tab_status.child_facts import read_child_facts
from backend.tab_status.status_view import children_view, tickets_view
from backend.tab_status.ticket_facts import read_ticket_facts

router = APIRouter()


@router.get("/tab-status")
async def get_tab_status(request: Request, tab: str = Query(...)) -> dict:
    """The tickets the tab holds and its child tabs, counted now (`backend/tab_status/status_view.py`).

    query:
        tab (str): the tab that asks
    """
    require_this_machine(request, "tab_status_local_only")
    if tab not in sessions_meta:
        raise_error(404, "session_not_found", f"タブが見つかりません: {tab}", session=tab)
    children = [sessions_meta[child] for child in children_of(tab)]
    (tickets, unanswered), facts = await asyncio.gather(read_ticket_facts(tab),
                                                        asyncio.to_thread(read_child_facts, children))
    return {"tickets": tickets_view(tickets, unanswered, datetime.now().date(), datetime.now(timezone.utc)),
            "children": children_view(facts, time.time())}
