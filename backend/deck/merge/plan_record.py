"""The record of the moved rows as it is written in the book moved into: every line kept, in the order it was written, with the new number of its row and
the numbers inside it following; and before the first line of each row, one line more that says where the row came from. A line is only added, never
changed: the words of a line stay as they were and so does who wrote it, except that a tab's id gets the machine it is on (`<machine>:<tab id>`); the numbers of rows it holds and the tier ids in the places `store/event_log.py` knows
are written as they are now. Pure. Used by `merge_plan.py`.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any, Mapping, Sequence

from backend.deck.merge.merge_request import MergeRefused, MergeRequest
from backend.deck.merge.party_words import mark_tab, rewrite_record_parties
from backend.deck.merge.row_references import rewrite_payload_rows

NOTE_KIND = "noted"
#: Who the added line names: the client itself, as the move of tickets does (`doors/ticket_mover.py`)
TAB_WRITER_KIND = "tab"
NOTE_WRITER_KIND = TAB_WRITER_KIND
NOTE_WRITER_ID = "client"


@dataclass
class RecordPlan:
    """`events` are the lines ready to be written (each with its new number), `event_map` old number → new, `noted` how many lines say where a row came from."""

    events: list[dict[str, Any]] = field(default_factory=list)
    event_map: dict[int, int] = field(default_factory=dict)
    noted: int = 0


def plan_record(request: MergeRequest, items: Sequence[Mapping[str, Any]], events: Sequence[Mapping[str, Any]], row_map: Mapping[int, int], first_number: int,
                moved_at: str) -> RecordPlan:
    """The lines of the moved rows. `first_number` is the number the first line takes. Raises `MergeRefused` (`merge_export_invalid`) for a line of a row that is not among the rows."""
    plan = RecordPlan()
    ordered = sorted(events, key=lambda line: line["id"])
    created = {item["id"]: item["created_at"] for item in items}
    sequence: list[tuple[str, Mapping[str, Any]]] = []
    seen: set[int] = set()
    for line in ordered:
        if line["item_id"] not in row_map:
            raise MergeRefused("merge_export_invalid", f"the line {line['id']} is of {line['item_id']}, which is not in the export")
        if line["item_id"] not in seen:
            seen.add(line["item_id"])
            sequence.append(("note", {"old_id": line["item_id"], "at": line["at"]}))
        sequence.append(("line", line))
    sequence += [("note", {"old_id": old_id, "at": created[old_id]}) for old_id in sorted(created) if old_id not in seen]
    number = first_number
    for kind, entry in sequence:
        if kind == "line":
            plan.event_map[entry["id"]] = number
        number += 1
    number = first_number
    for kind, entry in sequence:
        plan.events.append(_note(request, entry, row_map, number, moved_at) if kind == "note" else _line(request, entry, row_map, plan.event_map, number))
        plan.noted += kind == "note"
        number += 1
    return plan


def _note(request: MergeRequest, entry: Mapping[str, Any], row_map: Mapping[int, int], number: int, moved_at: str) -> dict[str, Any]:
    """The line that says where a row came from. It is dated as the first line of the row is (the row is not touched now), and `moved_at` in it says when it was moved."""
    payload = {"note": f"{request.machine} の {request.book}#{entry['old_id']} から移した",
               "moved_from": {"machine": request.machine, "book": request.book, "id": entry["old_id"]}, "moved_at": moved_at}
    return {"id": number, "item_id": row_map[entry["old_id"]], "at": entry["at"], "writer_kind": NOTE_WRITER_KIND, "writer_id": NOTE_WRITER_ID, "kind": NOTE_KIND,
            "payload": json.dumps(payload, ensure_ascii=False, sort_keys=True)}


def _line(request: MergeRequest, line: Mapping[str, Any], row_map: Mapping[int, int], event_map: Mapping[int, int], number: int) -> dict[str, Any]:
    writer_id = mark_tab(line["writer_id"], request.machine) if line["writer_kind"] == TAB_WRITER_KIND else line["writer_id"]
    return {**line, "id": number, "item_id": row_map[line["item_id"]], "writer_id": writer_id, "payload": _payload(request, line, row_map, event_map)}


def _payload(request: MergeRequest, line: Mapping[str, Any], row_map: Mapping[int, int], event_map: Mapping[int, int]) -> str:
    """The details of a line as text: as they were written when nothing in them changes, else with the new numbers and ids in the same form `store/event_log.py` writes."""
    try:
        payload = json.loads(line["payload"])
    except ValueError:
        return line["payload"]
    if not isinstance(payload, dict):
        return line["payload"]
    turned = rewrite_record_parties(rewrite_payload_rows(line["kind"], payload, row_map, event_map), request.agent_ids)
    return line["payload"] if turned == payload else json.dumps(turned, ensure_ascii=False, sort_keys=True)
