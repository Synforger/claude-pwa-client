"""A project waits on a project as a task waits on a task: it is not taken up or done while the one it needs is open, its owner is told when it waits for nothing, and the
levels do not mix."""
from __future__ import annotations

import pytest

from backend.deck.refused import Refused
from backend.deck.service import item_service, link_service
from backend.deck.store.deck_database import DeckDatabase
from backend.deck.vocabulary import LinkKind, NoticeKind, State
from backend.tests.deck.builders import HUMAN, build_tree, project, tab, task

ALPHA = tab("alpha", "tab-alpha")


def codes(call) -> list[str]:
    with pytest.raises(Refused) as caught:
        call()
    return caught.value.codes


def test_a_project_is_not_taken_up_or_done_while_the_project_it_needs_is_open_and_its_owner_is_told_when_it_is_done(database: DeckDatabase) -> None:
    ids = build_tree(database)
    later = item_service.create_item(database, HUMAN, project(parent_id=ids["goal"], title="later", owner="beta")).id or 0
    link_service.add_link(database, ALPHA, later, LinkKind.DEPENDS, ids["project"])
    assert codes(lambda: item_service.move_state(database, HUMAN, later, State.DOING)) == [f"dependency_open:{ids['project']}"]
    item_service.move_state(database, HUMAN, ids["task"], State.DOING)
    item_service.move_state(database, HUMAN, ids["task"], State.DONE, evidence="https://example.test/p/1",
                            filled={"actual_head_pct": 1.0, "actual_children_pct": 1.0, "actual_hours": 1.0})
    result = item_service.move_state(database, HUMAN, ids["project"], State.DONE, evidence="https://example.test/p/2")
    assert [(notice.kind, notice.to, notice.item_id) for notice in result.notices] == [(NoticeKind.UNBLOCKED, "beta", later)]
    assert item_service.move_state(database, HUMAN, later, State.DOING).item.state is State.DOING


def test_a_project_and_a_task_do_not_wait_on_each_other(database: DeckDatabase) -> None:
    ids = build_tree(database)
    assert codes(lambda: link_service.add_link(database, ALPHA, ids["project"], LinkKind.DEPENDS, ids["task"])) == ["depends_same_level"]
    assert codes(lambda: link_service.add_link(database, ALPHA, ids["task"], LinkKind.DEPENDS, ids["project"])) == ["depends_same_level"]
    assert codes(lambda: link_service.add_link(database, ALPHA, ids["project"], LinkKind.DEPENDS, ids["goal"])) == ["depends_only_task_subtask_or_project"]
    other = item_service.create_item(database, ALPHA, task(parent_id=ids["project"], title="other")).id or 0
    assert link_service.add_link(database, ALPHA, other, LinkKind.DEPENDS, ids["task"]).other_id == ids["task"]


def test_two_projects_cannot_wait_on_each_other(database: DeckDatabase) -> None:
    ids = build_tree(database)
    second = item_service.create_item(database, HUMAN, project(parent_id=ids["goal"], title="second")).id or 0
    link_service.add_link(database, ALPHA, second, LinkKind.DEPENDS, ids["project"])
    assert codes(lambda: link_service.add_link(database, ALPHA, ids["project"], LinkKind.DEPENDS, second)) == ["dependency_loop"]
