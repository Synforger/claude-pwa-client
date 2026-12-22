"""Where a row's number is written outside the tables' own keys, and how it is written after the move: the `<book>#<n>` a tab writes in its own
fields, the row a due day follows (`deadline:<n>`, `after:<n>`), the numbers a record line holds (`parent_id`, `other_id`, `prerequisite_id`, the
line a review mark names), and the keys of the push marks and of the saved pages (`turn:<book>:<n>`, `item:<book>:<n>`). A number that is not
in the map is left as it is. Pure. Used by `merge_plan.py` and `merge_rows.py`.
"""
from __future__ import annotations

import re
from typing import Any, Mapping

#: The fields a tab writes in its own words about a row: a `<book>#<n>` in them follows the row to its new number. The words of the request, the answers, the titles and the record are the
#: people's and stay as written (the other fields that can hold a `<book>#<n>` are counted, `merge_plan.py` `LEFT_AS_WRITTEN`).
TAB_WRITTEN_FIELDS = ("next_step", "description", "done_condition", "wait_condition", "done_evidence")
#: What a due day follows, by the kinds whose target is a row (`rules/due_follows.py`); `event:<id>` names an entry of a calendar and stays.
ROW_FOLLOW_KINDS = ("deadline", "after")
#: The record lines whose payload names a row, by kind: the words of the payload that hold the number of a row (a number, or `{from, to}`)
PAYLOAD_ROW_WORDS = {"created": ("parent_id",), "fields_changed": ("parent_id", "due_follows"), "link_added": ("other_id",), "link_removed": ("other_id",),
                     "dependency_resolved": ("prerequisite_id",), "dates_changed": ("due_follows",)}
REVIEW_LINE_WORD = "event_id"
PATROL_FOLLOW_WORD = "due_follow"

RowMap = Mapping[int, int]


def rewrite_text_references(text: str | None, book: str, into: str, row_map: RowMap) -> str | None:
    """`text` with each `<book>#<old>` of a row in `row_map` written `<into>#<new>`; a number not in the map stays."""
    if not text:
        return text
    pattern = re.compile(rf"(?<![\w-]){re.escape(book)}#(\d+)(?!\d)")
    return pattern.sub(lambda found: f"{into}#{row_map[int(found.group(1))]}" if int(found.group(1)) in row_map else found.group(0), text)


def count_text_references(text: str | None, book: str) -> int:
    """How many `<book>#<n>` the text holds."""
    return len(re.findall(rf"(?<![\w-]){re.escape(book)}#\d+(?!\d)", text)) if text else 0


def rewrite_follow(follow: str | None, row_map: RowMap) -> str | None:
    """`deadline:<n>` and `after:<n>` with the new number of the row; every other `due_follows` as it is."""
    if not follow:
        return follow
    kind, separator, target = follow.partition(":")
    if separator and kind in ROW_FOLLOW_KINDS and target.isdigit() and int(target) in row_map:
        return f"{kind}:{row_map[int(target)]}"
    return follow


def _row_number(value: Any, row_map: RowMap) -> Any:
    return row_map.get(value, value) if isinstance(value, int) and not isinstance(value, bool) else value


def _row_word(word: str, value: Any, row_map: RowMap) -> Any:
    if isinstance(value, dict):
        return {side: _row_word(word, inner, row_map) for side, inner in value.items()}
    return rewrite_follow(value, row_map) if word == "due_follows" and isinstance(value, str) else _row_number(value, row_map)


def rewrite_payload_rows(kind: str, payload: dict[str, Any], row_map: RowMap, event_map: RowMap) -> dict[str, Any]:
    """`payload` of a record line of `kind` with the numbers of rows and of record lines it holds written as they are after the move."""
    turned = dict(payload)
    for word in PAYLOAD_ROW_WORDS.get(kind, ()):
        if word in turned:
            turned[word] = _row_word(word, turned[word], row_map)
    if kind == "reviewed" and REVIEW_LINE_WORD in turned:
        turned[REVIEW_LINE_WORD] = _row_number(turned[REVIEW_LINE_WORD], event_map)
    patrol = turned.get(PATROL_FOLLOW_WORD)
    if kind == "patrolled" and isinstance(patrol, dict) and isinstance(patrol.get("target"), str):
        turned[PATROL_FOLLOW_WORD] = {**patrol, "target": rewrite_follow(patrol["target"], row_map)}
    return turned


def rewrite_changes_rows(changes: dict[str, Any], book: str, into: str, row_map: RowMap) -> dict[str, Any]:
    """The `changes` of an entry of a proposal with the parent and the words of the done condition written as they are after the move."""
    turned = dict(changes)
    if "parent_id" in turned:
        turned["parent_id"] = _row_number(turned["parent_id"], row_map)
    if isinstance(turned.get("done_condition"), str):
        turned["done_condition"] = rewrite_text_references(turned["done_condition"], book, into, row_map)
    return turned


def rewrite_push_key(key: str, book: str, into: str, row_map: RowMap, proposal_map: RowMap) -> str | None:
    """The key of a push mark of the moved book written for the book it moved into, `None` for the one-time `baseline` mark (the book moved into has its own).
    `turn:` and `done:` keys carry a row's number, `proposal:` the number of a bundle (or `loose`), `changed:` a tab and a day."""
    parts = key.split(":")
    if len(parts) < 3 or parts[1] != book:
        return None
    kind, tail = parts[0], parts[2:]
    if kind in ("turn", "done") and tail[0].isdigit() and int(tail[0]) in row_map:
        return ":".join([kind, into, str(row_map[int(tail[0])]), *tail[1:]])
    if kind == "proposal" and tail[0].isdigit() and int(tail[0]) in proposal_map:
        return f"proposal:{into}:{proposal_map[int(tail[0])]}"
    if kind in ("proposal", "changed"):
        return ":".join([kind, into, *tail])
    return None


def rewrite_view_key(page_key: str, book: str, into: str, row_map: RowMap) -> str | None:
    """The key of a saved page of a row (`item:<book>:<n>`) written for the book moved into; `None` for the page of the book itself (`book:<book>`), which the book moved into keeps its own of."""
    kind, _, rest = page_key.partition(":")
    name, _, number = rest.rpartition(":")
    if kind == "item" and name == book and number.isdigit() and int(number) in row_map:
        return f"item:{into}:{row_map[int(number)]}"
    return None
