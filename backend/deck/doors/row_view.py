"""A row, a line, an amount and a line of the record as the JSON the doors answer (the shapes of `contracts/schema/http-endpoints.yaml`):
enums as their words, dates as the text they are kept as. Pure. Used by every door that answers a row.
"""
from __future__ import annotations

from enum import Enum
from typing import Any, Sequence

from backend.deck.event import Event
from backend.deck.item import FIELD_NAMES, Item
from backend.deck.link import Link
from backend.deck.rules.due_follows import EVENT_KIND, OPERATOR_FOLLOW, Follow, parse_follow
from backend.deck.rules.totals import Amounts, Totals
from backend.deck.rules.why_of import why_of
from backend.deck.rules.work_log import LogEntry
from backend.deck.vocabulary import Mark


def row_json(book: str, item: Item, labels: Sequence[str] = (), marks: Sequence[Mark] = (), rank: int | None = None,
             done_at: str | None = None) -> dict[str, Any]:
    """The row with every field, and the book, labels, marks, place in the one order and the time the record moved it into done."""
    values: dict[str, Any] = {name: getattr(item, name) for name in FIELD_NAMES}
    for name, value in values.items():
        if isinstance(value, Enum):
            values[name] = value.value
    values["candidates"] = list(item.candidates)
    values["outcomes"] = list(item.outcomes)
    return {**values, "book": book, "labels": list(labels), "marks": [mark.value for mark in marks], "rank": rank,
            "done_at": done_at}


def why_json(item: Item, by_id: dict[int | None, Item], *, company_book: bool) -> dict[str, Any]:
    """The why of the row as shown (`rules/why_of.py`): its origin, purpose and whom it is for, taken from the row above for a task or a request that holds none (`from_above` names which)."""
    above: list[Item] = []
    parent_id = item.parent_id
    while parent_id is not None and parent_id in by_id and len(above) < len(by_id):
        above.append(by_id[parent_id])
        parent_id = by_id[parent_id].parent_id
    why = why_of(item, above, company_book=company_book)
    return {"origin": why.origin, "purpose": why.purpose, "for_whom": why.for_whom, "from_above": list(why.from_above),
            "for_whom_is_operator": why.for_whom_is_operator}


def follow_json(item: Item, by_id: dict[int | None, Item], event_titles: dict[str, str]) -> dict[str, Any] | None:
    """What the due day of the row is fitted to, as the screens show it: `{kind, target, title}` (`title` is the title of the row or the event the day follows, None for the operator's word or a target that is gone); None for a due day that is only an estimate."""
    found = parse_follow(item.due_follows)
    if not isinstance(found, Follow):
        return None
    if found.kind == EVENT_KIND:
        title = event_titles.get(found.target)
    elif found.kind == OPERATOR_FOLLOW:
        title = None
    else:
        row = by_id.get(int(found.target))
        title = row.title if row is not None else None
    return {"kind": found.kind, "target": found.target or None, "title": title}


def amounts_json(amounts: Amounts | None) -> dict[str, float] | None:
    return None if amounts is None else {"head_pct": amounts.head_pct, "children_pct": amounts.children_pct, "hours": amounts.hours}


def totals_json(totals: Totals) -> dict[str, Any]:
    return {"estimate": amounts_json(totals.estimate), "actual": amounts_json(totals.actual)}


def link_json(link: Link) -> dict[str, Any]:
    return {"id": link.id, "kind": link.kind.value, "item_id": link.item_id, "other_id": link.other_id,
            "external_db": link.external_db}


def event_json(event: Event) -> dict[str, Any]:
    return {"id": event.id, "at": event.at, "writer_kind": event.writer_kind.value, "writer_id": event.writer_id,
            "kind": event.kind.value, "payload": event.payload}


def note_json(event: Event) -> dict[str, Any]:
    """An entry of the work done on a row, as the record gives it (a `logged` line): when, who wrote it, what happened, what was decided, the next step."""
    return {"at": event.at, "writer_id": event.writer_id, "what": event.payload.get("what"), "decided": event.payload.get("decided"), "next": event.payload.get("next")}


def log_entry_json(entry: LogEntry) -> dict[str, Any]:
    """An entry of a row's `log.md` as the record gives it (`work_log`)."""
    return {"at": entry.at, "what": entry.what, "decided": entry.decided, "next": entry.next, "body": entry.body}
