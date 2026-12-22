"""What a move writes, worked out whole before anything is written: for each table the rows as they are written in the book moved into, the map of old
numbers to new ones, and what the operator's side must read (the double candidates, the keys told apart, the words that still name a row by its old number).
Pure over the export and the snapshot of the book moved into, so a `dry` run and an `apply` run say the same. Used by `merge_run.py`.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping

from backend.deck.merge.destination_snapshot import DestinationSnapshot
from backend.deck.merge.duplicate_candidates import find_duplicates
from backend.deck.merge.merge_request import MergeRefused, MergeRequest
from backend.deck.merge.plan_items import plan_items
from backend.deck.merge.plan_other import (plan_item_labels, plan_labels, plan_links, plan_notices, plan_proposal_entries, plan_proposals, plan_push_marks,
                                           plan_questions, plan_views)
from backend.deck.merge.plan_record import plan_record
from backend.deck.merge.book_export import CARRIED_TABLES


@dataclass
class MergePlan:
    """`tables` are the rows to write by table, ready; `row_map` old number → new; `key_moves` the standing keys of the book moved into to write as they are now; the rest is what the result tells."""

    tables: dict[str, list[dict[str, Any]]] = field(default_factory=dict)
    row_map: dict[int, int] = field(default_factory=dict)
    key_moves: dict[int, str] = field(default_factory=dict)
    duplicates: list[dict[str, Any]] = field(default_factory=list)
    collisions: list[dict[str, Any]] = field(default_factory=list)
    left_as_written: dict[str, int] = field(default_factory=dict)
    renamed_proposals: list[dict[str, Any]] = field(default_factory=list)

    def counts(self) -> dict[str, int]:
        """How many rows of each table are written (the moved ones; the record counts the line that says where a row came from too)."""
        return {table: len(rows) for table, rows in self.tables.items()}


def build_plan(request: MergeRequest, export: Mapping[str, Any], snapshot: DestinationSnapshot, moved_at: str) -> MergePlan:
    """The plan of moving every table of `export` (`book_export.export_book`) into the book `snapshot` is of. Raises `MergeRefused` (`merge_export_invalid`) for an export that is not whole."""
    tables = export.get("tables")
    if not isinstance(tables, dict) or any(not isinstance(tables.get(name), list) for name in CARRIED_TABLES):
        raise MergeRefused("merge_export_invalid", "the export misses a table")
    items = plan_items(request, tables["items"], snapshot)
    record = plan_record(request, tables["items"], tables["events"], items.row_map, snapshot.last_numbers["events"] + 1, moved_at)
    proposals, proposal_map, renamed = plan_proposals(tables["proposals"], request, snapshot)
    plan = MergePlan(row_map=items.row_map, key_moves=items.key_moves, collisions=items.collisions, left_as_written=items.left_as_written,
                     renamed_proposals=renamed)
    plan.tables = {
        "items": items.rows,
        "links": plan_links(tables["links"], items.row_map),
        "labels": plan_labels(tables["labels"], request),
        "item_labels": plan_item_labels(tables["item_labels"], items.row_map),
        "events": record.events,
        "pending_notices": plan_notices(tables["pending_notices"], request, items.row_map),
        "proposals": proposals,
        "proposal_entries": plan_proposal_entries(tables["proposal_entries"], request, items.row_map, proposal_map),
        "questions": plan_questions(tables["questions"], request, items.row_map),
        "views": plan_views(tables["views"], request, items.row_map),
        "push_marks": plan_push_marks(tables["push_marks"], request, items.row_map, proposal_map),
        "calendar_entries": [dict(row) for row in tables["calendar_entries"]],
    }
    plan.duplicates = find_duplicates(tables["items"], snapshot.rows, items.row_map)
    return plan
