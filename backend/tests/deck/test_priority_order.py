"""The one order of what to do: blocked rows last, near deadlines first, then the operator's hand order, then the due date."""
from __future__ import annotations

from datetime import date

from backend.deck.link import Link
from backend.deck.rules.priority_order import order_heads, priority_order
from backend.deck.vocabulary import LinkKind, State
from backend.tests.deck.builders import goal, project, subtask, task

TODAY = date(2026, 12, 12)


def tree(**tasks):
    """Two goals (ids 1, 2 at positions 0, 1), a project under each (3 under 1, 4 under 2) and the given tasks (id → fields)."""
    rows = [
        goal(id=1, position=0),
        goal(id=2, position=1),
        project(id=3, parent_id=1, position=0),
        project(id=4, parent_id=2, position=0),
    ]
    rows += [task(id=int(name[1:]), title=name, **fields) for name, fields in tasks.items()]
    return rows


def titles(rows, links=()):
    return [item.title for item in priority_order(rows, list(links), TODAY)]


def test_the_hand_order_is_goal_then_project_then_task() -> None:
    rows = tree(t10=dict(parent_id=4, position=0), t11=dict(parent_id=3, position=1), t12=dict(parent_id=3, position=0))
    assert titles(rows) == ["t12", "t11", "t10"]


def test_a_project_of_a_goal_earlier_in_the_hand_order_comes_first() -> None:
    rows = tree(t10=dict(parent_id=3), t11=dict(parent_id=4))
    rows[0] = rows[0].with_changes(position=5)
    assert titles(rows) == ["t11", "t10"]


def test_among_equal_places_the_nearer_due_comes_first_and_no_due_last() -> None:
    rows = tree(t10=dict(parent_id=3, position=0, due="2026-12-30"), t11=dict(parent_id=3, position=0, due="2026-12-20"),
                t12=dict(parent_id=3, position=0, due=None))
    assert titles(rows) == ["t11", "t10", "t12"]


def test_a_deadline_within_three_days_comes_before_a_better_place() -> None:
    rows = tree(t10=dict(parent_id=3, position=0), t11=dict(parent_id=3, position=1, deadline="2026-12-15", due="2026-12-14"))
    assert titles(rows) == ["t11", "t10"]
    rows = tree(t10=dict(parent_id=3, position=0), t11=dict(parent_id=3, position=1, deadline="2026-12-16", due="2026-12-14"))
    assert titles(rows) == ["t10", "t11"]


def test_a_deadline_already_past_is_within_three_days() -> None:
    rows = tree(t10=dict(parent_id=3, position=0), t11=dict(parent_id=3, position=1, deadline="2026-12-01", due="2026-12-01"))
    assert titles(rows) == ["t11", "t10"]


def test_a_blocked_row_goes_below_every_row_that_is_not_blocked_whatever_its_deadline() -> None:
    rows = tree(t10=dict(parent_id=3, position=0), t11=dict(parent_id=3, position=1, deadline="2026-12-13", due="2026-12-13"),
                t12=dict(parent_id=3, position=2))
    links = [Link(LinkKind.DEPENDS, 11, None, "shared")]
    assert titles(rows, links) == ["t10", "t12", "t11"]


def test_a_row_that_blocks_takes_the_deadline_of_the_row_it_blocks() -> None:
    rows = tree(t10=dict(parent_id=3, position=0), t11=dict(parent_id=3, position=1),
                t12=dict(parent_id=3, position=2, deadline="2026-12-14", due="2026-12-14"))
    links = [Link(LinkKind.DEPENDS, 12, 11)]
    assert titles(rows, links) == ["t11", "t10", "t12"]


