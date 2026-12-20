"""The proposals of a book as the JSON the operator's screen reads: each bundle with the tab and whether it is alive (`tab_alive`, which decides whether the screen offers "Talk ›" or the button that takes the proposal back), its tier, the summary, the reason, the context and its live entries, each entry
with the row it is about, the way from the goal to that row, what its decision would be refused for now (`problems`, codes: the one function that says what a confirming is
refused for, `confirm_problems`; the bundle's `blocked` counts the entries that have some) and, for a change, what it would write (`from` and `to` for each field, the
parents by name) and the reason of a cancel. The provisional rows that are in no proposal stand in one bundle of their own with no id.
Used by `doors/your_turn.py` and `routes/deck.py`.
"""
from __future__ import annotations

from typing import Any, Mapping, Sequence

from backend.deck.doors.book_reader import path_of
from backend.deck.doors.row_view import row_json
from backend.deck.doors.tab_alive import tab_is_alive
from backend.deck.item import Item
from backend.deck.proposal import EntryKind, ProposalEntry
from backend.deck.rules.proposal_rules import CANCEL, back_to_of, changes_left, tier_of
from backend.deck.service import proposal_service
from backend.deck.store.deck_database import DeckDatabase


def _parent(by_id: Mapping[int | None, Item], parent_id: int | None) -> dict[str, Any] | None:
    found = by_id.get(parent_id)
    return None if found is None else {"id": found.id, "level": found.level.value, "title": found.title}


def _entry_json(book: str, entry: ProposalEntry | None, item: Item, by_id: Mapping[int | None, Item], labels: Mapping[int, Sequence[str]],
                problems: Sequence[str] = ()) -> dict[str, Any]:
    shown: dict[str, Any] = {"id": entry.id if entry else None, "kind": (entry.kind if entry else EntryKind.ADD).value,
                             "item": row_json(book, item, labels.get(item.id or 0, ())), "path": path_of(item, by_id),
                             "changes": {}, "cancel": None, "back_to": None, "problems": list(problems)}
    if entry is not None and (back := back_to_of(entry)) is not None:
        shown["back_to"] = back.value
    if entry is not None and entry.kind is EntryKind.CHANGE:
        for name, value in changes_left(entry, item).items():
            if name == CANCEL:
                shown["cancel"] = value
            elif name == "parent_id":
                shown["changes"][name] = {"from": _parent(by_id, item.parent_id), "to": _parent(by_id, value)}
            else:
                shown["changes"][name] = {"from": getattr(item, name), "to": value}
    return shown


def proposals_json(book: str, database: DeckDatabase, items: Sequence[Item], labels: Mapping[int, Sequence[str]]) -> list[dict[str, Any]]:
    """The proposals of the book that still have something to decide, oldest first, and last the provisional rows that are in none."""
    by_id: Mapping[int | None, Item] = {item.id: item for item in items}
    live_bundles = proposal_service.live_proposals(database)
    loose = proposal_service.unbundled_provisional(database)
    with database.reading() as connection:
        refused = {(entry.id if entry else None, item.id): proposal_service.entry_problems(connection, entry, item)
                   for _, live in live_bundles for entry, item in live}
        refused.update({(None, item.id): proposal_service.entry_problems(connection, None, item) for item in loose})
    shown = [{"id": bundle.id, "book": book, "name": bundle.name, "tab": bundle.tab, "tab_alive": tab_is_alive(bundle.tab), "reason": bundle.reason, "summary": bundle.summary,
              "since_last": bundle.since_last, "now_state": bundle.now_state, "if_passed": bundle.if_passed, "context": bundle.context, "tier": tier_of(bundle, live[0][1].owner), "created_at": bundle.created_at,
              "entries": [_entry_json(book, entry, item, by_id, labels, refused[(entry.id, item.id)]) for entry, item in live]}
             for bundle, live in live_bundles]
    if loose:
        shown.append({"id": None, "book": book, "name": "", "tab": None, "tab_alive": False, "reason": "", "summary": "", "since_last": "", "now_state": "", "if_passed": "", "context": "", "tier": loose[0].owner or None,
                      "created_at": min(item.created_at for item in loose), "entries": [_entry_json(book, None, item, by_id, labels, refused[(None, item.id)]) for item in loose]})
    for bundle in shown:
        bundle["blocked"] = sum(1 for entry in bundle["entries"] if entry["problems"])
    return shown


def proposals_of_caller(shown: Sequence[dict[str, Any]], tier_id: str, tab_id: str) -> list[dict[str, Any]]:
    """The bundles of `proposals_json` that are the caller's: those of its tier, whichever of the tier's tabs put them forward, and those
    its own tab put forward."""
    return [bundle for bundle in shown if bundle["tier"] == tier_id or bundle["tab"] == tab_id]
