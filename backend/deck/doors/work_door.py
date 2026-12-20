"""The writing of a row, kept in a folder of the agent that holds it: make the folder of a project or a task and its `log.md` (`open_work`), add an
entry to the `log.md` (`add_log`, `note_done`) and read the entries (`read_log`). The folder is `work/<number>-<short name>/` of the tier that holds the
row (the task's assignee, the project's owner), or inside the folder of its project when the project has one of the same agent, and its path is kept in
the row (`work_path`, from the agent's folder). Only the tier that holds the row (`not_your_row` for another) makes the folder, and it can give it another short name
(`open_work` with a name for a row that has one: the folder is moved, with the folders inside it, and the paths are written again). A subtask writes in the `log.md`
of its task, its entries headed with `<book>#<number>`. Called by
`routes/deck.py` (the writes) and `routes/deck_operator.py` (the read for the sheet).
"""
from __future__ import annotations

import logging
from dataclasses import dataclass

from backend.deck.book_declaration import BookDeclaration
from backend.deck.doors.tier_folders import TierFolders, folders_of_tier
from backend.deck.doors.tier_id import split_tier_id
from backend.deck.doors.work_place import WorkPlace
from backend.deck.item import Item
from backend.deck.refused import Refused
from backend.deck.rules.dates import parse_time
from backend.deck.rules.work_folder import WORK_LEVELS, path_after_move, renamed_path, row_with_folder, short_name, work_path_of
from backend.deck.rules.work_log import LogEntry, done_what, entry_text, question_what
from backend.deck.service import item_service, read_service
from backend.deck.store.deck_database import DeckDatabase
from backend.deck.vocabulary import Level
from backend.deck.writer import Writer
from backend.terminal.tier import DEFAULT_TIER

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class OpenedWork:
    """The row whose folder it is (with its `work_path`), whether this call made the folder, and the path the folder had when this call moved it."""

    item: Item
    made: bool
    moved_from: str | None = None


def open_work(database: DeckDatabase, declaration: BookDeclaration, writer: Writer, item_id: int, name: str | None) -> OpenedWork:
    """Make the folder of a project or a task, with its `log.md`, and write its path into the row. A row that has one is left as it is, unless `name` is
    given: then its folder is moved to that short name (see `_rename_folder`). Only the tier that holds the row may. Raises `Refused` (`not_found`,
    `work_not_for_level`, `not_your_row`, `work_name_required`, `work_name_invalid`, `work_holder_not_here`, `work_folder_outside`, `work_target_exists`)."""
    rows = {row.id: row for row in read_service.list_items(database)}
    item = rows.get(item_id)
    if item is None:
        raise Refused(["not_found"])
    if item.level not in WORK_LEVELS:
        raise Refused(["work_not_for_level"])
    if not item.work_path:
        return _ensure_folder(database, declaration, writer, item, rows, name)
    _require_holder(item, writer)
    return OpenedWork(item, False) if name is None else _rename_folder(database, declaration, writer, item, rows, name)


def add_log(database: DeckDatabase, declaration: BookDeclaration, writer: Writer, item_id: int, *, what: str, decided: str | None = None,
            next_step: str | None = None, name: str | None = None) -> Item:
    """Add an entry to the `log.md` of the row's folder (a subtask's goes to its task's, headed with the subtask's number), making the folder
    first when the row has none. → the row whose `log.md` it is."""
    rows = {row.id: row for row in read_service.list_items(database)}
    item = rows.get(item_id)
    if item is None:
        raise Refused(["not_found"])
    holder = row_with_folder(item, rows.get(item.parent_id))
    opened = _ensure_folder(database, declaration, writer, holder, rows, name)
    _append(database, declaration, opened.item, _headed(declaration, item, holder, what), decided, next_step)
    return opened.item


def note_done(database: DeckDatabase, declaration: BookDeclaration, item_id: int, evidence: str | None) -> bool:
    """When a row is closed: add the entry `済: <the first line of the proof>` to the `log.md` of its folder, only when the row (a subtask: its task)
    has one. → whether an entry was written. A closing that could not be written down is logged and does not undo the closing."""
    rows = {row.id: row for row in read_service.list_items(database)}
    item = rows.get(item_id)
    try:
        holder = row_with_folder(item, rows.get(item.parent_id)) if item is not None else None
        if item is None or holder is None or not holder.work_path:
            return False
        _append(database, declaration, holder, _headed(declaration, item, holder, done_what(evidence)), None, None)
        return True
    except (Refused, OSError) as error:
        logger.warning("deck work: the entry of a closing was not written book=%s item=%s reason=%s", declaration.name, item_id, error)
        return False


def note_answer(database: DeckDatabase, declaration: BookDeclaration, task: Item, question: str, answer: str) -> bool:
    """When the question of a task is answered: add the entry `問い: <question> / 答え: <answer>` to the `log.md` of its folder, only when the task
    has one. → whether an entry was written. An entry that could not be written is logged and does not undo the answer."""
    try:
        if not task.work_path:
            return False
        _append(database, declaration, task, question_what(question, answer), None, None)
        return True
    except (Refused, OSError) as error:
        logger.warning("deck work: the entry of an answer was not written book=%s item=%s reason=%s", declaration.name, task.id, error)
        return False


