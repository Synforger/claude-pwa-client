"""Telling every tab of a change of Deck, once: the changes the repo declares (`backend/deck/changes/deck_changes.json`, read by `rules/change_notes.py`) that this machine has
not told yet go to the tabs of this machine whose claude is running (a message that does not wake a sleeping tab), and to the other machine through its door (`PEER_PATH`),
which tells its own tabs. A tab that was asleep is told when it starts: `tabs deck mine` carries the notes it has not read (`unread_for`), once. What was told, to which tab and
to which machine, is kept in a file of the backend's state, so that a note is not said twice, also after a restart. The file is written at each tab, and a tab a note is on its way to is
held in `_claimed`: both machines take a deploy at the same time, so the other machine's note arrives while this one is still telling its own tabs or waits for that machine's answer. Called by `loops.py` (once after the start of the backend),
`routes/deck.py` (`mine`) and `routes/deck_peer.py` (the other machine's note).
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
import threading
from pathlib import Path
from typing import Awaitable, Callable

from backend._common import config as _config
from backend._common import paths
from backend._common.state import sessions_meta
from backend.deck.rules.change_notes import ChangeNote, change_text, note_of, parse_changes
from backend.jsonl.jsonl_predicates import CLIENT_NOTICE_OPENING
from backend.peers.peer_call import call_peer

logger = logging.getLogger(__name__)

REPO_DECLARATION_PATH = Path(__file__).resolve().parents[1] / "changes" / "deck_changes.json"
# Where the declaration is read from (a test points it elsewhere).
DECLARATION_PATH = REPO_DECLARATION_PATH
# The door the other machine tells its tabs by (accepted only from a configured machine's address).
PEER_PATH = "/agent-messages/deck/change-notices"
PEER_TIMEOUT_SEC = 20.0
STATE_NAME = "deck_change_notices.json"

Delivery = Callable[[str, str], Awaitable[object]]
Running = Callable[[str], bool]

# Held around each read and write of the state file, and of `_claimed` (the loop and the threads of `tabs deck mine` both use them).
_lock = threading.Lock()
# The notes on their way to a tab now, as (note id, tab id).
_claimed: set[tuple[str, str]] = set()


def state_path() -> Path:
    return paths.DATA_DIR / STATE_NAME


def _read_state() -> dict:
    try:
        body = json.loads(state_path().read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {"notes": {}, "sent": {}}
    except (OSError, ValueError):
        logger.warning("deck change notices: the state file cannot be read; what was told is taken as nothing", exc_info=True)
        return {"notes": {}, "sent": {}}
    return {"notes": body.get("notes") or {}, "sent": body.get("sent") or {}}


def _write_state(state: dict) -> None:
    path = state_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(state, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")
    os.replace(temporary, path)


def declared() -> list[ChangeNote]:
    """The changes the repo declares (none when the file is not there or is not a declaration: the reason is logged)."""
    try:
        return parse_changes(DECLARATION_PATH.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return []
    except (OSError, ValueError):
        logger.warning("deck change notices: the declaration cannot be read (%s)", DECLARATION_PATH, exc_info=True)
        return []


def _known(state: dict) -> list[ChangeNote]:
    """The declared notes, then the ones the other machine told that this repo does not declare."""
    notes = declared()
    have = {note.id for note in notes}
    return [*notes, *(note_of(found) for note_id, found in state["notes"].items() if note_id not in have)]


def tier_tabs() -> list[str]:
    """The tabs a change is told to: each tab that is not a child (a child is opened for one piece of work and reads its parent's message)."""
    return [tab_id for tab_id, meta in sessions_meta.items() if not meta.child and meta.parent_id is None]


def _sent(state: dict, note_id: str, key: str) -> list[str]:
    return state["sent"].get(note_id, {}).get(key, [])


def _mark(note_id: str, key: str, value: str) -> None:
    """Keep in the file that `note_id` was told to `value` (`key`: "tabs" or "peers")."""
    with _lock:
        state = _read_state()
        sent = state["sent"].setdefault(note_id, {"tabs": [], "peers": []})
        if value not in sent[key]:
            sent[key].append(value)
            _write_state(state)


def _keep_note(note: ChangeNote) -> None:
    """Keep a note the other machine told, for the tabs that read it when they start."""
    with _lock:
        state = _read_state()
        if note.id not in state["notes"]:
            state["notes"][note.id] = note.as_json()
            _write_state(state)


def _claim(note_id: str, tab_id: str) -> bool:
    """Take the telling of `note_id` to `tab_id`. False when the tab was told, or another sender is telling it now."""
    with _lock:
        if (note_id, tab_id) in _claimed or tab_id in _sent(_read_state(), note_id, "tabs"):
            return False
        _claimed.add((note_id, tab_id))
        return True


def _release(note_id: str, tab_id: str) -> None:
    with _lock:
        _claimed.discard((note_id, tab_id))


async def tell_running_tabs(note: ChangeNote, running: Running, deliver: Delivery) -> int:
    """Tell `note` to each tab of this machine that has not got it and whose claude is running. → how many were told."""
    told = 0
    for tab_id in tier_tabs():
        if not await asyncio.to_thread(running, tab_id) or not await asyncio.to_thread(_claim, note.id, tab_id):
            continue
        try:
            await deliver(tab_id, change_text(note, CLIENT_NOTICE_OPENING))
            await asyncio.to_thread(_mark, note.id, "tabs", tab_id)
            told += 1
        except Exception:  # noqa: BLE001 (a tab that could not be told is told when it starts, or at the next start of the backend)
            logger.warning("deck change notice %s not delivered to %s", note.id, tab_id, exc_info=True)
        finally:
            _release(note.id, tab_id)
    return told


async def announce(*, running: Running | None = None, deliver: Delivery | None = None, peers: dict | None = None,
                   call: Callable[..., Awaitable] = call_peer) -> int:
    """Tell the declared changes that this machine has not told yet: to its running tabs, and to the other machine's door. → how many messages were delivered."""
    if running is None or deliver is None:
        from backend.routes.agent_messages import _tab_running, deliver_or_keep  # noqa: PLC0415 (loaded when first needed)
        running, deliver = running or _tab_running, deliver or deliver_or_keep
    told = 0
    for note in _known(await asyncio.to_thread(_read_state)):
        told += await tell_running_tabs(note, running, deliver)
        for name, peer in (_config.AGENT_MESSAGE_PEERS if peers is None else peers).items():
            if name in _sent(await asyncio.to_thread(_read_state), note.id, "peers"):
                continue
            reply = await call(name, peer, PEER_PATH, note.as_json(), timeout=PEER_TIMEOUT_SEC)
            if reply.answered and reply.status == 200:
                await asyncio.to_thread(_mark, note.id, "peers", name)
            else:
                logger.info("deck change notice %s not taken by %s yet (status=%s)", note.id, name, reply.status)
    return told


async def receive(found: dict, *, running: Running | None = None, deliver: Delivery | None = None) -> int:
    """The other machine tells a change: keep it (the notes of this machine's declaration are not touched) and tell this machine's running tabs. → how many were told.
    The machine that told is not told back: `announce` marks a machine when it answers 200."""
    note = note_of(found)
    if running is None or deliver is None:
        from backend.routes.agent_messages import _tab_running, deliver_or_keep  # noqa: PLC0415
        running, deliver = running or _tab_running, deliver or deliver_or_keep
    await asyncio.to_thread(_keep_note, note)
    return await tell_running_tabs(note, running, deliver)


def unread_for(tab_id: str) -> list[ChangeNote]:
    """The changes this tab has not been told, and mark them told to it: `tabs deck mine` says them once, when the tab starts (one that is on its way to the tab now is left to
    that message). Nothing for a child tab or a tab this machine does not know."""
    meta = sessions_meta.get(tab_id)
    if meta is None or meta.child or meta.parent_id is not None:
        return []
    with _lock:
        state = _read_state()
        unread = [note for note in _known(state) if (note.id, tab_id) not in _claimed and tab_id not in _sent(state, note.id, "tabs")]
        for note in unread:
            state["sent"].setdefault(note.id, {"tabs": [], "peers": []})["tabs"].append(tab_id)
        if unread:
            _write_state(state)
    return unread
