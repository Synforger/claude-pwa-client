"""What the push to the operator's device may tell: the lines of "your turn" that are in a book now (a question, a bundle of proposals, a
sitting of changes a tab made on its own) and the rows the operator asked for that are done, each with a key that names it for good, and
which of them are new (not marked yet). Pure. Used by `doors/push_look.py`.
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass
from enum import Enum
from typing import Any, Iterable, Mapping, Sequence
from urllib.parse import quote

from backend.deck.item import Item
from backend.deck.vocabulary import OPERATOR, Level, State

# The mark that says a book was looked at once: what was in it then is marked without being told (the first look must not send a
# whole book's old rows as if they had just come).
BASELINE_KEY = "baseline"
# The bundle of provisional rows that are in no proposal has no id.
LOOSE_BUNDLE = "loose"
# The length of the mark of the question a task asks, in the key of its line (`turn_key`).
QUESTION_MARK_LENGTH = 12


class LineKind(Enum):
    TURN = "turn"
    DONE = "done"


@dataclass(frozen=True, slots=True)
class PushLine:
    """One thing to tell: the key that names it (the same thing has the same key at every look), whether it is "your turn" or "done", and the title that is shown."""

    key: str
    kind: LineKind
    title: str
    # The same-origin path that opens this one row's card (a done row has one; a line of "your turn" opens the whole screen instead).
    row_url: str | None = None


def row_open_url(book: str, item_id: int) -> str:
    """The path that opens one row's card in the client (`/?deck=item&book=<the book's name>&id=<the row's number>`)."""
    return f"/?deck=item&book={quote(book, safe='')}&id={item_id}"


def turn_key(book: str, row: Mapping[str, Any]) -> str:
    """The key of an open question in the marks: `turn:<book>:<id>` for a request made for the operator, and for a task that waits on them the
    same with a short mark of the question it asks now (its words and its day), so that a second question on the same task is told again."""
    key = f"turn:{book}:{row['id']}"
    if row.get("level") != Level.TASK.value:
        return key
    asked = f"{row.get('wait_condition') or ''}\n{row.get('question_due') or ''}"
    return f"{key}:{hashlib.sha256(asked.encode('utf-8')).hexdigest()[:QUESTION_MARK_LENGTH]}"


def turn_title(row: Mapping[str, Any]) -> str:
    """What a line of an open question shows: the question a task asks (its `wait_condition`), else the row's title (a request made for the
    operator is titled with its question)."""
    return (row.get("wait_condition") or row["title"]) if row.get("level") == Level.TASK.value else row["title"]


def turn_lines(book: str, your_turn: Mapping[str, Any], sittings: Mapping[tuple[str, str], str]) -> list[PushLine]:
    """The lines of the picture of "your turn" (`doors/your_turn.py`, which says what waits for the operator): the open rows and the
    bundles of proposals in its order, then each sitting of changes (by the tab and day, with the title of the row its newest line is about)."""
    lines = [PushLine(turn_key(book, row["item"]), LineKind.TURN, turn_title(row["item"])) for row in your_turn["open"]]
    for bundle in your_turn["proposals"]:
        title = bundle["summary"] or (bundle["entries"][0]["item"]["title"] if bundle["entries"] else bundle["name"])
        lines.append(PushLine(f"proposal:{book}:{LOOSE_BUNDLE if bundle['id'] is None else bundle['id']}", LineKind.TURN, title))
    lines.extend(PushLine(f"changed:{book}:{writer}:{day}", LineKind.TURN, title) for (writer, day), title in sittings.items())
    return lines


def done_lines(book: str, items: Iterable[Item]) -> list[PushLine]:
    """The rows the operator asked for (they keep the words of the request) that are done and not the operator's own: the operator's own
    answers are known to them already."""
    return [PushLine(f"done:{book}:{item.id}", LineKind.DONE, item.title,
                     row_open_url(book, item.id) if item.id is not None else None)
            for item in items if item.state is State.DONE and item.request_text and item.assignee != OPERATOR]


def new_lines(lines: Sequence[PushLine], marked: set[str]) -> list[PushLine]:
    """The lines whose key is not marked, in the order given."""
    return [line for line in lines if line.key not in marked]
