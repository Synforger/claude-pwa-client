"""The table of the hands: one row for each hand a tab can reach a window with. A hand is added by writing its file in
this folder and putting one row here. Read by the doors of `tabs ide` (`routes/ide.py`)."""
from __future__ import annotations

from backend.ide.hands import (
    add_note, call_hierarchy, clear_marks, clear_notes, diff_proposal, file_facts, hint, hover, lens, locate,
    mark_lines, open_file, review, review_clear,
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
)

#: The kind of the hand → the hand.
HANDS: dict[str, Hand] = {hand.kind: hand for hand in _ROWS}
