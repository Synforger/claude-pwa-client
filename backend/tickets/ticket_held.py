"""The tickets a tab holds, as the tab asks for them (`tabs ticket mine`): every ticket that is not closed and that the index
names the tab as holder of, from this machine and from the other machine, each with what the tab may read of its title and its
last line (`heading`: only those 2 lines are judged, as `show` judges a line: a title the tab may not read is not given), the
marks that say it needs another look, whether the tab itself has written since a time and whether it may still write there
(`check_covers`). The other machine gives the same of the tickets it keeps in one answer (`relay_home.held`, which judges the
same 2 lines there); a machine without that door is read through its list and each ticket's `show`. A machine that does not
answer is named and left out; it does not stop the list. The tickets, and each machine's, are looked at at the same time,
`HELD_PARALLEL` of them at once, and the answer is what looking at them one by one gives. A stop of the backend ends the wait
(`BackendStopping`, `ticket_stop.py`). Called by `routes/tickets.py`, and by `relay_home.py` for `heading` and `within`.
"""
from __future__ import annotations

import asyncio
import logging
import urllib.parse
from collections.abc import Coroutine
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, TypeVar

from fastapi import HTTPException

from backend._common import config as _config
from backend._common import paths
from backend._internal.stop_signal import until_stop
from backend.peers.peer_call import PEER_LIST_TIMEOUT_SEC, RELAY_TIMEOUT_SEC, TICKETS_HELD_PATH, TICKETS_PATH, call_peer
from backend.routes.agent_messages import allowed_for_peer
from backend.tickets import ticket_checks, ticket_file, ticket_index, ticket_places, ticket_relay, ticket_view
from backend.tickets.ticket_index import CLOSED, ORIGIN_SELF
from backend.tickets.ticket_relay import Home

logger = logging.getLogger(__name__)

_T = TypeVar("_T")

#: How many tickets are looked at at the same time. One judges up to 2 of the guard's commands at once (its title and its last
#: line), so 4 are 8 commands, which is the cores of the Mac: 8 of them took 1.6 times what one takes alone
HELD_PARALLEL = 4
#: What a machine without the door of a tab's list answers (= its door of one ticket takes `held` for an id it does not know)
DOOR_MISSING_STATUS = 404


async def within(gate: asyncio.Semaphore, work: Coroutine[Any, Any, _T]) -> _T:
    """`work`, once the gate lets one more ticket be looked at."""
    async with gate:
        return await work


async def heading(session: str, entries: list[dict]) -> tuple[str | None, str]:
    """The title and the next step of a ticket whose lines are `entries`, as the reader whose session is `session` may read them:
    only the first line and the last line a tab wrote are judged (= what a list shows). The title is None when the reader may
    not read it; the next step is the first line of the judged text, "" when no tab wrote a line with text."""
    if not entries:
        return None, ""
    latest = ticket_view.latest_tab_line(entries)
    wanted = entries[:1] + ([latest] if latest is not None and latest is not entries[0] else [])
    seen = {id(raw): shown for raw, shown in zip(wanted, await ticket_checks.filter_for_session(session, wanted))}
    title = seen[id(entries[0])].get("title")
    step = ticket_view.first_line(seen[id(latest)].get("text")) if latest is not None else ""
    return (title if isinstance(title, str) else None), step


async def held_by(tab: str, since: str | None) -> dict:
    """The tickets the tab `tab` holds, by id, and the machines that did not answer. `since` is the time from which a line of the
    tab's own counts as written (`written_since`); without it that field is null.
    → `{"ok", "tab", "tickets": [...], "peer_unreachable": [<machine>, ...]}`."""
    today, now = datetime.now().date(), datetime.now(timezone.utc)
    gate = asyncio.Semaphore(HELD_PARALLEL)
    own = [(ticket, row) for ticket, row in sorted(ticket_index.rows().items()) if row.holder == tab and row.status != CLOSED]
    machines = [Home(name, peer) for name, peer in _config.AGENT_MESSAGE_PEERS.items() if allowed_for_peer(peer, tab)]
    local, *listed = await asyncio.gather(
        asyncio.gather(*(within(gate, _local(tab, ticket, row, since, today, now)) for ticket, row in own)),
        *(_machine(home, tab, since, today, now, gate) for home in machines))
    elsewhere = [item for items, _unreachable in listed for item in items]
    unreachable = [name for _items, name in listed if name is not None]
    return {"ok": True, "tab": tab, "tickets": [*local, *elsewhere], "peer_unreachable": unreachable}


async def _machine(home: Home, tab: str, since: str | None, today: date, now: datetime,
                   gate: asyncio.Semaphore) -> tuple[list[dict], str | None]:
    """The tickets of the tab that the machine `home` keeps, and its name when it did not answer (= then no ticket of it)."""
    try:
        return await _on_machine(home, tab, since, today, now, gate), None
    except HTTPException as error:
        logger.info("held by %s: machine %s left out: %s", tab, home.name, error.detail)
        return [], home.name


