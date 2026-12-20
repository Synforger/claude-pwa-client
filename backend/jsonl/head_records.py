"""The conversation records of one tab, whole: those noted for the tab, its ended conversations and the one it runs (a tab
changes its conversation at a rollover, so the work of a tab may run through several). Called by `deck/doors/actual_fill.py`
(the actuals of a row) and `child_watch/usage_sensors.py` (the consumption of a child tab), so that both count the same
records.
"""
from __future__ import annotations

from pathlib import Path

from backend.jsonl import history, jsonl_watcher, tab_records


def head_records(tab: str, noted: list[Path] | None = None) -> list[Path]:
    """The records of every conversation of `tab` that exist as files, each once, in the order: noted, ended, running.
    `noted` is what `tab_records.of(tab)` gives, for a caller that read it for many tabs at once
    (`tab_records.of_every_tab`); None reads it here."""
    now = jsonl_watcher.get_jsonl_for(tab)
    found = [*(tab_records.of(tab) if noted is None else noted),
             *(path for path, _base in history.ended(tab) if path is not None), *([now] if now is not None else [])]
    return list({str(path): path for path in found if path.is_file()}.values())
