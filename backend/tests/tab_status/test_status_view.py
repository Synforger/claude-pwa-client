"""`backend/tab_status/status_view.py`: the counts of a tab's tickets and children."""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

from backend.tab_status.status_view import ChildFacts, TicketFacts, children_view, tickets_view

TODAY = date(2030, 1, 20)
NOW = datetime(2030, 1, 20, 12, 0, tzinfo=timezone.utc)


def _ago(days: int) -> str:
    return (NOW - timedelta(days=days)).isoformat()


def test_tickets_are_counted_by_state_and_every_mark_that_fits():
    tickets = [TicketFacts("open", "2030-01-19", _ago(20)),          # overdue and idle
               TicketFacts("open", "2030-01-21", _ago(0)),           # due soon
               TicketFacts("waiting", None, _ago(6)),                # waiting too long
               TicketFacts("waiting", None, _ago(1)),
               TicketFacts("waiting-operator", "2030-01-01", None)]  # only the due marks apply
    assert tickets_view(tickets, [], TODAY, NOW) == {
        "held": 5, "waiting": 2, "waiting_operator": 1,
        "marks": {"overdue": 2, "due_soon": 1, "waiting_stale": 1, "idle": 1}, "age_unread": 0, "unanswered": []}


def test_a_ticket_whose_last_line_was_not_read_is_counted_and_named_as_unread():
    tickets = [TicketFacts("open", None, None), TicketFacts("waiting", None, None), TicketFacts("open", None, "")]
    view = tickets_view(tickets, ["company"], TODAY, NOW)
    assert (view["held"], view["age_unread"], view["unanswered"]) == (3, 2, ["company"])
    assert view["marks"] == {"overdue": 0, "due_soon": 0, "waiting_stale": 0, "idle": 0}


def test_the_oldest_activity_and_the_tokens_of_the_children_that_have_a_record():
    children = [ChildFacts(1000.0, 200), ChildFacts(400.0, 5), ChildFacts(None, None)]
    assert children_view(children, 1600.0) == {"count": 3, "oldest_activity_sec": 1200, "tokens": 205,
                                               "without_record": 1}


def test_a_figure_with_nothing_to_read_from_is_none_and_not_zero():
    empty = {"oldest_activity_sec": None, "tokens": None}
    assert children_view([], 10.0) == {"count": 0, "without_record": 0, **empty}
    assert children_view([ChildFacts(None, None)], 10.0) == {"count": 1, "without_record": 1, **empty}
