"""The endpoint that counts one tab's own tickets and child tabs, and the tickets of every tab that wait for the operator
(= `tabs status`).

An agent reads it when it starts, to know what it still holds and whether the operator is being waited on. What this
machine keeps is counted when it is asked; the other machine's tickets come from the list the patrol got from it last
(`ticket_peer_count.py`), so an answer never waits for that machine. No title and no text: besides numbers it names one
waiting ticket the tab may read, by its id and its holder (`backend/tab_status/`).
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
from backend.tab_status.operator_facts import read_operator_tickets
from backend.tab_status.operator_view import operator_tickets_view
from backend.tab_status.status_view import children_view, tickets_view
from backend.tab_status.ticket_facts import machine_lists, read_ticket_facts

router = APIRouter()


@router.get("/tab-status")
async def get_tab_status(request: Request, tab: str = Query(...)) -> dict:
    """The tickets the tab holds, the tickets of any tab that wait for the operator and the tab's child tabs, counted now
    (`backend/tab_status/status_view.py`, `operator_view.py`).

    query:
        tab (str): the tab that asks
    """
    require_this_machine(request, "tab_status_local_only")
    if tab not in sessions_meta:
        raise_error(404, "session_not_found", f"タブが見つかりません: {tab}", session=tab)
    children = [sessions_meta[child] for child in children_of(tab)]
    machines = machine_lists(tab)
    (tickets, unanswered), (waiting, missing), facts = await asyncio.gather(
        read_ticket_facts(tab, machines), read_operator_tickets(tab, machines),
        asyncio.to_thread(read_child_facts, children))
    return {"tickets": tickets_view(tickets, unanswered, datetime.now().date(), datetime.now(timezone.utc)),
            "operator_tickets": operator_tickets_view(waiting, missing, datetime.now(timezone.utc)),
            "children": children_view(facts, time.time())}
