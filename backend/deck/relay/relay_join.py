"""A door that reads several books, joined with the same door of the machine that keeps some of them.

The door answers for the books it keeps here as before; for each book of `remotes` (the books of the read that the other machine keeps) the same door is called on that machine for that
book, once for each, and the answers are put in by the merge of the door (`relay_merge.py`). A machine that does not answer (`deck_book_unreachable`), or whose version has no door
(`deck_peer_version_old`), leaves its books out and is named in `unreachable_books`: `[{book, machine, why, last_seen}]`, which the screen says in one line; the answer is the rest.
What the other machine's door refuses is raised here as it refused. A read that names no book of the other machine is answered as it was (no `unreachable_books`).
Used by `routes/deck.py` and `routes/deck_operator.py`.
"""
from __future__ import annotations

import asyncio
from typing import Any, Callable

from fastapi import HTTPException, Request
from fastapi.routing import APIRoute

from backend._common import config as _config
from backend.deck.book_declaration import RemoteBook
from backend.deck.doors.caller import Caller
from backend.deck.relay.relay_call import RelayCall, call_of
from backend.deck.relay.relay_send import carry

#: The codes of a refusal that mean the books are not there to be read for now, not that the read is wrong.
UNREACHABLE = "deck_book_unreachable"
VERSION_OLD = "deck_peer_version_old"
#: What `why` says for a machine that answers but has no door for the read (as `peer_books.NOT_GIVEN`).
NOT_GIVEN = "not_given"


def _caller_json(caller: Caller | None) -> dict[str, Any]:
    return {"tab": caller.tab_id if caller else None, "tier": caller.tier_id if caller else None, "machine": _config.MACHINE_NAME}


def _unreachable_of(remote: RemoteBook, error: HTTPException) -> dict[str, Any] | None:
    detail = error.detail if isinstance(error.detail, dict) else {}
    if detail.get("code") == UNREACHABLE:
        params = detail.get("params") or {}
        return {"book": remote.name, "machine": remote.machine, "why": params.get("why"), "last_seen": params.get("last_seen")}
    if detail.get("code") == VERSION_OLD:
        return {"book": remote.name, "machine": remote.machine, "why": NOT_GIVEN, "last_seen": None}
    return None


async def _read(remote: RemoteBook, call: RelayCall, caller: dict[str, Any]) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
    """→ (the answer of the other machine's door, or None) and (why there is none, or None)."""
    try:
        answer = await carry(remote, call.for_book(remote.name), caller, None)
    except HTTPException as error:
        down = _unreachable_of(remote, error)
        if down is None:
            raise
        return None, down
    if answer.status != 200 or not isinstance(answer.body, dict):
        detail = answer.body.get("detail") if isinstance(answer.body, dict) else None
        raise HTTPException(answer.status, detail or "")
    return answer.body, None


async def joined(request: Request, caller: Caller | None, local: dict[str, Any], remotes: list[RemoteBook],
                 merge: Callable[[dict[str, Any], list[dict[str, Any]]], dict[str, Any]]) -> dict[str, Any]:
    """`local` (the answer for the books kept here) with the answers of the same door for `remotes` put in by `merge`, and `unreachable_books`."""
    if not remotes:
        return local
    route = request.scope["route"]
    assert isinstance(route, APIRoute)
    call = await call_of(request, route, remotes[0].name)
    results = await asyncio.gather(*(_read(remote, call, _caller_json(caller)) for remote in remotes))
    answers = [answer for answer, _ in results if answer is not None]
    return {**merge(local, answers), "unreachable_books": [down for _, down in results if down is not None]}
