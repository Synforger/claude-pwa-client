"""A call of a door that the other machine carried here, run by this machine's own door and answered as that door answered.

The call is taken only when every one of these holds, in this order: it comes from a configured machine (`routes/deck_peer.py`) that this machine trusts with the operator's word
(the setting `operator_said` of the machine in `agent_message_peers`), the body is well formed and names a door of the tabs (`/deck/...`) or of the screen (`/deck/operator/...`) by
the caller it carries, the book is one this machine declares with no boundary (a book inside a boundary never leaves the machine) and the call names that book and no other, and, for a write of the operator's screen or a call that
carries the operator's words (a read is not written down, so not asked), the machine says it carried exactly this call (it is asked back at `GET /agent-messages/deck/relayed/<relay id>`, `relay_store.py`): then the words are
the operator's, as the machine read them. The door that runs is the one a tab or the screen of this machine would have used, with the carried caller in place of the tab
(`relayed_caller.py`); its writer is recorded as `<machine>:<tab>` or `operator@<machine>`. What the door refuses is answered as it refused. What the door would write in a folder (a row's `work` folder and `log.md`) is not written here but answered as `folder_ops` for the machine
of the tab to do (`folder_ops.py`).

Used by `routes/deck_peer.py`.
"""
from __future__ import annotations

from typing import Any

from fastapi import FastAPI
from fastapi.responses import JSONResponse

from backend._common.errors import raise_error
from backend.deck.book_declaration import BookDeclarations
from backend.deck.relay import relay_store
from backend.deck.relay.relay_door import run_door
from backend.deck.relay.book_names import names_of
from backend.deck.relay.folder_ops import ANSWER_KEY, recording
from backend.deck.relay.relay_call import BOOK, READ_METHODS
from backend.deck.relay.relay_send import RELAYED_PATH
from backend.deck.relay.relay_store import ANSWER_FIELDS
from backend.deck.relay.relayed_caller import OperatorWords, RelayedCaller, relayed_screen, relayed_tab, words_of
from backend.deck.store.book_declarations import read_declarations
from backend.peers.peer_call import PEER_LIST_TIMEOUT_SEC, call_peer

#: The methods a door of Deck answers.
METHODS = ("GET", "POST", "PATCH", "PUT", "DELETE")
TAB_PREFIX = "/deck/"
SCREEN_PREFIX = "/deck/operator/"


def _bad() -> None:
    raise_error(400, "deck_relay_bad_request", "相手の機械から届いた呼びの形が正しくありません")


def _caller_of(machine: str, raw: object, words: OperatorWords | None) -> RelayedCaller:
    """The caller the call names: a tab (`tab` and `tier` are texts) or the operator at the screen (`tab` is null)."""
    if not isinstance(raw, dict):
        _bad()
    tab, tier = raw.get("tab"), raw.get("tier")
    if tab is None:
        return relayed_screen(machine)
    if not isinstance(tab, str) or not tab.strip() or not isinstance(tier, str) or not tier.strip():
        _bad()
    return relayed_tab(machine, tab, tier, words)


def _shape(machine: str, body: dict) -> tuple[dict[str, Any], RelayedCaller]:
    """The call as `relay_store` writes it and its caller, or a 400 `deck_relay_bad_request` for a body that is not one."""
    relay_id, book, method, path, query = (body.get(key) for key in ("relay_id", "book", "method", "path", "query"))
    raw_words = body.get("operator_words")
    words = words_of(raw_words)
    if (not relay_store.is_relay_id(relay_id) or not isinstance(book, str) or not book.strip() or method not in METHODS or not isinstance(path, str)
            or not isinstance(query, dict) or not all(isinstance(key, str) and isinstance(value, str) for key, value in query.items())
            or (raw_words is not None and words is None)):
        _bad()
    caller = _caller_of(machine, body.get("caller"), words)
    on_screen = path.startswith(SCREEN_PREFIX)
    if not path.startswith(TAB_PREFIX) or on_screen != caller.from_screen or (caller.from_screen and words is not None):
        _bad()
    return {"relay_id": relay_id, "book": book, "method": method, "path": path, "query": query, "body": body.get("body"),
            "caller": body["caller"], "operator_words": raw_words}, caller


def _names_only(call: dict[str, Any], declared: BookDeclarations) -> bool:
    """Whether the call names the book `call["book"]` (in its path, its query or its body) and no other book this machine declares, so that the book the call is judged for is the book
    the door reads or writes."""
    body = call["body"]
    named = {*call["path"].split("/"), *(names_of(call["query"].get(BOOK)) or []), *([body[BOOK]] if isinstance(body, dict) and isinstance(body.get(BOOK), str) else [])}
    others = {found.name for found in (*declared.books, *declared.remote)} - {call[BOOK]}
    return call[BOOK] in named and not (named & others)


async def _asked_back(machine: str, peer: dict, call: dict[str, Any]) -> bool:
    """Whether the machine says it carried exactly this call: it answers `GET /agent-messages/deck/relayed/<id>` with every field the same."""
    reply = await call_peer(machine, peer, f"{RELAYED_PATH}/{call['relay_id']}", timeout=PEER_LIST_TIMEOUT_SEC)
    return reply.status == 200 and all(reply.body.get(field) == call[field] for field in ANSWER_FIELDS)


async def take(app: FastAPI, machine: str, peer: dict, body: dict) -> JSONResponse:
    """Judge and run the call `body` that `machine` (its name here and its entry of `agent_message_peers`) carried. → what the door answers, in its status."""
    if not peer.get("operator_said", True):
        raise_error(403, "deck_relay_not_trusted", f"{machine} の機械の呼びは受けない設定です (agent_message_peers の operator_said)", machine=machine)
    call, caller = _shape(machine, body)
    declared = read_declarations()
    declaration = declared.find(call["book"])
    if declaration is None or declaration.boundary is not None:
        raise_error(403, "deck_peer_book_not_given", "その帳面は機械を越えません (境界の中の帳面か、 この機械に無い帳面です)", book=call["book"])
    if not _names_only(call, declared):
        _bad()
    needs_asking = caller.operator_words is not None or (caller.from_screen and call["method"] not in READ_METHODS)
    if needs_asking and not await _asked_back(machine, peer, call):
        raise_error(409, "deck_relay_unverified", f"{machine} の機械が、 この呼びを運んだと認めませんでした", machine=machine)
    with recording() as ops:
        status, answer = await run_door(app, call["method"], call["path"], call["query"], call["body"], caller)
    return JSONResponse({**answer, ANSWER_KEY: ops} if ops and status < 400 else answer, status_code=status)


def answer_for(machine: str, relay_id: str) -> dict[str, Any] | None:
    """What this machine wrote down for `relay_id` when it carried the call to `machine`, for that machine to ask back (None: nothing, or one written for another machine)."""
    row = relay_store.read(relay_id)
    if row is None or row.get("peer") != machine:
        return None
    return {field: row.get(field) for field in ANSWER_FIELDS}