def read_log(declaration: BookDeclaration, item: Item) -> list[LogEntry]:
    """The entries of the `log.md` of the row's folder, in the order of the file; none for a row with no folder or one whose agent is not here."""
    place = _place_of(declaration, _holder_tier(item))
    return [] if place is None or not item.work_path else place.read(item.work_path)


def _ensure_folder(database: DeckDatabase, declaration: BookDeclaration, writer: Writer, item: Item, rows: dict[int | None, Item],
                   name: str | None) -> OpenedWork:
    if item.work_path:
        return OpenedWork(item, False)
    tier_id = _require_holder(item, writer)
    folders = folders_of_tier(tier_id)
    if folders is None:
        raise Refused(["work_holder_not_here"])
    _agent, tier = split_tier_id(tier_id) or ("", "")
    path = work_path_of(tier_folder="" if tier == DEFAULT_TIER else tier, parent_path=_projects_path(item, rows, tier_id), item_id=item.id or 0, name=short_name(name, item.title))
    _place(declaration, folders).make(path)
    return OpenedWork(item_service.set_work_path(database, writer, item.id or 0, path).item, True)


def _rename_folder(database: DeckDatabase, declaration: BookDeclaration, writer: Writer, item: Item, rows: dict[int | None, Item], name: str) -> OpenedWork:
    """Give the folder of a row that has one another short name: the folder is moved (with its `log.md` and the folders of the rows written inside it)
    and the path is written again in the row and in each row inside, a line of the record for each. The same name changes nothing. The folder is
    put back when a path cannot be written. Raises `Refused` (`work_name_invalid`, `work_holder_not_here`, `work_target_exists`, `work_folder_outside`)."""
    old = (item.work_path or "").rstrip("/") + "/"
    new = renamed_path(old, item.id or 0, short_name(name, item.title))
    if new == old:
        return OpenedWork(item, False)
    folders = folders_of_tier(_require_holder(item, writer))
    if folders is None:
        raise Refused(["work_holder_not_here"])
    place = _place(declaration, folders)
    place.move(old, new)
    renamed = item
    try:
        for row in rows.values():
            moved = path_after_move(row.work_path, old, new) if row.work_path else None
            if moved is not None:
                written = item_service.set_work_path(database, writer, row.id or 0, moved).item
                renamed = written if row.id == item.id else renamed
    except Exception:
        place.move(new, old)
        raise
    return OpenedWork(renamed, False, old)


def _require_holder(item: Item, writer: Writer) -> str:
    """The tier that holds the row, when it is the tier of `writer`. Raises `Refused` (`work_holder_not_here` for a row that names no tier,
    `not_your_row` for a tab of another tier: it would make or move a folder in the work of a tier that is not its own)."""
    tier_id = _holder_tier(item)
    if tier_id is None:
        raise Refused(["work_holder_not_here"])
    if writer.tier != tier_id:
        raise Refused(["not_your_row"])
    return tier_id


def _append(database: DeckDatabase, declaration: BookDeclaration, holder: Item, what: str, decided: str | None, next_step: str | None) -> None:
    place = _place_of(declaration, _holder_tier(holder))
    moment = parse_time(database.stamp())
    if place is None or not holder.work_path or moment is None:
        raise Refused(["work_holder_not_here"])
    place.append(holder.work_path, entry_text(moment, what=what, decided=decided, next_step=next_step))


def _headed(declaration: BookDeclaration, item: Item, holder: Item, what: str) -> str:
    """`what`, with the number of the subtask in front when the entry is a subtask's written in its task's `log.md`."""
    return what if item.id == holder.id else f"{declaration.name}#{item.id}: {what}"


def _holder_tier(item: Item) -> str | None:
    """The tier id that holds the row: the assignee of a task, the owner of a project; None when it names none (the operator, a person, nobody)."""
    text = item.assignee if item.level is Level.TASK else item.owner
    return text if text and split_tier_id(text) is not None else None


def _projects_path(item: Item, rows: dict[int | None, Item], tier_id: str) -> str | None:
    """The folder of the project above a task, when it has one and its tier is of the same agent (a path is from the folder of one agent)."""
    parent = rows.get(item.parent_id)
    if item.level is not Level.TASK or parent is None or parent.level is not Level.PROJECT or not parent.work_path:
        return None
    holder = _holder_tier(parent)
    same_agent = holder is not None and (split_tier_id(holder) or ("",))[0] == (split_tier_id(tier_id) or ("",))[0]
    return parent.work_path if same_agent else None


def _place_of(declaration: BookDeclaration, tier_id: str | None) -> WorkPlace | None:
    folders = folders_of_tier(tier_id) if tier_id else None
    return None if folders is None else _place(declaration, folders)


def _place(declaration: BookDeclaration, folders: TierFolders) -> WorkPlace:
    return WorkPlace(folders.agent_folder, declaration.place.expanduser() if declaration.boundary is not None else None)
