"""The table of the hands: one row for each hand a tab can reach a window with. A hand is added by writing its file in
this folder and putting one row here. Read by the doors of `tabs ide` (`routes/ide.py`)."""
from __future__ import annotations

from backend.ide.hands import clear_marks, diff_proposal, mark_lines, open_file
from backend.ide.hands._hand import Hand

_ROWS: tuple[Hand, ...] = (
    open_file.HAND,
    mark_lines.HAND,
    clear_marks.HAND,
    diff_proposal.HAND,
)

#: The kind of the hand → the hand.
HANDS: dict[str, Hand] = {hand.kind: hand for hand in _ROWS}
