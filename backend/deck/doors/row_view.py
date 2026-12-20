"""A row, a line, an amount and a line of the record as the JSON the doors answer (the shapes of `contracts/schema/http-endpoints.yaml`):
enums as their words, dates as the text they are kept as. Pure. Used by every door that answers a row.
"""
from __future__ import annotations

from enum import Enum
from typing import Any, Sequence

from backend.deck.event import Event
from backend.deck.item import FIELD_NAMES, Item
from backend.deck.link import Link
from backend.deck.rules.totals import Amounts, Totals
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


def log_entry_json(entry: LogEntry) -> dict[str, Any]:
    """An entry of a row's `log.md` as the record gives it (`work_log`)."""
    return {"at": entry.at, "what": entry.what, "decided": entry.decided, "next": entry.next, "body": entry.body}
