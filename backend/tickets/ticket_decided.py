"""The lines of a ticket that say what a tab decided and went on with, and the operator's asking for it to be undone. A decision
is an `added` line with `decided: true` whose first paragraph (= up to the first blank line) is exactly three lines: what was
decided, why, and how to undo it. What comes after the blank line (= the candidates and how it came about) is free. The
operator undoes a decision from the ticket screen; that is an `overturned` line that names the decision by its `at`
(`decided_at`) and carries an optional word of the operator's. Nothing here reads a file or the clock; `refuse_unless_shape` is the one thing that raises. Used by `ticket_service.py`,
`ticket_overturn.py`, `answer_delivery.py` and `relay_home.py`.
"""
from __future__ import annotations

from backend._common.errors import raise_error
from backend.tickets import ticket_entry
from backend.tickets.ticket_headline import first_paragraph

#: The lines of the first paragraph of a decision: what was decided, why, and how to undo it
DECIDED_LINES = 3


def shape_of(text: str) -> tuple[str, str, str] | None:
    """The three lines (what was decided, why, how to undo it) of the first paragraph of `text`; None when that paragraph is
    not exactly three lines (= a blank line, nothing, two lines or four are all refused)."""
    lines = [line.strip() for line in first_paragraph(text).splitlines()]
    return (lines[0], lines[1], lines[2]) if len(lines) == DECIDED_LINES else None


def refuse_unless_shape(text: str) -> None:
    """`ticket_decided_shape` (400) unless the first paragraph of `text` is exactly the three lines of a decision. Called before
    anything is judged, sent or written, on the machine the tab types it on and on the one that keeps the ticket."""
    if shape_of(text) is None:
        raise_error(400, "ticket_decided_shape",
                    "決めとして書き足す時は、 1 段目 (最初の空行まで) をちょうど 3 行にしてください。 順に「決めた事」「なぜ」「戻し方」"
                    " です (見出しの語は要りません)。 候補と経緯は空行の後に書きます")


def decision_at(entries: list[dict], decided_at: str) -> dict | None:
    """The line of a decision written at `decided_at`, None when no `added` line with `decided` has that time."""
    return next((entry for entry in entries if entry.get("kind") == ticket_entry.ADDED and entry.get("decided") is True
                 and entry.get("at") == decided_at), None)


def overturned_ats(entries: list[dict]) -> set[str]:
    """The `decided_at` of every decision the operator already asked to undo."""
    return {entry["decided_at"] for entry in entries
            if entry.get("kind") == ticket_entry.OVERTURNED and isinstance(entry.get("decided_at"), str)}


def overturn_line(entries: list[dict], decided_at: str) -> dict | None:
    """The `overturned` line for the decision written at `decided_at`, None when there is none."""
    return next((entry for entry in entries
                 if entry.get("kind") == ticket_entry.OVERTURNED and entry.get("decided_at") == decided_at), None)
