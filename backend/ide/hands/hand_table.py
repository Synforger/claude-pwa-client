"""The table of the hands: one row for each hand a tab can reach a window with. A hand is added by writing its file in
this folder and putting one row here. Read by the doors of `tabs ide` (`routes/ide.py`)."""
from __future__ import annotations

from backend.ide.hands import clear_marks, decorate_files, mark_lines, notify_operator, open_file, pick_options, show_tour
from backend.ide.hands._hand import Hand

_ROWS: tuple[Hand, ...] = (
    open_file.HAND,
    mark_lines.HAND,
    clear_marks.HAND,
    decorate_files.HAND,
    show_tour.HAND,
    notify_operator.HAND,
    pick_options.HAND,
)

#: The kind of the hand → the hand.
HANDS: dict[str, Hand] = {hand.kind: hand for hand in _ROWS}
