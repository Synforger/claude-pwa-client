"""Which conversation records each tab has had, kept after the tab closes: one JSON line `{"tab", "path", "parent"}` for every
record a tab was bound to. `parent` is the id of the tab that opened it when it is a child tab, and the empty text for any other
tab; a line written before the key existed has no `parent`, so its parent is not known. The bindings hold only the open tabs'
current record and `history.py` the last few ended ones, so the cost of a closed child's work could not be found otherwise.
Written by `jsonl_watcher.confirm_bind`, read by `tickets/ticket_tally_line.py` and `deck/doors/actual_fill.py`.
"""
from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import NamedTuple

from backend._common.paths import TAB_RECORDS_PATH

logger = logging.getLogger(__name__)


class Held(NamedTuple):
    """A record a tab was bound to. `parent` is None for a line written before the key existed (the parent is not known), the
    empty text for a tab that is no child's, else the parent's tab id."""

    tab: str
    path: Path
    parent: str | None


def add(tab: str, record: Path, parent: str = "") -> None:
    """Note that `tab` (a child of `parent`, when it is one) was bound to `record`. A failure is logged: the binding itself must
    go on."""
    try:
        TAB_RECORDS_PATH.parent.mkdir(parents=True, exist_ok=True)
        with TAB_RECORDS_PATH.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps({"tab": tab, "path": str(record), "parent": parent}, ensure_ascii=False) + "\n")
    except OSError:
        logger.warning("tab_records: not written for %s", tab, exc_info=True)


def of(tab: str) -> list[Path]:
    """Every record noted for `tab`, each once, in the order they were first noted."""
    found: dict[str, Path] = {}
    try:
        with TAB_RECORDS_PATH.open(encoding="utf-8") as handle:
            for line in handle:
                try:
                    row = json.loads(line)
                except ValueError:
                    continue
                if isinstance(row, dict) and row.get("tab") == tab and isinstance(row.get("path"), str):
                    found.setdefault(row["path"], Path(row["path"]))
    except OSError:
        return []
    return list(found.values())


def of_every_tab() -> dict[str, list[Path]]:
    """`of` for every tab at once, from one reading of the file: the records noted for each tab, each once, in the order
    they were first noted."""
    found: dict[str, dict[str, Path]] = {}
    try:
        with TAB_RECORDS_PATH.open(encoding="utf-8") as handle:
            for line in handle:
                try:
                    row = json.loads(line)
                except ValueError:
                    continue
                if isinstance(row, dict) and isinstance(row.get("tab"), str) and isinstance(row.get("path"), str):
                    found.setdefault(row["tab"], {}).setdefault(row["path"], Path(row["path"]))
    except OSError:
        return {}
    return {tab: list(paths.values()) for tab, paths in found.items()}


def _rows() -> list[Held]:
    """Every line, each (tab, record) once: a line with a parent replaces an earlier one of the same pair that had none."""
    found: dict[tuple[str, str], Held] = {}
    try:
        with TAB_RECORDS_PATH.open(encoding="utf-8") as handle:
            for line in handle:
                try:
                    row = json.loads(line)
                except ValueError:
                    continue
                if not (isinstance(row, dict) and isinstance(row.get("tab"), str) and isinstance(row.get("path"), str)):
                    continue
                parent = row.get("parent") if isinstance(row.get("parent"), str) else None
                key = (row["tab"], row["path"])
                if key not in found or (found[key].parent is None and parent is not None):
                    found[key] = Held(row["tab"], Path(row["path"]), parent)
    except OSError:
        return []
    return list(found.values())


def descendants_of(tab: str) -> list[Held]:
    """The records of the child tabs of `tab`, of their children and so on, each once, in the order they were first noted. A tab
    is a child of `tab` by the `parent` of a line; a line that has none is not followed (see `unplaced`)."""
    rows = _rows()
    family = {tab}
    while True:
        more = {row.tab for row in rows if row.parent in family} - family
        if not more:
            return [row for row in rows if row.tab != tab and row.tab in family]
        family |= more


def unplaced() -> list[Held]:
    """The records whose line has no `parent` key: they were noted before the key existed, so whether they belong to a child of
    some tab is not known."""
    return [row for row in _rows() if row.parent is None]
