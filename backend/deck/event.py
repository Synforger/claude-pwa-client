"""One line of the record as it is read: when, who wrote it (a kind and an id), what happened and the details.
Lines are only ever added. Read by `service/read_service.py`.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from backend.deck.vocabulary import EventKind, WriterKind


@dataclass(frozen=True, slots=True)
class Event:
    id: int
    item_id: int
    at: str
    writer_kind: WriterKind
    writer_id: str
    kind: EventKind
    payload: dict[str, Any] = field(default_factory=dict)
