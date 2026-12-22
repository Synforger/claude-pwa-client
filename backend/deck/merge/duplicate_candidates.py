"""Pairs of a moved row and a row the book moved into that look like one thing written twice: the same title, or the same words of the operator
(`request_text`). Only listed, never joined: the operator's side decides which of two to keep. Pure. Used by `merge_plan.py`.
"""
from __future__ import annotations

from typing import Any, Mapping, Sequence

from backend.deck.merge.destination_snapshot import ExistingRow


def _normal(text: str | None) -> str:
    return " ".join((text or "").split()).casefold()


def find_duplicates(moved: Sequence[Mapping[str, Any]], existing: Sequence[ExistingRow], row_map: Mapping[int, int]) -> list[dict[str, Any]]:
    """For each moved row (a row of the table `items` as it was kept, by `id`) the rows of `existing` that share its title or its `request_text`, one entry for each pair,
    saying what they share (`same`: `title`, `request_text`). Ordered by the moved row, then the existing row."""
    by_title: dict[str, list[ExistingRow]] = {}
    by_words: dict[str, list[ExistingRow]] = {}
    for row in existing:
        if _normal(row.title):
            by_title.setdefault(_normal(row.title), []).append(row)
        if _normal(row.request_text):
            by_words.setdefault(_normal(row.request_text), []).append(row)
    pairs: list[dict[str, Any]] = []
    for row in sorted(moved, key=lambda candidate: candidate["id"]):
        shared: dict[int, tuple[ExistingRow, list[str]]] = {}
        for same, found in (("title", by_title.get(_normal(row["title"]), [])), ("request_text", by_words.get(_normal(row.get("request_text")), []))):
            for other in found:
                shared.setdefault(other.id, (other, []))[1].append(same)
        for other, same in sorted(shared.values(), key=lambda pair: pair[0].id):
            pairs.append({"moved": {"old_id": row["id"], "new_id": row_map[row["id"]], "title": row["title"], "level": row["level"], "state": row["state"]},
                          "existing": {"id": other.id, "title": other.title}, "same": same})
    return pairs
