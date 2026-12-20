"""Everything `cpc retier` would change for one agent's folder: reads the configuration, the state and the folder, and
writes nothing. Called by `retier.py`.

The changes of the state files are worked out in `retier_stores.py`, those of the Deck books in `retier_deck.py`, those of
`config.json` in `retier_config.py`. This file finds which agents own the folder and which tiers are theirs.
"""

from __future__ import annotations

import json
import os
import re
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

from backend._common import paths
from backend.accounts.tier_account_settings import tiers_holding
from backend.cli import retier_config, retier_deck, retier_stores
from backend.cli.retier_changes import FileChange
from backend.cli.retier_map import RetierMap

#: The folder name of a place's tickets
TICKETS_FOLDER = "tickets"
#: The pages whose boxes the page store keeps
PAGE_SUFFIXES = (".html", ".htm")
#: Folders the walk of the agent's folder does not enter (nor those whose name starts with `.`)
UNWALKED = ("node_modules",)
#: The indent of `config.json` when it has none to copy
DEFAULT_INDENT = 2


@dataclass(frozen=True)
class Plan:
    """What changes: the files, and the counts the command reports. `counts` has one entry for each place that holds a
    tier, in the order they are reported."""

    agent_count: int
    changes: list[FileChange]
    counts: dict[str, int]
    unknown_owner_count: int
    unknown_mark_count: int
    conflict_count: int
    unserved_page_count: int
    deck_folds: tuple[str, ...] = ()


def read_settings() -> dict:
    """The configuration as the file has it. Raises `OSError` or `ValueError` when it cannot be read as an object."""
    settings = json.loads(paths.CONFIG_PATH.read_text(encoding="utf-8"))
    if not isinstance(settings, dict):
        raise ValueError("the configuration does not hold an object")
    return settings


def owner_agents(settings: dict, agent_folder: Path) -> set[str]:
    """The agents of the configuration whose folder (`cwd`) is `agent_folder` (= child agents sharing it included)."""
    return {agent_id for agent_id, folder in _agent_folders(settings).items() if folder == agent_folder}


def build_plan(agent_folder: Path, retier_map: RetierMap, *, deck_only: bool = False) -> Plan:
    """The plan for the agents of `agent_folder`: every place that holds a tier, or with `deck_only` the Deck books alone
    (= for folders renamed already, whose other places are moved). Raises `OSError` or `ValueError` when a file cannot be
    read."""
    original = paths.CONFIG_PATH.read_text(encoding="utf-8")
    settings = read_settings()
    agents = owner_agents(settings, agent_folder)
    rows = retier_stores.read_json(paths.SESSION_META_PATH)
    record = retier_stores.read_json(paths.TIER_TABS_PATH)
    folders, pages = _walk(agent_folder)
    tab_agents = {row["id"]: row.get("agent_id") for row in (rows if isinstance(rows, list) else [])
                  if isinstance(row, dict) and isinstance(row.get("id"), str)}
    ticket_folders = [folder for folder in folders if folder.name == TICKETS_FOLDER]

    # the index first: it says which of the `tickets/` folders are places, whose files are then read
    index_changes, index_count, places = retier_stores.ticket_index(agent_folder, retier_map, ticket_folders)
    meta_changes, meta_count = retier_stores.session_meta(rows, retier_map, agents)
    record_changes, record_count = retier_stores.tier_tabs(record, retier_map, agents)
    ticket_changes, ticket_count, unknown_owner_count = retier_stores.tickets(retier_map, agents, tab_agents, places)
    box_changes = retier_stores.page_boxes(agent_folder, retier_map, pages)
    favorite_changes, favorite_count = retier_stores.favorites(agent_folder, retier_map)
    inside = [folder.relative_to(agent_folder).as_posix() for folder in folders]
    tiers = _known_tiers(settings, agent_folder, retier_map, agents, rows, record, inside)
    deck = retier_deck.plan(retier_map, agents, retier_deck.declared_books(settings), tiers.moving)
    deck_counts = {
        "Deck の行の持ち主・担当・常設の鍵": deck.row_count,
        "Deck の畳む常設の行": len(deck.folds),
        "Deck の保留の知らせの宛先": deck.notice_count,
    }
    if deck_only:
        return Plan(len(agents), deck.changes, deck_counts, 0, 0, 0, 0, tuple(deck.folds))
    config = retier_config.moved_config(settings, agent_folder, retier_map, agents, tiers)

    counts = {
        "タブの階層 (session_meta.json)": meta_count,
        "階層のタブの記録 (tier_tabs.json)": record_count,
        "票の行の階層": ticket_count,
        "票の索引の置き場の鍵": index_count,
        **deck_counts,
        "ページの保存箱": len(box_changes),
        "設定: 階層ごとのアカウントの行": config.account_count,
        "設定: 拡張の階層ごとの宛先の行": config.extension_count,
        "設定: 暦の階層ごとの行": config.calendar_count,
        "設定: エージェントの階層ごとの値の行": config.agent_tier_count,
        "設定: ページを配る folder の行": config.page_folder_count,
        "お気に入りの行": favorite_count,
    }
    changes = [*meta_changes, *record_changes, *ticket_changes, *index_changes, *deck.changes, *box_changes, *favorite_changes]
    if config.settings != settings:
        changes.append(FileChange(paths.CONFIG_PATH, "config/config.json",
                                  text=_as_written(config.settings, original)))
    return Plan(len(agents), changes, counts, unknown_owner_count, config.unknown_mark_count, config.conflict_count,
                retier_config.unserved_pages(settings, config.settings, agent_folder, retier_map, pages), tuple(deck.folds))


