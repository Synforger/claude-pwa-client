"""What changes in `config.json` when `cpc retier` moves an agent's tiers, as functions of what was read: no file is
written here. Called by `retier_plan.py`.

- `tier_accounts.tiers`, each `extensions[].urls.tiers` and `calendar.tiers`: rows keyed by the mark of a tier
  (`tier_mark`). A mark cannot be turned back into its tier, so the marks of every tier the caller knows are made and
  compared. A row whose tier an agent outside this move also has is kept and copied under the new mark; a mark of no
  known tier stays
- `agents.<id>.tiers` of the moving agents: keyed by the tier's path
- `page_origin.folders`: a line that names a folder of the agent's that moves. A line with `*` above that folder names no
  folder of the agent's and is not rewritten; the pages it stops serving are counted (`unserved_pages`)

A row whose new key is already there with another value is left as it is and counted.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass
from pathlib import Path

from backend._common.page_folders import is_served
from backend.accounts.tier_account_settings import above_marks, tier_mark
from backend.cli.retier_map import RetierMap


@dataclass(frozen=True)
class KnownTiers:
    """The tiers a mark may stand for: `moving` (those of the agents being moved), `elsewhere` (those an agent outside
    this move has) and `every` (any tier at all that is known, old or new)."""

    moving: frozenset[str]
    elsewhere: frozenset[str]
    every: frozenset[str]


@dataclass(frozen=True)
class ConfigMove:
    """The settings after the move, how many rows of each part changed, how many marks stand for no known tier and how
    many rows were left because the new key was taken."""

    settings: dict
    account_count: int
    extension_count: int
    calendar_count: int
    agent_tier_count: int
    page_folder_count: int
    unknown_mark_count: int
    conflict_count: int


def moved_config(settings: dict, agent_folder: Path, retier_map: RetierMap, agents: set[str],
                 tiers: KnownTiers) -> ConfigMove:
    """The settings with the agents' tiers moved. `settings` is not changed."""
    new = copy.deepcopy(settings)
    marks = {tier_mark(tier): tier_mark(moved) for tier in tiers.moving if (moved := retier_map.moved(tier))}
    shared = {tier_mark(tier) for tier in tiers.elsewhere}
    known = {tier_mark(tier) for tier in tiers.every}
    unknown: set[str] = set()
    conflicts = account_count = extension_count = calendar_count = agent_tier_count = 0

    accounts = new.get("tier_accounts")
    if isinstance(accounts, dict) and isinstance(accounts.get("tiers"), dict):
        unknown |= set(accounts["tiers"]) - known
        accounts["tiers"], account_count, left = _rekeyed(accounts["tiers"], marks, shared)
        conflicts += left
        _move_above(accounts["tiers"], marks, retier_map, tiers)
    for extension in new.get("extensions") if isinstance(new.get("extensions"), list) else []:
        urls = extension.get("urls") if isinstance(extension, dict) else None
        if isinstance(urls, dict) and isinstance(urls.get("tiers"), dict):
            unknown |= set(urls["tiers"]) - known
            urls["tiers"], count, left = _rekeyed(urls["tiers"], marks, shared)
            extension_count += count
            conflicts += left
    calendar = new.get("calendar")
    if isinstance(calendar, dict) and isinstance(calendar.get("tiers"), dict):
        unknown |= set(calendar["tiers"]) - known
        calendar["tiers"], calendar_count, left = _rekeyed(calendar["tiers"], marks, shared)
        conflicts += left
    for agent_id in sorted(agents):
        agent = new["agents"][agent_id]
        if isinstance(agent.get("tiers"), dict):
            paths_moved = {tier: moved for tier in agent["tiers"] if (moved := retier_map.moved(tier))}
            agent["tiers"], count, left = _rekeyed(agent["tiers"], paths_moved, set())
            agent_tier_count += count
            conflicts += left
    page_folder_count = _move_page_folders(new, agent_folder, retier_map)
    return ConfigMove(new, account_count, extension_count, calendar_count, agent_tier_count, page_folder_count,
                      len(unknown), conflicts)


def unserved_pages(before: dict, after: dict, agent_folder: Path, retier_map: RetierMap, pages: list[Path]) -> int:
    """How many of the `pages` that move are served by the page origin now and would not be at their new place."""
    base = _page_base(before)
    if base is None:
        return 0
    old_folders = tuple(before["page_origin"]["folders"])
    new_folders = tuple(after["page_origin"]["folders"])
    count = 0
    for page in pages:
        move = retier_map.move_of(page, agent_folder)
        if move is None or not (move[0].is_relative_to(base) and move[1].is_relative_to(base)):
            continue
        old, new = (end.relative_to(base).as_posix() for end in move)
        count += is_served(old, old_folders) and not is_served(new, new_folders)
    return count


def _move_above(rows: dict, marks: dict[str, str], retier_map: RetierMap, tiers: KnownTiers) -> None:
    """Give each row that keeps the marks of the tiers above its own (`above`) the marks after the move: made again from
    the row's tier where the caller knows it, else each old mark replaced by its new one. Without this a row inside a
    hierarchy would look outside it once the hierarchy's tier moved."""
    paths = {tier_mark(tier): tier for tier in tiers.every}
    paths |= {tier_mark(moved): moved for tier in tiers.every if (moved := retier_map.moved(tier))}
    for mark, row in rows.items():
        if isinstance(row, dict) and isinstance(row.get("above"), list):
            row["above"] = (list(above_marks(paths[mark])) if mark in paths
                            else [marks.get(held, held) for held in row["above"]])


def _rekeyed(table: dict, moves: dict[str, str], shared: set[str]) -> tuple[dict, int, int]:
    """`table` with each key of `moves` renamed in its place (copied, for a key in `shared`).
    → (the table, how many rows changed, how many were left because the new key holds something else)."""
    result: dict = {}
    count = left = 0
    for key, value in table.items():
        new = moves.get(key)
        if new is None or new == key:
            result[key] = value
        elif new in table and table[new] != value:
            result[key] = value
            left += 1
        elif key in shared:
            result[key] = value
            if new not in table:
                result[new] = value
                count += 1
        else:
            result[new] = value
            count += 1
    return result, count, left


def _page_base(settings: dict) -> Path | None:
    """The page origin's folder when the settings list the folders it serves, else None (= it serves the whole folder, or
    there is no page origin)."""
    origin = settings.get("page_origin")
    if not isinstance(origin, dict) or not isinstance(origin.get("folder"), str):
        return None
    folders = origin.get("folders")
    if not isinstance(folders, list) or not all(isinstance(entry, str) for entry in folders):
        return None
    return Path(origin["folder"]).expanduser().resolve()


def _move_page_folders(settings: dict, agent_folder: Path, retier_map: RetierMap) -> int:
    """Rewrite the lines of `page_origin.folders` that name a folder that moves. → how many."""
    base = _page_base(settings)
    if base is None:
        return 0
    count = 0
    folders = []
    for entry in settings["page_origin"]["folders"]:
        moved = retier_map.moved_path(base / entry, agent_folder)
        if moved is not None and moved.is_relative_to(base):
            count += 1
            entry = moved.relative_to(base).as_posix()
        folders.append(entry)
    settings["page_origin"]["folders"] = folders
    return count
