"""What a theme says in place of a state: how many rows under it are open and how many of those are late, each row once however many ways it is under the theme."""
from __future__ import annotations

from datetime import date

from backend.deck.link import Link
from backend.deck.rules.theme_counts import ThemeCounts, theme_counts_all, theme_counts_of
from backend.deck.vocabulary import LinkKind, State
from backend.tests.deck.builders import goal, milestone, project, task

TODAY = date(2026, 12, 21)
THEME, OTHER = 1, 2


def counts(rows, links=(), theme_id: int = THEME) -> ThemeCounts:
    return theme_counts_of(next(row for row in rows if row.id == theme_id), rows, list(links), TODAY)


def test_a_theme_counts_the_open_rows_under_it_at_every_depth_and_the_late_ones_among_them() -> None:
    rows = [goal(id=THEME), project(id=3, parent_id=THEME), task(id=4, parent_id=3, due="2026-12-18"), task(id=5, parent_id=3, due="2026-12-30"),
            task(id=6, parent_id=THEME, due="2026-12-20", state=State.DONE), task(id=7, parent_id=THEME, state=State.CANCELLED)]
    assert counts(rows) == ThemeCounts(open=3, late=1)


def test_a_row_under_two_themes_and_under_a_theme_twice_is_counted_once() -> None:
    rows = [goal(id=THEME), goal(id=OTHER), project(id=3, parent_id=THEME), task(id=4, parent_id=3, due="2026-12-18"), goal(id=5, parent_id=THEME)]
    links = [Link(LinkKind.THEME, 3, OTHER), Link(LinkKind.THEME, 3, 5), Link(LinkKind.THEME, 5, OTHER)]
    assert counts(rows, links, THEME) == ThemeCounts(open=3, late=1)
    assert counts(rows, links, OTHER) == ThemeCounts(open=3, late=1)


def test_a_theme_counts_through_a_milestone_to_the_projects_tied_to_it_and_the_milestones_under() -> None:
    rows = [goal(id=THEME), milestone(id=3, parent_id=THEME, due="2026-12-28"), milestone(id=4, due="2026-12-10"), project(id=5, parent_id=None),
            task(id=6, parent_id=5, due="2026-12-19")]
    links = [Link(LinkKind.MILESTONE, 4, 3), Link(LinkKind.MILESTONE, 5, 4)]
    assert counts(rows, links) == ThemeCounts(open=4, late=2)


def test_the_counts_are_of_the_themes_only() -> None:
    rows = [goal(id=THEME), project(id=3, parent_id=THEME)]
    assert set(theme_counts_all(rows, [], TODAY)) == {THEME}
    assert theme_counts_all(rows, [], TODAY)[THEME] == ThemeCounts(open=1, late=0)
