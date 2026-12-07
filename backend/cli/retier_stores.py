"""The state files `cpc retier` moves to new tiers: what changes in each, the copy taken before, and the write. Called by
`retier.py`.

The fields that hold a tier or a path inside an agent's folder:

- `data/session_meta.json`: each tab's `tier` and `tier_tab`, for the tabs of the agent (= its `agent_id`)
- `data/tier_tabs.json`: the tiers the agent has had a tab for
- `tickets/<id>.jsonl` (the place outside every boundary, and each boundary's `tickets/` folder below the agent's folder):
  the `tier` of each line whose tab is the agent's, or whose tab this machine does not know (= closed, or of the other
  machine; such lines are counted apart)
- `tickets/index.json`: the `place_key` of a boundary's `tickets/` folder that moved (= a hash of the folder's path)
- `page-store/<hash>.json`: the box of a page that moved (= named by a hash of the page's path)

The configuration is the operator's file and is not written; the lines to change by hand are only listed.

This file reads the state files as text and imports nothing that loads the backend's state: importing that would write
`session_meta.json` from what the backend holds. So the two hashes are written here again, the same as the client's
(`tickets/ticket_places.key_of` and the page store of `routes/files.py`); a test holds them equal.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
from dataclasses import dataclass, field
from pathlib import Path

from backend._common import paths
from backend.cli.retier_map import RetierMap
from backend.tickets.ticket_entry import to_line

#: How long a ticket place key is (= `tickets/ticket_places.KEY_LENGTH`)
PLACE_KEY_LENGTH = 16
#: The folder name of a place's tickets, and the index of every ticket
TICKETS_FOLDER = "tickets"
INDEX_NAME = "index.json"
#: The pages whose boxes the page store keeps
PAGE_SUFFIXES = (".html", ".htm")
#: Folders the walk of the agent's folder does not enter
UNWALKED = ("node_modules",)


@dataclass
class FileChange:
    """What changes in one file: the moves to show, and the new text or the new name."""

    path: Path
    moves: list[tuple[str, str]] = field(default_factory=list)
    text: str | None = None
    rename_to: Path | None = None
    #: Moves of lines whose tab this machine does not know
    unknown_owner_count: int = 0


def owner_agents(config: dict, agent_folder: Path) -> set[str]:
    """The agents of the configuration whose folder (`cwd`) is `agent_folder` (= child agents sharing it included)."""
    agents = config.get("agents") if isinstance(config.get("agents"), dict) else {}
    return {agent_id for agent_id, agent in agents.items()
            if isinstance(agent, dict) and isinstance(agent.get("cwd"), str)
            and Path(agent["cwd"]).expanduser().resolve() == agent_folder}


def read_config() -> dict:
    try:
        loaded = json.loads(paths.CONFIG_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return loaded if isinstance(loaded, dict) else {}


def plan(agent_folder: Path, retier_map: RetierMap, agents: set[str]) -> list[FileChange]:
    """Every state file that changes, in a fixed order, with what changes in it. Nothing is written."""
    tabs = _tab_agents()
    pages, ticket_folders = _walk(agent_folder)
    index_change, moved_places = _index(agent_folder, retier_map, ticket_folders)
    changes = [
        _session_meta(retier_map, agents),
        _tier_tabs(retier_map, agents),
        *[_ticket_file(path, retier_map, agents, tabs) for folder in [paths.TICKETS_DIR, *moved_places]
          for path in sorted(folder.glob("*.jsonl"))],
        index_change,
        *_page_boxes(agent_folder, retier_map, pages),
    ]
    return [change for change in changes if change is not None and change.moves]


def config_lines(config: dict, agent_folder: Path, retier_map: RetierMap, agents: set[str]) -> list[tuple[str, str]]:
    """The lines of the configuration to change by hand: each agent's `tiers` keys and the `page_origin.folders` that
    name a folder of the agent's (= `<where>: <old> → <new>`)."""
    found = []
    for agent_id in sorted(agents):
        tiers = config["agents"][agent_id].get("tiers")
        for tier in tiers if isinstance(tiers, dict) else {}:
            moved = retier_map.moved(tier)
            if moved:
                found.append((f"agents.{agent_id}.tiers.{tier}", moved))
    origin = config.get("page_origin") if isinstance(config.get("page_origin"), dict) else {}
    if isinstance(origin.get("folder"), str) and isinstance(origin.get("folders"), list):
        base = Path(origin["folder"]).expanduser().resolve()
        for entry in origin["folders"]:
            moved = retier_map.moved_path(base / str(entry), agent_folder) if isinstance(entry, str) else None
            if moved is not None:
                found.append((f"page_origin.folders: {entry}", moved.relative_to(base).as_posix()))
    return found


def backup(changes: list[FileChange], stamp: str) -> list[Path]:
    """Copy each file that changes before it is written. A file of the client's state goes to
    `<backups>/retier-<stamp>/` with its path below the state folder; a ticket file of a boundary stays inside the
    boundary, in `<its tickets folder>/_backups/retier-<stamp>/`. → the folders written."""
    state_root = Path(os.path.commonpath([paths.DATA_DIR, paths.TICKETS_DIR, paths.PAGE_STORE_DIR]))
    folders: set[Path] = set()
    for change in changes:
        if change.path.is_relative_to(state_root):
            target = paths.BACKUPS_DIR / f"retier-{stamp}" / change.path.relative_to(state_root)
            folders.add(paths.BACKUPS_DIR / f"retier-{stamp}")
        else:
            target = change.path.parent / "_backups" / f"retier-{stamp}" / change.path.name
            folders.add(target.parent)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(change.path, target)
    return sorted(folders)


