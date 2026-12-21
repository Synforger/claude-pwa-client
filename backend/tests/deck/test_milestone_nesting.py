"""A milestone under a milestone, by a line of the kind `milestone`: the lower day is not after the upper day, and no loop."""
from __future__ import annotations

import pytest

from backend.deck.link import Link
from backend.deck.refused import Refused
from backend.deck.rules.milestone_nesting import nesting_problems, sits_under
from backend.deck.service import item_service, link_service
from backend.deck.store.deck_database import DeckDatabase
from backend.deck.vocabulary import LinkKind
from backend.tests.deck.builders import HUMAN, milestone, tab

ALPHA = tab("alpha", "tab-alpha")
MILESTONE = LinkKind.MILESTONE


def codes(call) -> list[str]:
    with pytest.raises(Refused) as caught:
        call()
    return caught.value.codes


def made(database: DeckDatabase, title: str, due: str | None) -> int:
    return item_service.create_item(database, HUMAN, milestone(title=title, due=due)).id or 0


def test_a_lower_milestone_is_tied_under_an_upper_one_that_falls_on_or_after_its_day(database: DeckDatabase) -> None:
    upper, same, lower = made(database, "upper", "2026-12-28"), made(database, "same", "2026-12-28"), made(database, "lower", "2026-12-20")
    assert link_service.add_link(database, ALPHA, lower, MILESTONE, upper).other_id == upper
    assert link_service.add_link(database, ALPHA, same, MILESTONE, upper).other_id == upper
    assert link_service.add_link(database, ALPHA, lower, MILESTONE, upper).other_id == upper


def test_a_lower_milestone_after_its_upper_one_is_refused(database: DeckDatabase) -> None:
    upper, late = made(database, "upper", "2026-12-20"), made(database, "late", "2026-12-21")
    assert codes(lambda: link_service.add_link(database, ALPHA, late, MILESTONE, upper)) == ["milestone_after_upper"]


def test_a_milestone_is_under_several_milestones(database: DeckDatabase) -> None:
    first, second, lower = made(database, "first", "2026-12-28"), made(database, "second", "2027-01-30"), made(database, "lower", "2026-12-10")
    link_service.add_link(database, ALPHA, lower, MILESTONE, first)
    link_service.add_link(database, ALPHA, lower, MILESTONE, second)


def test_a_loop_of_milestones_is_refused_however_far(database: DeckDatabase) -> None:
    top, middle, bottom = (made(database, name, "2026-12-28") for name in ("top", "middle", "bottom"))
    link_service.add_link(database, ALPHA, middle, MILESTONE, top)
    link_service.add_link(database, ALPHA, bottom, MILESTONE, middle)
    assert codes(lambda: link_service.add_link(database, ALPHA, top, MILESTONE, bottom)) == ["milestone_cycle"]
    assert codes(lambda: link_service.add_link(database, ALPHA, top, MILESTONE, middle)) == ["milestone_cycle"]
    assert codes(lambda: link_service.add_link(database, ALPHA, top, MILESTONE, top)) == ["link_to_itself"]


def test_a_milestone_without_a_day_is_not_judged_by_the_day() -> None:
    assert nesting_problems(milestone(id=1, due=None), milestone(id=2, due="2026-12-01"), []) == []
    assert nesting_problems(milestone(id=1, due="2026-12-30"), milestone(id=2, due=None), []) == []


def test_sitting_under_is_read_through_the_lines() -> None:
    lines = [Link(MILESTONE, 2, 1), Link(MILESTONE, 3, 2), Link(LinkKind.DEPENDS, 1, 3)]
    assert sits_under(3, 1, lines) and sits_under(2, 1, lines) and not sits_under(1, 3, lines)
