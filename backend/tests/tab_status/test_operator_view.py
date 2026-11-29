"""`backend/tab_status/operator_view.py`: the tickets of any tab that wait for the operator, counted and the oldest named."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from backend.tab_status.operator_view import OperatorTicket, holder_writer, operator_tickets_view, waiting_since

NOW = datetime(2030, 1, 20, 12, 0, tzinfo=timezone.utc)


def _ago(**span: int) -> str:
    return (NOW - timedelta(**span)).isoformat()


def _line(kind: str, at: str, **fields) -> dict:
    return {"kind": kind, "at": at, **fields}


def test_no_ticket_waits():
    assert operator_tickets_view([], [], NOW) == {"waiting": 0, "outside": 0, "unread": 0, "oldest": None, "unanswered": []}


def test_one_ticket_is_the_oldest_with_the_time_it_has_waited():
    view = operator_tickets_view([OperatorTicket("home-1", True, _ago(hours=7, minutes=4), "client work")], [], NOW)
    assert view["waiting"] == 1
    assert view["oldest"] == {"id": "home-1", "holder": "client work", "waited_sec": 7 * 3600 + 4 * 60}


def test_the_oldest_is_the_earliest_question_as_a_moment_among_the_readable_tickets():
    tickets = [OperatorTicket("home-1", True, _ago(hours=1), "a"),
               # written with another offset: later as text, earlier as a moment
               OperatorTicket("home-2", True, "2030-01-20T18:00:00+09:00", "b"),
               OperatorTicket("home-3", False),
               OperatorTicket("home-4", True, _ago(hours=2), "d")]
    view = operator_tickets_view(tickets, [], NOW)
    assert (view["waiting"], view["outside"], view["unread"]) == (4, 1, 0)
    assert view["oldest"] == {"id": "home-2", "holder": "b", "waited_sec": 3 * 3600}


def test_tickets_the_tab_may_not_read_are_only_counted():
    view = operator_tickets_view([OperatorTicket("home-1", False), OperatorTicket("home-2", False)], [], NOW)
    assert view == {"waiting": 2, "outside": 2, "unread": 0, "oldest": None, "unanswered": []}


def test_what_could_not_be_judged_or_timed_is_counted_apart_and_never_named():
    tickets = [OperatorTicket("home-1", None), OperatorTicket("home-2", True, None, "b")]
    assert operator_tickets_view(tickets, ["company"], NOW) == {
        "waiting": 2, "outside": 0, "unread": 2, "oldest": None, "unanswered": ["company"]}


def test_the_wait_starts_at_the_first_question_after_the_last_answer():
    lines = [_line("opened", "1"), _line("asked", "2"), _line("answered", "3"), _line("added", "4"),
             _line("asked", "5"), _line("added", "6"), _line("asked", "7")]
    assert waiting_since(lines)["at"] == "5"
    assert waiting_since(lines[:3]) is None and waiting_since(lines[:1]) is None


def test_the_holder_is_named_by_its_last_line_else_by_its_id():
    lines = [_line("opened", "1", tab="company:ses_x", tab_title="old name", tier="t"),
             _line("asked", "2", tab="company:ses_x", tab_title="new name @company", tier=""),
             _line("added", "3", tab="ses_b", tab_title="notes", tier="u")]
    assert holder_writer("company:ses_x", lines) == ("new name @company", "")
    assert holder_writer("ses_gone", lines) == ("ses_gone", "")
    assert holder_writer("", lines) == ("持ち主なし", "")
