"""Reading a book into the rows the doors answer: every row with its labels, its marks, its why (`rules/why_of.py`), its place in the one order and what a project, a milestone and a theme come to (`doors/progress_view.py`), the themes and the milestones it sits under (`doors/place_view.py`), the
path from the goal to a row, and a row's whole picture (its lines, totals and marks). Reads only. Used by `routes/deck.py`,
`routes/deck_operator.py` and the pictures of the screens.
"""
from __future__ import annotations

from typing import Any

from backend.deck.doors.place_view import place_fields
from backend.deck.doors.progress_view import progress_fields
from backend.deck.doors.row_view import follow_json, link_json, row_json, totals_json, why_json
from backend.deck.item import Item
from backend.deck.refused import Refused
from backend.deck.rules.due_follows import EVENT_KIND, Follow, due_kind_of, parse_follow
from backend.deck.service import read_service
from backend.deck.store.deck_database import DeckDatabase
from backend.deck.vocabulary import State


def read_rows(database: DeckDatabase, book: str) -> list[dict[str, Any]]:
    """Every row of the book, by id."""
    marks = read_service.marks_of_all(database)
    behind_operator = read_service.operator_waits_of_all(database)
    labels = read_service.labels_by_item(database)
    ranks = {item.id: place for place, item in enumerate(read_service.ordered_items(database))}
    done_times = read_service.done_times_of_all(database)
    items = read_service.list_items(database)
    by_id = {item.id: item for item in items}
    state_times = read_service.state_times_of_all(database)
    derived = read_service.derived_of_all(database)
    situations = read_service.situations_of_all(database)
    theme_counts = read_service.theme_counts_of_all(database)
    milestone_progress = read_service.milestone_progress_of_all(database)
    links = read_service.list_links(database)
    event_titles = read_service.event_titles(database, [found.target for item in items if isinstance(found := parse_follow(item.due_follows), Follow) and found.kind == EVENT_KIND])
    return [{**row_json(book, item, labels.get(item.id or 0, ()), marks.get(item.id or 0, ()), ranks.get(item.id),
                        done_times.get(item.id or 0) if item.state is State.DONE else None),
             "why": why_json(item, by_id, company_book=database.is_company), "state_at": state_times.get(item.id or 0),
             "due_kind": due_kind_of(item), "due_follow": follow_json(item, by_id, event_titles), "operator_waits": behind_operator.get(item.id or 0, []),
             **progress_fields(item.id or 0, derived, situations, theme_counts, milestone_progress), **place_fields(item, by_id, links)}
            for item in items]


def path_of(item: Item, by_id: dict[int | None, Item]) -> list[dict[str, Any]]:
    """The rows above `item`, the goal first, each with its `permanent_key` (null unless it is a standing row) and its `assignee` and `owner`, from which the screen finds the tier a row stands in."""
    above: list[dict[str, Any]] = []
    current = by_id.get(item.parent_id) if item.parent_id is not None else None
    while current is not None:
        above.append({"id": current.id, "level": current.level.value, "title": current.title, "permanent_key": current.permanent_key,
                      "assignee": current.assignee, "owner": current.owner})
        current = by_id.get(current.parent_id) if current.parent_id is not None else None
    return list(reversed(above))


def read_one(database: DeckDatabase, book: str, item_id: int) -> dict[str, Any]:
    """The picture of one row: the row, the rows above it, its lines and its totals. Raises `Refused(["not_found"])`."""
    rows = {row["id"]: row for row in read_rows(database, book)}
    if item_id not in rows:
        raise Refused(["not_found"])
    by_id = {item.id: item for item in read_service.list_items(database)}
    return {"ok": True, "item": rows[item_id], "path": path_of(by_id[item_id], by_id),
            "links": [link_json(link) for link in read_service.links_of(database, item_id)],
            "totals": totals_json(read_service.totals_under(database, item_id))}
