"""The tabs the operator pinned to the top of their folder in the conversation list, kept in one file of this machine's
state folder (`LIST_PINS_PATH`, 600) so that a restart keeps them and each machine has its own.

The folder is the key the screen gives it (`session-drawer/folderTree.js`), kept as an opaque text. Read by the list
(`routes/sessions.py`, `routes/overview.py`) for the `pin` and `pin_folder` of each tab; written by the door that
pins, moves and unpins (`routes/sessions.py`). The moves themselves are `list_pin_moves.py`.
"""
from __future__ import annotations

import json
import logging
import os

from backend._common import list_pin_moves
from backend._common.list_pin_moves import Pins
from backend._common.paths import LIST_PINS_PATH
from backend._common.state import atomic_write_text, sessions_meta, sessions_overview

logger = logging.getLogger(__name__)


def load() -> Pins:
    """The table in the file. A missing file is no pins; a file that cannot be read, or whose entries are not
    folders of tab ids, is read as none too (and said in the log), never as an error that stops the list."""
    try:
        stored = json.loads(LIST_PINS_PATH.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    except (OSError, ValueError):
        logger.warning("list pins: the file could not be read, starting with none: %s", LIST_PINS_PATH)
        return {}
    if not isinstance(stored, dict):
        logger.warning("list pins: the file is not a table of folders, starting with none: %s", LIST_PINS_PATH)
        return {}
    return {folder: [sid for sid in session_ids if isinstance(sid, str)]
            for folder, session_ids in stored.items() if isinstance(session_ids, list)}


_pins: Pins = load()


def fields_of(session_id: str) -> dict:
    """The two fields of a tab's row in the list: `pin` (its place among the pins of its folder, 0 = the top; None when
    it is not pinned) and `pin_folder` (the folder it is pinned in; None when it is not pinned)."""
    found = list_pin_moves.pin_of(_pins, session_id)
    return {"pin": None, "pin_folder": None} if found is None else {"pin": found[1], "pin_folder": found[0]}


def change(action: str, folder: str, session_id: str) -> None:
    """Pin, move or unpin a tab (`list_pin_moves.ACTIONS`), keep the table and tell the screens. Raises
    `list_pin_moves.NotPinned` for a move of a tab that is not pinned in `folder`; nothing changes then."""
    global _pins
    _pins = list_pin_moves.with_action(_pins, action, folder, session_id, set(sessions_meta))
    _save()
    sessions_overview.notify()


def _save() -> None:
    try:
        atomic_write_text(LIST_PINS_PATH, json.dumps(_pins, ensure_ascii=False))
        os.chmod(LIST_PINS_PATH, 0o600)
    except OSError:
        logger.warning("list pins: the file could not be written (a restart will not find the pins): %s",
                       LIST_PINS_PATH, exc_info=True)
