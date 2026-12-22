"""The rows of the other tables as they are written in the book moved into: the lines between rows, the labels, the questions and the notices owed, the
bundles of proposals and their entries, the saved pages of rows, the marks of what the push told and the entries only Deck has of a calendar. Each follows
the new numbers of the rows (and of the bundles); the ids of the agents are written as they are now. Pure. Used by `merge_plan.py`.
"""
from __future__ import annotations

import json
from typing import Any, Mapping, Sequence

from backend.deck.merge.destination_snapshot import DestinationSnapshot
from backend.deck.merge.merge_request import MergeRefused, MergeRequest
from backend.deck.merge.party_words import mark_tab, rewrite_party
from backend.deck.merge.row_references import rewrite_changes_rows, rewrite_push_key, rewrite_view_key

Rows = Sequence[Mapping[str, Any]]


def _party(value: str | None, request: MergeRequest) -> str | None:
    """A tier id written as it is now, and the id of a tab marked with the machine it is on."""
    return mark_tab(rewrite_party(value, request.agent_ids), request.machine)


def _new_row(row: Mapping[str, Any], word: str, row_map: Mapping[int, int], table: str) -> int:
    if row[word] not in row_map:
        raise MergeRefused("merge_export_invalid", f"a row of {table} names {row[word]}, which is not in the export")
    return row_map[row[word]]


def plan_links(rows: Rows, row_map: Mapping[int, int]) -> list[dict[str, Any]]:
    """The lines between rows, with the numbers on both ends; a line to another file (`external_db`) keeps its end."""
    return [{**{name: value for name, value in row.items() if name != "id"}, "item_id": _new_row(row, "item_id", row_map, "links"),
             "other_id": None if row["other_id"] is None else _new_row(row, "other_id", row_map, "links")} for row in sorted(rows, key=lambda row: row["id"])]


def plan_labels(rows: Rows, request: MergeRequest) -> list[dict[str, Any]]:
    """The labels of the list; a name the list of the book moved into has already keeps what it says there."""
    return [{**row, "added_by": rewrite_party(row.get("added_by"), request.agent_ids)} for row in rows]


def plan_item_labels(rows: Rows, row_map: Mapping[int, int]) -> list[dict[str, Any]]:
    return [{**row, "item_id": _new_row(row, "item_id", row_map, "item_labels")} for row in rows]


def plan_questions(rows: Rows, request: MergeRequest, row_map: Mapping[int, int]) -> list[dict[str, Any]]:
    """Every question put on a moved row, with its answer, in the order they were put; who asked and who answered are written as they are now."""
    return [{**{name: value for name, value in row.items() if name != "id"}, "item_id": _new_row(row, "item_id", row_map, "questions"),
             "asked_by": _party(row.get("asked_by"), request), "answered_by": _party(row.get("answered_by"), request)}
            for row in sorted(rows, key=lambda row: row["id"])]


def plan_notices(rows: Rows, request: MergeRequest, row_map: Mapping[int, int]) -> list[dict[str, Any]]:
    """The notices kept for the tabs (owed, delivered and given up: what was said is not said twice), with the address written as it is now."""
    return [{**{name: value for name, value in row.items() if name != "id"}, "item_id": _new_row(row, "item_id", row_map, "pending_notices"),
             "to_party": _party(row["to_party"], request)} for row in sorted(rows, key=lambda row: row["id"])]


def plan_proposals(rows: Rows, request: MergeRequest, snapshot: DestinationSnapshot) -> tuple[list[dict[str, Any]], dict[int, int], list[dict[str, Any]]]:
    """→ the bundles with new numbers, old number → new, and the bundles whose name had to be told apart (the table holds one bundle of a name for a tab)."""
    taken = set(snapshot.proposal_names)
    proposals: list[dict[str, Any]] = []
    proposal_map: dict[int, int] = {}
    renamed: list[dict[str, Any]] = []
    for index, row in enumerate(sorted(rows, key=lambda row: row["id"])):
        tab = _party(row["tab"], request) or ""
        name = row["name"]
        while (tab, name) in taken:
            name = f"{name} ({request.machine})"
        if name != row["name"]:
            renamed.append({"old_id": row["id"], "was": row["name"], "now": name})
        taken.add((tab, name))
        proposal_map[row["id"]] = snapshot.last_numbers["proposals"] + 1 + index
        proposals.append({**row, "id": proposal_map[row["id"]], "tab": tab, "name": name, "tier": rewrite_party(row.get("tier"), request.agent_ids) or ""})
    return proposals, proposal_map, renamed


def plan_proposal_entries(rows: Rows, request: MergeRequest, row_map: Mapping[int, int], proposal_map: Mapping[int, int]) -> list[dict[str, Any]]:
    """The entries of the bundles, each on its new row in its new bundle, the parent and the words of the done condition in what it changes following the new numbers."""
    entries = []
    for row in sorted(rows, key=lambda row: row["id"]):
        if row["proposal_id"] not in proposal_map:
            raise MergeRefused("merge_export_invalid", f"an entry is of the bundle {row['proposal_id']}, which is not in the export")
        changes = rewrite_changes_rows(json.loads(row["changes"]), request.book, request.into, row_map)
        entries.append({**{name: value for name, value in row.items() if name != "id"}, "proposal_id": proposal_map[row["proposal_id"]],
                        "item_id": _new_row(row, "item_id", row_map, "proposal_entries"), "changes": json.dumps(changes, ensure_ascii=False, sort_keys=True)})
    return entries


def plan_views(rows: Rows, request: MergeRequest, row_map: Mapping[int, int]) -> list[dict[str, Any]]:
    """The saved pages of the moved rows (`item:<book>:<n>`), written for the book moved into; the page of the book itself is not carried."""
    return [{**row, "page_key": key} for row in rows if (key := rewrite_view_key(row["page_key"], request.book, request.into, row_map)) is not None]


def plan_push_marks(rows: Rows, request: MergeRequest, row_map: Mapping[int, int], proposal_map: Mapping[int, int]) -> list[dict[str, Any]]:
    """What the push had told of the moved rows, written for their new numbers: they are not told again as if they were new."""
    return [{**row, "key": key} for row in rows if (key := rewrite_push_key(row["key"], request.book, request.into, row_map, proposal_map)) is not None]
