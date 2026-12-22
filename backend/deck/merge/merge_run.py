"""One move of a book into a book of this machine, from the export the other machine gave: the plan is made whole, and a `dry` run says what it would write while an `apply` run writes it, in one transaction, after the
day's copy of the book moved into is made. Nothing here reaches the other machine and nothing keeps the run (`doors/merge_on_start.py` does). Used by `doors/merge_on_start.py` and the test.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping

from backend.deck.merge.destination_rewrite import count_rewrites
from backend.deck.merge.destination_snapshot import read_snapshot
from backend.deck.merge.merge_plan import MergePlan, build_plan
from backend.deck.merge.merge_request import MergeRefused, MergeRequest
from backend.deck.merge.merge_write import check_columns, write_plan
from backend.deck.store.daily_backup import ensure_daily_copy
from backend.deck.store.deck_database import DeckDatabase


@dataclass(frozen=True, slots=True)
class MergeOutcome:
    """`result` is what the run tells (JSON); `row_map` is the old number → new of every moved row, kept only for an applied move."""

    result: dict[str, Any]
    row_map: dict[int, int]


def run_merge(request: MergeRequest, export: Mapping[str, Any], database: DeckDatabase) -> MergeOutcome:
    """Plan the move of `export` into `database`, and write it when `request` says `apply`. Raises `MergeRefused` for a book inside a boundary, an export that is not whole and a schema that differs;
    nothing is written then."""
    if database.is_company:
        raise MergeRefused("merge_book_in_boundary", request.into)
    moved_at = database.now()
    with database.reading() as connection:
        snapshot = read_snapshot(connection)
    plan = build_plan(request, export, snapshot, moved_at)
    check_columns(database, plan)
    with database.reading() as connection:
        rewritten = count_rewrites(connection, request.agent_ids, plan.key_moves)
    result = _result(request, export, plan, rewritten)
    if not request.is_apply:
        return MergeOutcome(result, {})
    ensure_daily_copy(Path(database.path), database.today())
    result["written"] = write_plan(database, request, plan)
    return MergeOutcome(result, plan.row_map)


def _result(request: MergeRequest, export: Mapping[str, Any], plan: MergePlan, rewritten: Mapping[str, int]) -> dict[str, Any]:
    numbers = sorted(plan.row_map.values())
    return {"run": request.run, "machine": request.machine, "book": request.book, "into": request.into, "schema_version": export.get("schema_version"),
            "rows_moved": len(plan.row_map), "new_numbers": {"first": numbers[0], "last": numbers[-1]} if numbers else None, "to_write": plan.counts(),
            "tier_ids_rewritten_in_the_book": dict(rewritten), "duplicates": plan.duplicates, "keys_told_apart": plan.collisions,
            "bundles_renamed": plan.renamed_proposals, "still_named_by_old_number": plan.left_as_written}
