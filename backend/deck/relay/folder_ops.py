"""The writing a row keeps in a folder (`work/<n>-<name>/log.md`) belongs to the machine of the tab that writes it, not to the machine that keeps the book: the folders are what each machine's
tabs hold in git. So when a call carried from the other machine runs a door here (`relay_take.py`), the door's DB writes (the row's `work_path`, the line of the record) are made here, and
what it would have done in a folder is only written down (`RecordingPlace`, in the same place `WorkPlace` stands: `doors/work_door.py`) and answered with the call as `folder_ops`;
the machine that carried the call does it in its own folders (`replay`, called by `relay_route.py`). The ops are `{tier, op: make|append|move, path, text | new_path}` and `path` is from the agent's
folder, so it is the same value on both machines. A path that leaves the agent's folder is refused where it is written (`WorkPlace`), as for any writing.
Used by `doors/work_door.py`, `relay_take.py` and `relay_route.py`.
"""
from __future__ import annotations

import logging
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterator

from backend.deck.doors.tier_folders import TierFolders, folders_of_tier
from backend.deck.doors.work_place import WorkPlace
from backend.deck.refused import Refused

logger = logging.getLogger(__name__)

#: The key of the answer of a carried call that holds the folder ops.
ANSWER_KEY = "folder_ops"
MAKE, APPEND, MOVE = "make", "append", "move"
#: What `folder_error` says when the folder cannot be written on this machine (the disk, not a refusal of the rules).
UNWRITABLE = "work_folder_unwritable"
_recording: ContextVar[list[dict[str, str]] | None] = ContextVar("deck_folder_ops", default=None)


@contextmanager
def recording() -> Iterator[list[dict[str, str]]]:
    """For the length of the block, the writing of a row in a folder is not done but written down in the list this gives."""
    ops: list[dict[str, str]] = []
    token = _recording.set(ops)
    try:
        yield ops
    finally:
        _recording.reset(token)


@dataclass(frozen=True)
class RecordedFolders(TierFolders):
    """The folders of a tier while the writing is only written down: the folder of the agent is not looked for here (it is on the other machine)."""

    tier_id: str = ""
    ops: list[dict[str, str]] = field(default_factory=list)


def recorded_folders(tier_id: str) -> RecordedFolders | None:
    """The stand-in for the folders of `tier_id` while a carried call is run, None when the writing is done here."""
    ops = _recording.get()
    return None if ops is None else RecordedFolders(Path("/"), Path("/"), tier_id, ops)


@dataclass(frozen=True)
class RecordingPlace:
    """Takes the place of `WorkPlace` for the folders of a tier: every writing is a line of `ops`, nothing is read."""

    tier_id: str
    ops: list[dict[str, str]]

    def make(self, work_path: str) -> Path:
        self.ops.append({"tier": self.tier_id, "op": MAKE, "path": work_path})
        return Path(work_path)

    def move(self, work_path: str, new_path: str) -> bool:
        self.ops.append({"tier": self.tier_id, "op": MOVE, "path": work_path, "new_path": new_path})
        return True

    def append(self, work_path: str, text: str) -> None:
        self.ops.append({"tier": self.tier_id, "op": APPEND, "path": work_path, "text": text})

    def read(self, work_path: str) -> list[Any]:
        return []


def _text(op: dict[str, Any], key: str) -> str | None:
    value = op.get(key)
    return value if isinstance(value, str) else None


def replay(ops: object) -> str | None:
    """Do the writing `ops` describes in the folders of this machine. An op for a tier that is not here is left (the tabs of that tier write in their own folders). → the code of the
    first refusal (`work_folder_outside`, `work_target_exists`, `work_folder_unwritable`), None when every op was done or left."""
    for op in ops if isinstance(ops, list) else []:
        tier, kind, path = (_text(op, "tier"), _text(op, "op"), _text(op, "path")) if isinstance(op, dict) else (None, None, None)
        folders = folders_of_tier(tier) if tier and kind and path else None
        if folders is None:
            continue
        place = WorkPlace(folders.agent_folder)
        try:
            if kind == MAKE:
                place.make(path or "")
            elif kind == APPEND and (text := _text(op, "text")) is not None:
                place.append(path or "", text)
            elif kind == MOVE and (new_path := _text(op, "new_path")):
                place.move(path or "", new_path)
        except Refused as error:
            logger.warning("deck folder op %s %s was refused: %s", kind, path, error)
            return str(error.codes[0]) if error.codes else "refused"
        except OSError as error:
            logger.warning("deck folder op %s %s could not be done: %s", kind, path, error)
            return UNWRITABLE
    return None