def _agent_folders(settings: dict) -> dict[str, Path]:
    agents = settings.get("agents") if isinstance(settings.get("agents"), dict) else {}
    return {agent_id: Path(agent["cwd"]).expanduser().resolve() for agent_id, agent in agents.items()
            if isinstance(agent, dict) and isinstance(agent.get("cwd"), str)}


def _tiers_of(settings: dict, agent_ids: set[str], rows: object, record: object) -> set[str]:
    """The tiers the state and the settings name for these agents."""
    found: set[str] = set()
    for row in rows if isinstance(rows, list) else []:
        if isinstance(row, dict) and row.get("agent_id") in agent_ids:
            found.update(row[name] for name in ("tier", "tier_tab") if isinstance(row.get(name), str))
    for agent_id in agent_ids:
        listed = record.get(agent_id) if isinstance(record, dict) else None
        found.update(tier for tier in (listed if isinstance(listed, list) else []) if isinstance(tier, str))
        agent = settings["agents"].get(agent_id)
        tiers = agent.get("tiers") if isinstance(agent, dict) else None
        found.update(tiers if isinstance(tiers, dict) else ())
    return found


def _with_holders(tiers: Iterable[str]) -> set[str]:
    """The tiers and every tier whose folder holds one of them."""
    return {holder for tier in tiers for holder in tiers_holding(tier)}


def _known_tiers(settings: dict, agent_folder: Path, retier_map: RetierMap, agents: set[str], rows: object,
                 record: object, inside: list[str]) -> retier_config.KnownTiers:
    """The tiers a mark may stand for: those the state names, the folders below the agent's folder as they are and as
    they were before the move, the old heads of the map, and the tiers holding any of these."""
    before = (retier_map.tier_before(folder) for folder in inside)
    moving = _with_holders([
        *_tiers_of(settings, agents, rows, record),
        *(tier for tier in before if tier is not None),
        *(folder for folder in inside if retier_map.moved(folder) is not None),
        *retier_map.old_heads,
    ])
    others = {agent_id: folder for agent_id, folder in _agent_folders(settings).items() if folder != agent_folder}
    elsewhere = _with_holders(_tiers_of(settings, set(others), rows, record))
    elsewhere |= {tier for tier in moving if any((folder / tier).is_dir() for folder in set(others.values()))}
    every = moving | elsewhere | _with_holders(inside) | {"normal"}
    every |= {moved for tier in moving if (moved := retier_map.moved(tier)) is not None}
    return retier_config.KnownTiers(frozenset(moving), frozenset(elsewhere), frozenset(every))


def _walk(agent_folder: Path) -> tuple[list[Path], list[Path]]:
    """The folders and the pages below the agent's folder."""
    folders: list[Path] = []
    pages: list[Path] = []
    for folder, names, files in os.walk(agent_folder):
        names[:] = sorted(name for name in names if not name.startswith(".") and name not in UNWALKED)
        here = Path(folder)
        folders += [here / name for name in names]
        pages += [here / name for name in sorted(files) if name.lower().endswith(PAGE_SUFFIXES)]
    return folders, pages


def _as_written(settings: dict, original: str) -> str:
    """The settings as text with the indent and the last newline the file had."""
    found = re.search(r"^([ \t]+)\S", original, re.MULTILINE)
    indent: int | str = DEFAULT_INDENT
    if found is not None:
        indent = "\t" if found.group(1).startswith("\t") else len(found.group(1))
    return json.dumps(settings, indent=indent, ensure_ascii=False) + ("\n" if original.endswith("\n") else "")
