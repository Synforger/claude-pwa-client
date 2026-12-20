"""What changes in the state files `cpc retier` moves to new tiers. Reads them and writes nothing; called by
`retier_plan.py`.

The fields that hold a tier or a path inside an agent's folder:

- `session_meta.json`: each tab's `tier` and `tier_tab`, for the tabs of the agent (= its `agent_id`)
- `tier_tabs.json`: the tiers the agent has had a tab for
- `tickets/<id>.jsonl` (the place outside every boundary, and each boundary's `tickets/` folder below the agent's
  folder): the `tier` of each line whose tab is the agent's, or whose tab this machine does not know (= closed, or of the
  other machine; such lines are counted apart)
- `tickets/index.json`: the `place_key` of a boundary's `tickets/` folder that moved (= a hash of the folder's path)
- `page-store/<hash>.json`: the box of a page that moved (= named by a hash of the page's path)
- `favorites.txt`: each line that is a path below the agent's folder

The words people and agents wrote (a ticket's title and text, a memo) stay as they were written.

This file reads the state files as text and imports nothing that loads the backend's state: importing that would write
`session_meta.json` from what the backend holds. So the two hashes are written here again, the same as the client's
(`tickets/ticket_places.key_of` and the page store of `routes/files.py`); a test holds them equal.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from backend._common import paths
from backend.cli.retier_changes import FileChange
from backend.cli.retier_map import RetierMap
from backend.tickets.ticket_entry import to_line

#: How long a ticket place key is (= `tickets/ticket_places.KEY_LENGTH`)
PLACE_KEY_LENGTH = 16
#: The index of every ticket
INDEX_NAME = "index.json"


def read_json(path: Path) -> object:
    """What the file holds, None when there is no file. A file that cannot be read or is not JSON raises (`OSError`,
    `ValueError`): moving the rest and leaving it behind would not be noticed."""
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None


def session_meta(rows: object, retier_map: RetierMap, agents: set[str]) -> tuple[list[FileChange], int]:
    """The change of the tab list (`rows`, as read) and how many fields move."""
    if not isinstance(rows, list):
        return [], 0
    count = 0
    moved_rows = []
    for row in rows:
        if isinstance(row, dict) and row.get("agent_id") in agents:
            fields = {name: retier_map.moved(row[name]) for name in ("tier", "tier_tab") if isinstance(row.get(name), str)}
            fields = {name: value for name, value in fields.items() if value is not None}
            count += len(fields)
            row = {**row, **fields}
        moved_rows.append(row)
    if not count:
        return [], 0
    text = json.dumps(moved_rows, ensure_ascii=False, indent=2)
    return [FileChange(paths.SESSION_META_PATH, "data/session_meta.json", text=text)], count


def tier_tabs(record: object, retier_map: RetierMap, agents: set[str]) -> tuple[list[FileChange], int]:
    """The change of the record of tier tabs (`record`, as read) and how many tiers move."""
    if not isinstance(record, dict):
        return [], 0
    count = 0
    moved_record = dict(record)
    for agent_id in agents & set(record):
        tiers = [tier for tier in record[agent_id] if isinstance(tier, str)] if isinstance(record[agent_id], list) else []
        count += sum(retier_map.moved(tier) is not None for tier in tiers)
        moved_record[agent_id] = sorted({retier_map.moved(tier) or tier for tier in tiers})
    if not count:
        return [], 0
    text = json.dumps({agent: moved_record[agent] for agent in sorted(moved_record)}, ensure_ascii=False, indent=2)
    return [FileChange(paths.TIER_TABS_PATH, "data/tier_tabs.json", text=text)], count


def tickets(retier_map: RetierMap, agents: set[str], tab_agents: dict[str, str],
            ticket_folders: list[Path]) -> tuple[list[FileChange], int, int]:
    """The changes of the ticket files outside every boundary and in the boundaries' `ticket_folders` the index knows.
    → (the changes, how many lines move, how many of those are of a tab this machine does not know)."""
    changes: list[FileChange] = []
    count = unknown_count = 0
    for folder in [paths.TICKETS_DIR, *ticket_folders]:
        for path in sorted(folder.glob("*.jsonl")):
            lines = []
            moved_here = 0
            for line in path.read_text(encoding="utf-8").splitlines(keepends=True):
                try:
                    entry = json.loads(line)
                except ValueError:
                    entry = None
                tier = entry.get("tier") if isinstance(entry, dict) else None
                moved = retier_map.moved(tier) if isinstance(tier, str) and tier else None
                owner = tab_agents.get(str(entry.get("tab"))) if moved else None
                if moved and (owner in agents or owner is None):
                    moved_here += 1
                    unknown_count += owner is None
                    lines.append(to_line({**entry, "tier": moved}))
                else:
                    lines.append(line)
            if moved_here:
                count += moved_here
                copy_name = f"tickets/{path.name}" if folder == paths.TICKETS_DIR else None
                changes.append(FileChange(path, copy_name, text="".join(lines)))
    return changes, count, unknown_count


def ticket_index(agent_folder: Path, retier_map: RetierMap,
                 ticket_folders: list[Path]) -> tuple[list[FileChange], int, list[Path]]:
    """The change of the index, how many rows get a new place key, and the `tickets/` folders below the agent's folder
    (among `ticket_folders`) that are places of the index."""
    index = paths.TICKETS_DIR / INDEX_NAME
    rows = read_json(index)
    if not isinstance(rows, dict):
        return [], 0, []
    keys = {row.get("place_key") for row in rows.values() if isinstance(row, dict)}
    rekeyed: dict[str, str] = {}
    places = []
    for folder in ticket_folders:
        move = retier_map.move_of(folder, agent_folder)
        if move is not None and place_key(move[0]) in keys:
            rekeyed[place_key(move[0])] = place_key(move[1])
        if place_key(folder) in keys or (move is not None and place_key(move[0]) in keys):
            places.append(folder)
    count = 0
    for row in rows.values():
        if isinstance(row, dict) and row.get("place_key") in rekeyed:
            row["place_key"] = rekeyed[row["place_key"]]
            count += 1
    if not count:
        return [], 0, places
    text = json.dumps({key: rows[key] for key in sorted(rows)}, ensure_ascii=False, indent=1)
    return [FileChange(index, f"tickets/{INDEX_NAME}", text=text)], count, places


def page_boxes(agent_folder: Path, retier_map: RetierMap, pages: list[Path]) -> list[FileChange]:
    """The new names of the boxes of the `pages` that move. A box already under the new name is left as it is."""
    changes = []
    for page in pages:
        move = retier_map.move_of(page, agent_folder)
        if move is None:
            continue
        old, new = page_box(move[0]), page_box(move[1])
        if old.is_file() and not new.exists():
            changes.append(FileChange(old, f"page-store/{old.name}", rename_to=new))
    return changes


def favorites(agent_folder: Path, retier_map: RetierMap) -> tuple[list[FileChange], int]:
    """The change of the list of favorites and how many of its lines move. A line written from `~` stays so."""
    try:
        text = paths.FAVORITES_PATH.read_text(encoding="utf-8")
    except FileNotFoundError:
        return [], 0
    count = 0
    lines = []
    for line in text.splitlines(keepends=True):
        written = line.rstrip("\r\n")
        path = Path(written.strip()).expanduser()
        moved = retier_map.moved_path(path, agent_folder) if path.is_absolute() else None
        if moved is None:
            lines.append(line)
            continue
        count += 1
        if written.strip().startswith("~") and moved.is_relative_to(Path.home()):
            lines.append(f"~/{moved.relative_to(Path.home()).as_posix()}{line[len(written):]}")
        else:
            lines.append(f"{moved}{line[len(written):]}")
    if not count:
        return [], 0
    return [FileChange(paths.FAVORITES_PATH, "config/favorites.txt", text="".join(lines))], count


def place_key(tickets_folder: Path) -> str:
    """The key the ticket index names a place by (= the same as `tickets/ticket_places.key_of`)."""
    return hashlib.sha256(str(tickets_folder).encode("utf-8")).hexdigest()[:PLACE_KEY_LENGTH]


def page_box(page: Path) -> Path:
    """The file of a page's box in the page store (= the same name as the page store of `routes/files.py`)."""
    return paths.PAGE_STORE_DIR / (hashlib.sha256(str(page).encode()).hexdigest() + ".json")
