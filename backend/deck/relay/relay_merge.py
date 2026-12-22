"""The answer of a door that reads several books, with the answers of the same door of the machine that keeps some of them put in: each list continues the list of this
machine in the order that machine gave it (each machine's door puts its books in the order of its own rules, the one order a door has), the counts add. Pure. Used by
`relay_join.py`; each function is the merge of one door (`routes/deck.py` and `routes/deck_operator.py` name it where they read).
"""
from __future__ import annotations

from typing import Any, Iterable

def _added(local: dict[str, Any], answers: Iterable[dict[str, Any]], *lists: str, counts: tuple[str, ...] = ()) -> dict[str, Any]:
    merged = dict(local)
    answered = list(answers)
    for name in lists:
        merged[name] = [*local.get(name, []), *(row for answer in answered for row in answer.get(name, []))]
    for name in counts:
        merged[name] = local.get(name, 0) + sum(answer.get(name, 0) for answer in answered)
    return merged


def merge_mine(local: dict[str, Any], answers: list[dict[str, Any]]) -> dict[str, Any]:
    """`mine`: the rows, the rows put back, the bundles with no summary and the rows off the rules continue; the changes of Deck are this machine's own (told to the tab once)."""
    return _added(local, answers, "books", "items", "back_marked", "missing_summary", "off_rule", counts=("provisional_count",))


def merge_order(local: dict[str, Any], answers: list[dict[str, Any]]) -> dict[str, Any]:
    return _added(local, answers, "books", "items", counts=("provisional_count",))


def merge_review(local: dict[str, Any], answers: list[dict[str, Any]]) -> dict[str, Any]:
    return _added(local, answers, "books", "items")


def merge_marks(local: dict[str, Any], answers: list[dict[str, Any]]) -> dict[str, Any]:
    return _added(local, answers, "marks")


def merge_items(local: dict[str, Any], answers: list[dict[str, Any]]) -> dict[str, Any]:
    return _added(local, answers, "books", "items")


def merge_proposals(local: dict[str, Any], answers: list[dict[str, Any]]) -> dict[str, Any]:
    return _added(local, answers, "proposals")


def merge_missing_summary_count(local: dict[str, Any], answers: list[dict[str, Any]]) -> dict[str, Any]:
    return _added(local, answers, counts=("count",))


def merge_pictures(local: dict[str, Any], answers: list[dict[str, Any]]) -> dict[str, Any]:
    """The list of the screen: the pictures of the books of the other machine come after this machine's own."""
    return _added(local, answers, "books")


def merge_changes(local: dict[str, Any], answers: list[dict[str, Any]]) -> dict[str, Any]:
    """The changes a tab made that the operator has not seen, the other machine's among this machine's, newest first as each machine gives them."""
    merged = _added(local, answers, "changes")
    return {**merged, "changes": sorted(merged["changes"], key=lambda change: (change["at"], change["event_id"]), reverse=True)}


def merge_calendars(local: dict[str, Any], answers: list[dict[str, Any]]) -> dict[str, Any]:
    """The events of the calendars of the books (each with its `book`), the line of each book and the count of calendars not read."""
    return _added(local, answers, "events", "books", counts=("unread_calendars",))


def merge_labels(local: dict[str, Any], answers: list[dict[str, Any]]) -> dict[str, Any]:
    """The labels the books list, once each by name (the label of the other machine, which is read last, gives the note), by name."""
    notes = {label["name"]: label["note"] for label in local.get("labels", [])}
    for answer in answers:
        notes.update({label["name"]: label["note"] for label in answer.get("labels", [])})
    return {**local, "labels": [{"name": name, "note": notes[name]} for name in sorted(notes)]}


def _amounts(first: dict[str, float], second: dict[str, float]) -> dict[str, float]:
    return {name: first.get(name, 0.0) + second.get(name, 0.0) for name in ("head_pct", "children_pct", "hours", "pct")}


def merge_outlook(local: dict[str, Any], answers: list[dict[str, Any]]) -> dict[str, Any]:
    """The outlook: what the rows of the other machine's books add up to is added to the same account's figures here (the window and what is left of it are this machine's own)."""
    accounts = []
    for entry in local.get("accounts", []):
        merged = dict(entry)
        for answer in answers:
            part = next((other for other in answer.get("accounts", []) if other.get("account") == entry.get("account")), None)
            if part is not None:
                merged["planned"], merged["planned_open"], merged["actual"] = (_amounts(merged[name], part[name]) for name in ("planned", "planned_open", "actual"))
                merged["rows"] = merged.get("rows", 0) + part.get("rows", 0)
        remaining = merged.get("remaining_pct")
        merged["over"] = None if remaining is None else merged["planned_open"]["pct"] > remaining
        accounts.append(merged)
    return {**local, "accounts": accounts}
