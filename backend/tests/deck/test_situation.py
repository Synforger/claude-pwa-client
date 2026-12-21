"""How a project and a milestone are going: late, at risk or on track, with the reasons."""
from __future__ import annotations

from datetime import date

from backend.deck.link import Link
from backend.deck.rules.situation import situation_all, situation_of
from backend.deck.vocabulary import Health, LinkKind, State
from backend.tests.deck.builders import goal, milestone, project, task

TODAY = date(2026, 12, 21)
GOAL, PROJECT = 1, 2


def judged(*rows, due: str | None = "2026-12-30", **changes):
    """The situation of a project (due on `due`) that holds `rows`."""
    held = project(id=PROJECT, parent_id=GOAL, due=due, **changes)
    items = [goal(id=GOAL), held, *rows]
    return situation_of(held, items, [], TODAY)


def open_task(task_id: int = 10, **changes):
    return task(**{"id": task_id, "parent_id": PROJECT, "due": "2026-12-29", **changes})


def test_a_project_with_open_tasks_far_from_their_days_is_on_track() -> None:
    found = judged(open_task(), open_task(11, state=State.DOING))
    assert (found.level, found.why) == (Health.ON_TRACK, ())


def test_an_open_row_past_its_due_day_makes_the_project_late_and_a_done_one_does_not() -> None:
    late = judged(open_task(due="2026-12-18"), open_task(11))
    assert late.level is Health.LATE and "12-18" in late.why[0] and "1 本" in late.why[0]
    assert judged(open_task(due="2026-12-18", state=State.DONE), open_task(11, state=State.CANCELLED)).level is Health.ON_TRACK


def test_the_project_itself_past_its_due_day_while_open_is_late() -> None:
    assert judged(open_task(), due="2026-12-20").level is Health.LATE
    assert judged(open_task(), due="2026-12-20", state=State.DONE).level is Health.ON_TRACK


def test_an_end_day_within_three_days_with_open_rows_is_at_risk_and_a_fourth_day_is_not() -> None:
    assert judged(open_task(), due="2026-12-24").level is Health.AT_RISK
    assert judged(open_task(), due="2026-12-21").why == ("期日は今日で、開いた行が 1 本残っています",)
    assert judged(open_task(), due="2026-12-25").level is Health.ON_TRACK


def test_an_end_day_within_three_days_with_nothing_open_under_it_is_on_track() -> None:
    assert judged(open_task(state=State.DONE), due="2026-12-22").level is Health.ON_TRACK


def test_a_waiting_row_whose_next_check_day_has_passed_is_at_risk_and_one_that_is_today_is_not() -> None:
    passed = judged(open_task(state=State.WAITING, next_check="2026-12-20"))
    assert passed.level is Health.AT_RISK and passed.why == ("次に当てる日を過ぎた待ちが 1 本あります",)
    assert judged(open_task(state=State.WAITING, next_check="2026-12-21")).level is Health.ON_TRACK


def test_what_is_left_of_the_estimate_that_does_not_fit_the_days_to_the_end_day_is_at_risk() -> None:
    too_much = judged(open_task(estimate_hours=20.0), open_task(11, estimate_hours=20.0), due="2026-12-25")
    assert too_much.level is Health.AT_RISK and too_much.why == ("見積もりの残り 40 時間が、期日までの 4 日 (32 時間) に収まりません",)
    fits = judged(open_task(estimate_hours=20.0, actual_hours=10.0), open_task(11, estimate_hours=20.0, actual_hours=10.0), due="2026-12-25")
    assert fits.level is Health.ON_TRACK


def test_the_estimate_is_counted_by_the_open_rows_that_hold_nothing_under_them() -> None:
    from backend.tests.deck.builders import subtask

    rows = (open_task(estimate_hours=40.0), subtask(id=20, parent_id=10, due="2026-12-29", estimate_hours=20.0, state=State.DONE),
            subtask(id=21, parent_id=10, due="2026-12-29", estimate_hours=10.0))
    assert judged(*rows, due="2026-12-25").level is Health.ON_TRACK


def test_a_late_project_carries_the_reasons_of_the_risks_too() -> None:
    found = judged(open_task(due="2026-12-18"), open_task(11, state=State.WAITING, next_check="2026-12-19"))
    assert found.level is Health.LATE and len(found.why) == 2


def test_a_milestone_is_judged_by_its_own_day_and_by_the_projects_tied_to_it_only() -> None:
    held = milestone(id=7, due="2026-12-23")
    tied, loose = project(id=2, parent_id=GOAL), project(id=3, parent_id=GOAL)
    items = [goal(id=GOAL), held, tied, loose, task(id=10, parent_id=2, due="2026-12-29"), task(id=11, parent_id=3, due="2026-12-10")]
    links = [Link(LinkKind.MILESTONE, 2, 7)]
    assert situation_of(held, items, links, TODAY).level is Health.AT_RISK
    items[5] = task(id=11, parent_id=2, due="2026-12-10")
    assert situation_of(held, items, links, TODAY).level is Health.LATE
    assert situation_of(milestone(id=7, due="2026-12-20"), items, [], TODAY).level is Health.LATE


def test_a_milestone_looks_at_the_open_tasks_under_its_projects_and_not_at_the_projects_themselves() -> None:
    held = milestone(id=7, due="2026-12-30")
    items = [goal(id=GOAL), held, project(id=2, parent_id=GOAL, due="2026-12-10"), task(id=10, parent_id=2, due="2026-12-29")]
    assert situation_of(held, items, [Link(LinkKind.MILESTONE, 2, 7)], TODAY).level is Health.ON_TRACK


def test_only_a_project_and_a_milestone_are_judged() -> None:
    rows = [goal(id=GOAL), project(id=PROJECT, parent_id=GOAL), milestone(id=7), task(id=10, parent_id=PROJECT)]
    assert set(situation_all(rows, [], TODAY)) == {PROJECT, 7}
