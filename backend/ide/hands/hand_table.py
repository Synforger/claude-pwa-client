"""The table of the hands: one row for each hand a tab can reach a window with. A hand is added by writing its file in
this folder and putting one row here. Read by the doors of `tabs ide` (`routes/ide.py`)."""
from __future__ import annotations

from backend.ide.hands import clear_marks, mark_lines, open_file
from backend.ide.hands import list_breakpoints, list_tasks, read_debug_state, run_task
from backend.ide.hands import fill_timeline, open_url, review_scm
from backend.ide.hands import find_files, read_notebook
from backend.ide.hands._hand import Hand

_ROWS: tuple[Hand, ...] = (
    open_file.HAND,
    mark_lines.HAND,
    clear_marks.HAND,
    list_breakpoints.HAND,
    read_debug_state.HAND,
    list_tasks.HAND,
    run_task.HAND,
    open_url.HAND,
    review_scm.HAND,
    fill_timeline.HAND,
    find_files.HAND,
    read_notebook.HAND,
)

#: The kind of the hand → the hand.
HANDS: dict[str, Hand] = {hand.kind: hand for hand in _ROWS}