def write(changes: list[FileChange]) -> None:
    """Write each change: a file through a scratch file and a rename, a page box by its new name."""
    for change in changes:
        if change.rename_to is not None:
            os.replace(change.path, change.rename_to)
            continue
        scratch = change.path.with_name(f"{change.path.name}.retier.tmp")
        scratch.write_text(change.text or "", encoding="utf-8")
        os.replace(scratch, change.path)


def place_key(tickets_folder: Path) -> str:
    """The key the ticket index names a place by (= the same as `tickets/ticket_places.key_of`)."""
    return hashlib.sha256(str(tickets_folder).encode("utf-8")).hexdigest()[:PLACE_KEY_LENGTH]


def page_box(page: Path) -> Path:
    """The file of a page's box in the page store (= the same name as the page store of `routes/files.py`)."""
    return paths.PAGE_STORE_DIR / (hashlib.sha256(str(page).encode()).hexdigest() + ".json")


def _read_json(path: Path) -> object:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _tab_agents() -> dict[str, str]:
    """The agent of each tab this machine knows (= from `session_meta.json`)."""
    rows = _read_json(paths.SESSION_META_PATH)
    return {row["id"]: row.get("agent_id") for row in rows if isinstance(row, dict) and isinstance(row.get("id"), str)} \
        if isinstance(rows, list) else {}


def _session_meta(retier_map: RetierMap, agents: set[str]) -> FileChange | None:
    rows = _read_json(paths.SESSION_META_PATH)
    if not isinstance(rows, list):
        return None
    change = FileChange(paths.SESSION_META_PATH)
    for row in rows:
        if not isinstance(row, dict) or row.get("agent_id") not in agents:
            continue
        for name in ("tier", "tier_tab"):
            moved = retier_map.moved(row[name]) if isinstance(row.get(name), str) else None
            if moved:
                change.moves.append((row[name], moved))
                row[name] = moved
    change.text = json.dumps(rows, ensure_ascii=False, indent=2)
    return change


def _tier_tabs(retier_map: RetierMap, agents: set[str]) -> FileChange | None:
    record = _read_json(paths.TIER_TABS_PATH)
    if not isinstance(record, dict):
        return None
    change = FileChange(paths.TIER_TABS_PATH)
    for agent_id in sorted(set(record) & agents):
        tiers = [tier for tier in record[agent_id] if isinstance(tier, str)] if isinstance(record[agent_id], list) else []
        moved_tiers = set()
        for tier in tiers:
            moved = retier_map.moved(tier)
            if moved:
                change.moves.append((tier, moved))
            moved_tiers.add(moved or tier)
        record[agent_id] = sorted(moved_tiers)
    change.text = json.dumps({agent: record[agent] for agent in sorted(record)}, ensure_ascii=False, indent=2)
    return change


def _ticket_file(path: Path, retier_map: RetierMap, agents: set[str], tabs: dict[str, str]) -> FileChange:
    change = FileChange(path)
    lines = []
    for line in path.read_text(encoding="utf-8").splitlines(keepends=True):
        try:
            entry = json.loads(line)
        except ValueError:
            entry = None
        tier = entry.get("tier") if isinstance(entry, dict) else None
        owner = tabs.get(entry.get("tab")) if isinstance(entry, dict) else None
        moved = retier_map.moved(tier) if isinstance(tier, str) and tier else None
        if moved and (owner in agents or owner is None):
            change.moves.append((tier, moved))
            change.unknown_owner_count += owner is None
            lines.append(to_line({**entry, "tier": moved}))
        else:
            lines.append(line)
    change.text = "".join(lines)
    return change


def _index(agent_folder: Path, retier_map: RetierMap,
           ticket_folders: list[Path]) -> tuple[FileChange | None, list[Path]]:
    """The change of the index, and the `tickets/` folders below the agent's folder that are places of the index."""
    index = paths.TICKETS_DIR / INDEX_NAME
    rows = _read_json(index)
    if not isinstance(rows, dict):
        return None, []
    keys = {row.get("place_key") for row in rows.values() if isinstance(row, dict)}
    rekeyed: dict[str, str] = {}
    places = []
    for folder in ticket_folders:
        before = retier_map.path_before(folder, agent_folder)
        if place_key(folder) in keys:
            places.append(folder)
        if before is not None and place_key(before) in keys:
            rekeyed[place_key(before)] = place_key(folder)
            places.append(folder)
    change = FileChange(index)
    for row in rows.values():
        if isinstance(row, dict) and row.get("place_key") in rekeyed:
            change.moves.append((row["place_key"], rekeyed[row["place_key"]]))
            row["place_key"] = rekeyed[row["place_key"]]
    change.text = json.dumps({key: rows[key] for key in sorted(rows)}, ensure_ascii=False, indent=1)
    return change, sorted(set(places))


def _page_boxes(agent_folder: Path, retier_map: RetierMap, pages: list[Path]) -> list[FileChange]:
    changes = []
    for page in pages:
        before = retier_map.path_before(page, agent_folder)
        if before is None or not page_box(before).is_file() or page_box(page).exists():
            continue
        changes.append(FileChange(page_box(before), [(str(before), str(page))], rename_to=page_box(page)))
    return changes


def _walk(agent_folder: Path) -> tuple[list[Path], list[Path]]:
    """The pages and the `tickets/` folders below the agent's folder (= folders starting with `.` are not entered)."""
    pages, ticket_folders = [], []
    for folder, names, files in os.walk(agent_folder):
        names[:] = sorted(name for name in names if not name.startswith(".") and name not in UNWALKED)
        here = Path(folder)
        if here.name == TICKETS_FOLDER:
            ticket_folders.append(here)
        pages += [here / name for name in sorted(files) if name.lower().endswith(PAGE_SUFFIXES)]
    return pages, ticket_folders
