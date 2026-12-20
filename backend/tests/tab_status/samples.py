"""Rows of a conversation record that the tests of the tab status write."""
from __future__ import annotations

import json
from pathlib import Path

from backend.tests.limit_samples import iso


def answer_row(answer: str, at: float, **usage: int) -> dict:
    """One row of an answer: Claude Code writes one per block, each with the answer's id and usage."""
    return {"type": "assistant", "uuid": f"row-{answer}-{at}", "timestamp": iso(at),
            "message": {"id": answer, "role": "assistant", "content": [{"type": "text", "text": "ok"}], "usage": usage}}


def write_rows(path: Path, *rows: dict, tail: str = "") -> Path:
    """Add `rows` to the record `path`, then `tail` (= the start of a row still being written)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as record:
        record.write("".join(json.dumps(row) + "\n" for row in rows) + tail)
    return path
