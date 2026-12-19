"""Where a row keeps its writing: the short name of its folder, the path of the folder (under the project's folder when the project has
one, else in the `work/` of the tier that holds the row), and which rows may have one (a project and a task; a subtask writes in its
task's, a goal in none). Pure. Used by `doors/work_door.py`.
"""
from __future__ import annotations

import re

from backend.deck.item import Item
from backend.deck.refused import Refused
from backend.deck.vocabulary import Level

WORK_FOLDER = "work"
LOG_FILE = "log.md"
# The longest short name a folder takes (the number in front of it is not counted).
NAME_LIMIT = 40
_NAME = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
_NOT_NAME = re.compile(r"[^a-z0-9]+")
WORK_LEVELS = (Level.PROJECT, Level.TASK)


def row_with_folder(item: Item, parent: Item | None) -> Item:
    """The row whose folder `item` writes in: itself for a project and a task, its task for a subtask (`parent`). Raises `Refused`
    (`work_not_for_level`) for a goal, and for a subtask whose parent is not a task."""
    if item.level in WORK_LEVELS:
        return item
    if item.level is Level.SUBTASK and parent is not None and parent.level is Level.TASK:
        return parent
    raise Refused(["work_not_for_level"])


def short_name(given: str | None, title: str) -> str:
    """The short name of the folder: `given` as it is (lower case letters and digits joined with `-`, 40 characters at most), else made
    from the title when the title is plain ASCII. A title with a Japanese word in it gives no name, since the part of it that is ASCII
    would say something else (`work_name_required`). Raises `Refused`."""
    if given is not None:
        name = given.strip()
        if not _NAME.fullmatch(name) or len(name) > NAME_LIMIT:
            raise Refused(["work_name_invalid"])
        return name
    if not title.isascii():
        raise Refused(["work_name_required"])
    name = _NOT_NAME.sub("-", title.lower()).strip("-")[:NAME_LIMIT].rstrip("-")
    if not name:
        raise Refused(["work_name_required"])
    return name


def work_path_of(*, tier_folder: str, parent_path: str | None, item_id: int, name: str) -> str:
    """The path of the folder of row `item_id` from the agent's folder: `<id>-<name>/` under the project's folder (`parent_path`) when the project
    has one, else under the `work/` of the tier whose folder is `tier_folder` (from the agent's folder; empty for the agent's own folder)."""
    base = parent_path if parent_path else f"{tier_folder + '/' if tier_folder else ''}{WORK_FOLDER}/"
    return f"{base}{item_id}-{name}/"
