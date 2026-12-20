"""`backend/tab_status/status_view.py`: the counts of a tab's children."""
from __future__ import annotations

from backend.tab_status.status_view import ChildFacts, children_view


def test_the_oldest_activity_and_the_tokens_of_the_children_that_have_a_record():
    children = [ChildFacts(1000.0, 200), ChildFacts(400.0, 5), ChildFacts(None, None)]
    assert children_view(children, 1600.0) == {"count": 3, "oldest_activity_sec": 1200, "tokens": 205,
                                               "without_record": 1}


def test_a_figure_with_nothing_to_read_from_is_none_and_not_zero():
    empty = {"oldest_activity_sec": None, "tokens": None}
    assert children_view([], 10.0) == {"count": 0, "without_record": 0, **empty}
    assert children_view([ChildFacts(None, None)], 10.0) == {"count": 1, "without_record": 1, **empty}
