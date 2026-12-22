"""The call of a door, as it is carried to the machine that keeps the book: the method, the path, the query and the body of the request, the book it is for.

`call_of` reads it from the request the door was called with; where the call names no book in its path, the book of the declaration is written into the query (a door that reads
`book`) or the body (a door whose body has a `book`), so that the other machine does not choose its own default. `payload` is what goes in the body of `POST /agent-messages/deck/relay`.
Used by `relay_route.py` and `relay_join.py`.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, get_args

from fastapi import Request
from fastapi.routing import APIRoute

BOOK = "book"
#: The methods that only read: a read always names its book in the query, so the machine that keeps it can tell which book the call is for.
READ_METHODS = ("GET", "HEAD")


@dataclass(frozen=True, slots=True)
class RelayCall:
    book: str
    method: str
    path: str
    query: dict[str, str]
    body: Any

    def payload(self, relay_id: str, caller: dict[str, Any], operator_words: dict[str, str] | None) -> dict[str, Any]:
        return {"relay_id": relay_id, "book": self.book, "method": self.method, "path": self.path, "query": self.query, "body": self.body,
                "caller": caller, "operator_words": operator_words}

    def for_book(self, book: str) -> RelayCall:
        """The same read, for another book (the doors that read several books ask once for each)."""
        return RelayCall(book, self.method, self.path, {**self.query, BOOK: book}, self.body)


def _route_reads_book(route: APIRoute) -> bool:
    return any(param.name == BOOK for param in route.dependant.query_params)


def _body_takes_book(route: APIRoute) -> bool:
    """Whether the model of the door's body has a `book` field (a body that may be left out is `Model | None`)."""
    field = route.body_field
    if field is None:
        return False
    annotation = field.field_info.annotation
    return any(BOOK in getattr(kind, "model_fields", {}) for kind in (annotation, *get_args(annotation)))


async def call_of(request: Request, route: APIRoute, book: str) -> RelayCall:
    """The call `request` is, for the book `book`."""
    raw = await request.body()
    body = json.loads(raw) if raw.strip() else None
    query = dict(request.query_params)
    if _route_reads_book(route) or request.method in READ_METHODS:
        query[BOOK] = book
    if isinstance(body, dict) and (BOOK in body or _body_takes_book(route)):
        body = {**body, BOOK: book}
    return RelayCall(book, request.method, request.url.path, query, body)
