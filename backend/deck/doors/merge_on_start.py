"""Runs the move the setting `deck_merge_from` asks for, once for each setting: when the backend starts and again when the setting changes (a look every `LOOK_INTERVAL_SEC` seconds, which reads
that one key from the settings file itself, so a key written into the file by hand is seen without a restart; the settings the backend holds in memory are read only once). The export is asked of the other machine (`GET /agent-messages/deck/export/<book>`); the run, its result and, for an applied move, the map of old numbers to
new ones are kept in the state (`merge_state.py`), and a setting that has a run kept is never run again. A machine that does not answer, or answers without the door, is asked again after
`RETRY_SEC` seconds, for as long as the setting stays. A run the move refuses (`MergeRefused`) is kept as a run with its code: the same setting would be refused again. Called by `main.py` (`watch`).
"""
from __future__ import annotations

import asyncio
import json
import logging
import time
import urllib.parse
from datetime import datetime, timezone
from typing import Any

from backend._common import config as _config
from backend.deck.doors import deck_wake
from backend.deck.doors.open_books import database_of
from backend.deck.merge.book_export import PEER_EXPORT_PATH
from backend.deck.merge.merge_request import CONFIG_KEY, MergeRefused, MergeRequest
from backend.deck.merge.merge_run import MergeOutcome, run_merge
from backend.deck.merge.merge_state import MergeState
from backend.deck.refused import Refused
from backend.deck.rules.book_declarations import resolve_book
from backend.deck.store.book_declarations import read_declarations
from backend.peers.peer_call import call_peer

logger = logging.getLogger(__name__)

LOOK_INTERVAL_SEC = 60.0
RETRY_SEC = 300.0
# A book of a few thousand rows with its record is a few megabytes; the other machine reads it all before it answers.
EXPORT_TIMEOUT_SEC = 120.0
OK = 200


class _NotYet(Exception):
    """The run cannot be made now (the other machine is not there, or has no door); it is asked again."""


async def watch(after: asyncio.Task | None = None) -> None:
    """The look as the backend runs it, beside the other work. `after` is the work to wait for first (the writes of the tiers' ids, which write the same books)."""
    if after is not None:
        await asyncio.wait({after})
    last_tried: dict[str, float] = {}
    while True:
        try:
            await look(MergeState(), last_tried)
        except asyncio.CancelledError:
            raise
        except Exception as error:
            logger.error("deck merge: the look failed (%s)", type(error).__name__)
        await asyncio.sleep(LOOK_INTERVAL_SEC)


def _setting() -> Any:
    """The value of `deck_merge_from` as the settings file holds it now (the settings in memory are read once, when the backend starts); the one in memory when the file cannot be read."""
    try:
        with open(_config.CONFIG_PATH, encoding="utf-8") as file:
            return json.load(file).get(CONFIG_KEY)
    except (OSError, ValueError, AttributeError):
        return _config.get_config().get(CONFIG_KEY)


async def look(state: MergeState, last_tried: dict[str, float], now: float | None = None) -> None:
    """One look: read the setting and, when it asks for a run that was not made, make it."""
    try:
        request = MergeRequest.from_config(_setting())
    except MergeRefused as refused:
        if last_tried.get(refused.code) is None:
            logger.error("deck merge: %s", refused)
            last_tried[refused.code] = 0.0
        return
    if request is None or state.has_run(request.key):
        return
    now = time.monotonic() if now is None else now
    if now - last_tried.get(request.key, -RETRY_SEC) < RETRY_SEC:
        return
    last_tried[request.key] = now
    try:
        export = await _fetch(request)
        outcome = await asyncio.to_thread(_run, request, export, state)
    except _NotYet as error:
        state.keep_pending(request.key, {"why": str(error), "tried_at": _stamp()})
        logger.warning("deck merge: not run yet (%s)", error)
        return
    except MergeRefused as refused:
        state.keep_run(request.key, {"request": request.as_json(), "ok": False, "error": refused.code, "detail": refused.detail, "at": _stamp()})
        logger.error("deck merge: refused (%s)", refused.code)
        return
    logger.warning("deck merge: %s done, %d rows", request.run, outcome.result["rows_moved"])
    if request.is_apply:
        deck_wake.changed(request.into)


async def _fetch(request: MergeRequest) -> dict[str, Any]:
    peer = _config.AGENT_MESSAGE_PEERS.get(request.machine)
    if not isinstance(peer, dict):
        raise _NotYet("peer_unknown")
    reply = await call_peer(request.machine, peer, f"{PEER_EXPORT_PATH}/{urllib.parse.quote(request.book, safe='')}", timeout=EXPORT_TIMEOUT_SEC)
    if reply.status is None:
        raise _NotYet("peer_not_reached")
    if reply.status != OK or reply.body.get("ok") is not True:
        raise _NotYet(f"peer_answered_{reply.status}")
    return reply.body


def _run(request: MergeRequest, export: dict[str, Any], state: MergeState) -> MergeOutcome:
    """Run the move and keep it. An apply is refused when the book was moved from there before (`merge_already_applied`): the rows would be there twice."""
    if request.is_apply and state.applied_move(request.machine, request.book, request.into) is not None:
        raise MergeRefused("merge_already_applied", f"{request.machine}/{request.book} → {request.into}")
    try:
        declaration = resolve_book(read_declarations(), request.into)
    except Refused as refused:
        raise MergeRefused("merge_unknown_book", request.into) from refused
    outcome = run_merge(request, export, database_of(declaration))
    run = {"request": request.as_json(), "ok": True, "at": _stamp(), "result": outcome.result}
    applied = {"machine": request.machine, "book": request.book, "into": request.into, "key": request.key, "at": _stamp(),
               "row_map": {str(old): new for old, new in outcome.row_map.items()}} if request.is_apply else None
    state.keep_run(request.key, run, applied)
    return outcome


def _stamp() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")