async def _may_write(tab: str, folder: Path) -> bool:
    """Whether the tab has read the place's boundary (= may add to the ticket kept there). A check that cannot run is no."""
    try:
        await ticket_checks.check_covers(tab, folder)
    except HTTPException:
        return False
    return True


async def _local(tab: str, ticket: str, row: ticket_index.IndexRow, since: str | None, today: date, now: datetime) -> dict:
    """One ticket kept on this machine. Its lines are judged for the tab only where the answer shows them (`heading`). A place
    that cannot be found now leaves the ticket without a title."""
    entries: list[dict] = []
    title, step, writable = None, "", False
    try:
        folder = await ticket_places.folder_for(row.place_key)
        entries = await asyncio.to_thread(ticket_file.read, folder, ticket)
        title, step = await heading(ticket_checks.session_of(tab), entries)
        writable = await _may_write(tab, folder)
    except HTTPException as error:
        logger.info("ticket %s held by %s listed with what could be read: %s", ticket, tab, error.detail)
    return ticket_view.held_item(ticket, status=row.status, origin=row.origin, opener=row.opener, holder=tab, due=row.due,
                                 title=title, next_step=step, last_at=ticket_view.last_tab_time(entries),
                                 written=ticket_view.written_since(entries, tab, since), writable=writable, today=today, now=now)


async def _on_machine(home: Home, tab: str, since: str | None, today: date, now: datetime,
                      gate: asyncio.Semaphore) -> list[dict]:
    """The tickets the tab holds that the other machine keeps (= outside every boundary, so the place is the one outside), as
    that machine gives them for this tab in one answer. Raises `HTTPException` when the machine does not answer."""
    query = urllib.parse.urlencode({"reader": tab, **({"since": since} if since else {})})
    reply = await until_stop(call_peer(home.name, home.peer, f"{TICKETS_HELD_PATH}?{query}", timeout=RELAY_TIMEOUT_SEC))
    if reply.status == DOOR_MISSING_STATUS:
        return await _on_older_machine(home, tab, since, today, now, gate)
    listed = reply.body.get("tickets") if reply.status == 200 else None
    if not isinstance(listed, list):
        raise HTTPException(503, detail=f"{home.name} の機械が票の一覧を返しません")
    writable = await _may_write(tab, paths.TICKETS_DIR)
    return [ticket_view.held_item(
        row["id"], status=row["status"], origin=row.get("origin") or ORIGIN_SELF, opener=str(row.get("opener", "")), holder=tab,
        due=_text(row.get("due")), title=_text(row.get("title")), next_step=_text(row.get("next")) or "",
        last_at=_text(row.get("last_at")) or "", written=_flag(row.get("written_since")), writable=writable, today=today, now=now)
        for row in listed if isinstance(row, dict) and isinstance(row.get("id"), str) and isinstance(row.get("status"), str)]


def _text(value: object) -> str | None:
    """`value` when the other machine gave a text, else None."""
    return value if isinstance(value, str) else None


def _flag(value: object) -> bool | None:
    """`value` when the other machine gave a yes or a no, else None."""
    return value if isinstance(value, bool) else None


async def _on_older_machine(home: Home, tab: str, since: str | None, today: date, now: datetime,
                            gate: asyncio.Semaphore) -> list[dict]:
    """The tickets the tab holds that a machine without the door of a tab's list keeps, read through its list and each ticket's
    `show`, which judges every line there. Kept while a machine may run a version from before that door. The list names the
    holder as this machine reads it, a bare id for a tab here. Raises `HTTPException` when the machine does not answer."""
    reply = await until_stop(call_peer(home.name, home.peer, TICKETS_PATH, timeout=PEER_LIST_TIMEOUT_SEC))
    listed = reply.body.get("tickets") if reply.status == 200 else None
    if not isinstance(listed, list):
        raise HTTPException(503, detail=f"{home.name} の機械が票の一覧を返しません")
    writable = await _may_write(tab, paths.TICKETS_DIR)
    rows = [row for row in listed if isinstance(row, dict) and row.get("holder") == tab
            and row.get("status") not in (None, CLOSED) and isinstance(row.get("id"), str)]
    shown = await asyncio.gather(*(within(gate, ticket_relay.show(home, tab, row["id"])) for row in rows))
    items = []
    for row, answer in zip(rows, shown):
        entries = answer.get("entries") if isinstance(answer.get("entries"), list) else []
        latest = ticket_view.latest_tab_line(entries)
        title = entries[0].get("title") if entries else None
        items.append(ticket_view.held_item(
            row["id"], status=row["status"], origin=row.get("origin") or ORIGIN_SELF, opener=str(row.get("opener", "")),
            holder=tab, due=row["due"] if isinstance(row.get("due"), str) else None,
            title=title if isinstance(title, str) else None,
            next_step=ticket_view.first_line(latest.get("text")) if latest is not None else "",
            last_at=ticket_view.last_tab_time(entries), written=ticket_view.written_since(entries, tab, since),
            writable=writable, today=today, now=now))
    return items
