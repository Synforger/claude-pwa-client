"""The tickets of any tab that wait for the operator, as `GET /tab-status` answers them: how many, how many the asking tab may
not read, and the one among the others that has waited longest. Also what of a ticket's lines that takes: the question the
wait started with and the name of the tab that holds it. Pure: no file, no tab, no clock (= the caller passes the time). A
ticket that could not be read or judged is counted apart, and only a ticket the tab may read is ever named.

Used by `routes/tab_status.py` with what `operator_facts.py` read.
"""
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime

from backend.tickets import ticket_entry, ticket_view

#: What stands for the holder's name of a ticket no tab holds
NO_HOLDER = "持ち主なし"


@dataclass(frozen=True)
class OperatorTicket:
    """One ticket that waits for the operator. `readable` is whether the asking tab may read it, None when that could not be
    found out. `asked_at` is the time of the question the wait started with (None when not read) and `holder` the name of the
    tab that holds it. The last two are given only for a ticket the tab may read."""
    ticket: str
    readable: bool | None
    asked_at: str | None = None
    holder: str | None = None


def waiting_since(entries: Sequence[dict]) -> dict | None:
    """The `asked` line the wait started with: the first one after the operator's last answer (= asking again while waiting
    does not start the wait anew). None when no question waits."""
    first = None
    for entry in entries:
        if entry.get("kind") == ticket_entry.ANSWERED:
            first = None
        elif entry.get("kind") == ticket_entry.ASKED and first is None:
            first = entry
    return first


def holder_writer(holder: str, entries: Sequence[dict]) -> tuple[str, str]:
    """The name and tier of the tab `holder` as the lines it wrote have them (= its last one). A tab that wrote none is named
    by its id, with no tier; `NO_HOLDER` when no tab holds the ticket."""
    if not holder:
        return NO_HOLDER, ""
    for entry in reversed(entries):
        if entry.get("tab") == holder and entry.get("tab_title"):
            return str(entry["tab_title"]), str(entry.get("tier") or "")
    return holder, ""


def operator_tickets_view(tickets: Sequence[OperatorTicket], unanswered: Sequence[str], now: datetime) -> dict:
    """`outside` counts the tickets the tab may not read and `unread` those it is not known about, or whose time of asking is
    not known: neither can be the `oldest`, which is None when no ticket can. `unanswered` names the machines whose tickets
    are missing from the counts because they did not answer."""
    timed = [(asked, item) for item in tickets
             if item.readable and (asked := ticket_view.parse_time(item.asked_at)) is not None]
    outside = sum(1 for item in tickets if item.readable is False)
    oldest = None
    if timed:
        asked, item = min(timed, key=lambda pair: (pair[0], pair[1].ticket))
        oldest = {"id": item.ticket, "holder": item.holder, "waited_sec": max(0, int((now - asked).total_seconds()))}
    return {"waiting": len(tickets), "outside": outside, "unread": len(tickets) - outside - len(timed), "oldest": oldest,
            "unanswered": list(unanswered)}
