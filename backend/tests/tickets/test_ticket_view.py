"""What a ticket's readers are given of it: the time of its last line."""
from __future__ import annotations

from backend.tickets import ticket_view


def _line(kind: str, at: str, **extra) -> dict:
    return {"kind": kind, "at": at, **extra}


def test_last_at_is_the_time_of_the_last_line_or_empty():
    assert ticket_view.last_at([_line("opened", "1"), _line("added", "2")]) == "2"
    assert ticket_view.last_at([]) == ""
