"""The rows of the table `items` as they are written in the book moved into: a new number each, taken on from the last one there; the parent, the due day's
target and the tab-written words following the new numbers; the agents' ids written as they are now; the two keys that must stay one of a kind
(`permanent_key`, and `source_name` with `source_id`) told apart from the ones the book already holds. Pure. Used by `merge_plan.py`.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping, Sequence

from backend.deck.merge.destination_snapshot import DestinationSnapshot
from backend.deck.merge.merge_request import MergeRefused, MergeRequest
from backend.deck.merge.party_words import mark_tab, rewrite_party, rewrite_standing_key
from backend.deck.merge.row_references import TAB_WRITTEN_FIELDS, count_text_references, rewrite_follow, rewrite_text_references

#: The columns of `items` that hold a tier id (`owner`, `assignee`, `reviewer`), the id of the tab or the tier that asked (`counterpart_tab`) and the tier that closed a row (`hidden_by_tier`)
PARTY_COLUMNS = ("owner", "assignee", "reviewer", "counterpart_tab", "hidden_by_tier")
#: The columns a move leaves as written that can hold a `<book>#<n>` (the words of the operator and of the record, and the fields of the question): counted, told in the result
LEFT_AS_WRITTEN = ("title", "purpose", "deliverable", "request_text", "origin", "overview", "waiting_on", "conclusion")


@dataclass
class ItemsPlan:
    """`rows` are the moved rows ready to be written, `row_map` old number → new, `key_moves` the standing keys of the book moved into that are written as they are now (row → key),
    `collisions` the keys that had to be told apart, `left_as_written` how many rows still hold a `<book>#<n>` in each column of `LEFT_AS_WRITTEN`."""

    rows: list[dict[str, Any]] = field(default_factory=list)
    row_map: dict[int, int] = field(default_factory=dict)
    key_moves: dict[int, str] = field(default_factory=dict)
    collisions: list[dict[str, Any]] = field(default_factory=list)
    left_as_written: dict[str, int] = field(default_factory=dict)


def plan_items(request: MergeRequest, rows: Sequence[Mapping[str, Any]], snapshot: DestinationSnapshot) -> ItemsPlan:
    """The plan of the rows. Raises `MergeRefused` (`merge_export_invalid`) for a parent that is not among the rows."""
    ordered = sorted(rows, key=lambda row: row["id"])
    plan = ItemsPlan()
    first = snapshot.last_numbers["items"] + 1
    plan.row_map = {row["id"]: first + index for index, row in enumerate(ordered)}
    taken_keys = _plan_destination_keys(plan, snapshot, request)
    taken_sources = {(row.source_name, row.source_id) for row in snapshot.rows if row.source_name is not None}
    for row in ordered:
        moved = dict(row)
        moved["id"] = plan.row_map[row["id"]]
        moved["parent_id"] = _new_parent(row, plan.row_map)
        if row["parent_id"] is None:
            moved["position"] = row["position"] + snapshot.next_goal_position
        for column in PARTY_COLUMNS:
            moved[column] = rewrite_party(row.get(column), request.agent_ids)
        moved["counterpart_tab"] = mark_tab(moved["counterpart_tab"], request.machine)
        for column in TAB_WRITTEN_FIELDS:
            moved[column] = rewrite_text_references(row.get(column), request.book, request.into, plan.row_map)
        moved["due_follows"] = rewrite_follow(row.get("due_follows"), plan.row_map)
        _tell_keys_apart(plan, request, row, moved, taken_keys, taken_sources)
        for column in LEFT_AS_WRITTEN:
            if count_text_references(row.get(column), request.book):
                plan.left_as_written[column] = plan.left_as_written.get(column, 0) + 1
        plan.rows.append(moved)
    return plan


def _new_parent(row: Mapping[str, Any], row_map: Mapping[int, int]) -> int | None:
    if row["parent_id"] is None:
        return None
    if row["parent_id"] not in row_map:
        raise MergeRefused("merge_export_invalid", f"the row {row['id']} is under {row['parent_id']}, which is not in the export")
    return row_map[row["parent_id"]]


def _plan_destination_keys(plan: ItemsPlan, snapshot: DestinationSnapshot, request: MergeRequest) -> set[str]:
    """Write the standing keys of the book moved into as they are now (one that would meet another key stays as it is) into `plan.key_moves`. → every key it holds after that."""
    taken = {row.permanent_key for row in snapshot.rows if row.permanent_key}
    for row in snapshot.rows:
        turned = rewrite_standing_key(row.permanent_key, request.agent_ids)
        if row.permanent_key and turned and turned != row.permanent_key and turned not in taken:
            plan.key_moves[row.id] = turned
            taken.discard(row.permanent_key)
            taken.add(turned)
    return taken


def _tell_keys_apart(plan: ItemsPlan, request: MergeRequest, row: Mapping[str, Any], moved: dict[str, Any], taken_keys: set[str],
                     taken_sources: set[tuple[str | None, str | None]]) -> None:
    """Keep the key of a moved row from meeting one the book already holds: the key gets `@<machine>` (and the old number when that is taken too), recorded as a collision."""
    key = rewrite_standing_key(row.get("permanent_key"), request.agent_ids)
    if key:
        moved["permanent_key"] = _free(key, request, row["id"], taken_keys)
        taken_keys.add(moved["permanent_key"])
        if moved["permanent_key"] != key:
            plan.collisions.append({"kind": "permanent_key", "old_id": row["id"], "new_id": moved["id"], "was": key, "now": moved["permanent_key"]})
    else:
        moved["permanent_key"] = None
    if row.get("source_name") is None:
        return
    pair = (row["source_name"], row["source_id"])
    if pair in taken_sources:
        taken_ids = {source_id for name, source_id in taken_sources if name == row["source_name"]}
        moved["source_id"] = _free(row["source_id"], request, row["id"], taken_ids)
        plan.collisions.append({"kind": "source", "old_id": row["id"], "new_id": moved["id"], "was": row["source_id"], "now": moved["source_id"]})
    taken_sources.add((row["source_name"], moved["source_id"]))


def _free(text: str, request: MergeRequest, old_id: int, taken: set[str]) -> str:
    if text not in taken:
        return text
    marked = f"{text}@{request.machine}"
    return marked if marked not in taken else f"{marked}-{old_id}"
