"""Which conversation records each tab has had, kept after the tab closes: one JSON line `{"tab", "path"}` for every record a
tab was bound to. The bindings hold only the open tabs' current record and `history.py` the last few ended ones, so the cost
of a closed child's work could not be found otherwise. Written by `jsonl_watcher.confirm_bind`, read by
`tickets/ticket_tally_write.py`.
"""
from __future__ import annotations

import json
import logging
from pathlib import Path

from backend._common.paths import TAB_RECORDS_PATH

logger = logging.getLogger(__name__)


def add(tab: str, record: Path) -> None:
    """Note that `tab` was bound to `record`. A failure is logged: the binding itself must go on."""
    try:
        TAB_RECORDS_PATH.parent.mkdir(parents=True, exist_ok=True)
        with TAB_RECORDS_PATH.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps({"tab": tab, "path": str(record)}, ensure_ascii=False) + "\n")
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
