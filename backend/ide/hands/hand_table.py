"""The table of the hands: one row for each hand a tab can reach a window with. A hand is added by writing its file in
this folder and putting one row here. Read by the doors of `tabs ide` (`routes/ide.py`)."""
from __future__ import annotations

from backend.ide.hands import (
    add_note, call_hierarchy, clear_marks, clear_notes, decorate_files, diff_proposal, file_facts, fill_timeline,
    find_files, hint, hover, lens, list_breakpoints, list_tasks, locate, mark_lines, notify_operator, open_file,
    open_url, pick_options, read_debug_state, read_notebook, review, review_clear, review_scm, run_task, show_tour,
)
from backend.ide.hands._hand import Hand

_ROWS: tuple[Hand, ...] = (
    open_file.HAND,
    mark_lines.HAND,
    clear_marks.HAND,
    diff_proposal.HAND,
    review.HAND,
    lens.HAND,
    hint.HAND,
    hover.HAND,
    review_clear.HAND,
    *locate.HANDS,
    call_hierarchy.HAND,
    file_facts.SYMBOLS,
    file_facts.PROBLEMS,
    add_note.HAND,
    clear_notes.HAND,
    decorate_files.HAND,
    show_tour.HAND,
    notify_operator.HAND,
    pick_options.HAND,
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