def test_the_inherited_deadline_passes_through_a_chain_of_blocks() -> None:
    rows = tree(t10=dict(parent_id=3, position=0), t11=dict(parent_id=3, position=1), t12=dict(parent_id=3, position=2),
                t13=dict(parent_id=3, position=3, deadline="2026-12-13", due="2026-12-13"))
    links = [Link(LinkKind.DEPENDS, 13, 12), Link(LinkKind.DEPENDS, 12, 11)]
    assert titles(rows, links)[0] == "t11"


def test_a_row_that_blocks_only_a_closed_row_inherits_nothing() -> None:
    rows = tree(t10=dict(parent_id=3, position=0), t11=dict(parent_id=3, position=1),
                t12=dict(parent_id=3, position=2, deadline="2026-12-13", due="2026-12-13", state=State.DONE, done_evidence="x"))
    assert titles(rows, [Link(LinkKind.DEPENDS, 12, 11)]) == ["t10", "t11"]


def test_a_row_is_free_once_what_it_needed_is_done() -> None:
    rows = tree(t10=dict(parent_id=3, position=0), t11=dict(parent_id=3, position=1, state=State.DONE, done_evidence="x"))
    assert titles(rows, [Link(LinkKind.DEPENDS, 10, 11)]) == ["t10"]


def test_a_wait_on_another_file_blocks() -> None:
    rows = tree(t10=dict(parent_id=3, position=0), t11=dict(parent_id=3, position=1))
    assert titles(rows, [Link(LinkKind.DEPENDS, 10, None, "shared")]) == ["t11", "t10"]


def test_done_cancelled_and_someday_rows_are_left_out() -> None:
    rows = tree(t10=dict(parent_id=3, state=State.DONE, done_evidence="x"),
                t11=dict(parent_id=3, state=State.CANCELLED, cancel_reason="r"),
                t12=dict(parent_id=3, state=State.SOMEDAY), t13=dict(parent_id=3))
    assert titles(rows) == ["t13"]


def test_a_subtask_comes_right_after_its_task() -> None:
    rows = tree(t10=dict(parent_id=3, position=0), t11=dict(parent_id=3, position=1))
    rows.append(subtask(id=20, parent_id=10, title="s20"))
    assert titles(rows) == ["t10", "s20", "t11"]


def test_the_daily_errands_goal_is_last_among_the_goals() -> None:
    rows = tree(t10=dict(parent_id=3, position=0), t11=dict(parent_id=4, position=0))
    rows[0] = rows[0].with_changes(permanent_key="goal:daily", position=0)
    assert titles(rows) == ["t11", "t10"]


def test_inside_the_daily_errands_the_hand_order_comes_before_the_due_date() -> None:
    rows = tree(t10=dict(parent_id=3, position=1, due="2026-12-13"), t11=dict(parent_id=3, position=0, due="2026-12-30"))
    rows[0] = rows[0].with_changes(permanent_key="goal:daily")
    assert titles(rows) == ["t11", "t10"]


def test_the_same_input_gives_the_same_order() -> None:
    rows = tree(t10=dict(parent_id=3), t11=dict(parent_id=3), t12=dict(parent_id=3))
    assert titles(rows) == titles(list(reversed(rows))) == ["t10", "t11", "t12"]


def test_the_heads_say_blocked_and_no_deadline_near_for_each_open_task_and_subtask_and_not_for_the_rest() -> None:
    rows = tree(t10=dict(parent_id=3, deadline="2026-12-14"), t11=dict(parent_id=3), t12=dict(parent_id=3), t13=dict(parent_id=3, state=State.SOMEDAY))
    rows.append(subtask(id=20, parent_id=11, title="s20"))
    links = [Link(LinkKind.DEPENDS, 10, 12), Link(LinkKind.DEPENDS, 12, 11)]
    # t10 waits for t12, which waits for t11: the two below take t10's deadline, which is within 3 days. Put away for someday: no head.
    assert order_heads(rows, links, TODAY) == {10: (1, 0), 11: (0, 0), 12: (1, 0), 20: (0, 1)}
    assert titles(rows, links) == ["t11", "s20", "t10", "t12"]
