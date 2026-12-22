"""The one question Deck puts to the operator on a milestone: every project tied to it and every task directly under it (and those of the milestones under it) is done or cancelled, so does the operator close it?
It carries no recommendation, is asked by Deck, is taken back when a project opens again, is not asked again after "there is more work" until a project has moved since, and is
answered by the operator's screen only: "済にする" closes the milestone in the same write."""
from __future__ import annotations

from pathlib import Path

import pytest

from backend.deck.book_declaration import BookDeclaration
from backend.deck.doors import answer_door
from backend.deck.doors.your_turn import read_your_turn
from backend.deck.refused import Refused
from backend.deck.rules.milestone_question import ASKED_BY, CANDIDATES, DONE_CANDIDATE, MORE_WORK_CANDIDATE
from backend.deck.service import item_service, link_service, milestone_question_service, read_service
from backend.deck.store import question_rows
from backend.deck.store.deck_database import DeckDatabase
from backend.deck.vocabulary import LinkKind, State
from backend.tests.deck.builders import HUMAN, build_tree, milestone, project, tab

ALPHA = tab("alpha", "tab-alpha")
MILESTONE = LinkKind.MILESTONE
TITLE = "Releaseの PJ と直に付いたタスクは全部済みました。まだ挙がっていない仕事はありますか。済にしますか"


def codes(call) -> list[str]:
    with pytest.raises(Refused) as caught:
        call()
    return caught.value.codes


def last_question(database: DeckDatabase, item_id: int):
    with database.reading() as connection:
        return question_rows.last_of(connection, item_id)


def close_project(database: DeckDatabase, project_id: int, state: State = State.DONE) -> None:
    for row in read_service.list_children(database, project_id):
        if row.state not in (State.DONE, State.CANCELLED):
            item_service.move_state(database, HUMAN, row.id or 0, State.DONE, evidence="https://example.test/proof", filled={"actual_head_pct": 1.0, "actual_children_pct": 1.0, "actual_hours": 1.0})
    item_service.move_state(database, HUMAN, project_id, state, reason="r" if state is State.CANCELLED else None, evidence="https://example.test/proof")


@pytest.fixture
def tied(database: DeckDatabase) -> dict[str, int]:
    ids = build_tree(database)
    ids["milestone"] = item_service.create_item(database, HUMAN, milestone(title="Release")).id or 0
    link_service.add_link(database, ALPHA, ids["project"], MILESTONE, ids["milestone"])
    return ids


def test_a_milestone_whose_projects_are_all_closed_is_asked_about_once_by_deck_with_no_recommendation(database: DeckDatabase, tied) -> None:
    assert last_question(database, tied["milestone"]) is None
    close_project(database, tied["project"])
    asked = last_question(database, tied["milestone"])
    assert (asked.title, asked.candidates, asked.recommendation, asked.asked_by, asked.answer) == (TITLE, CANDIDATES, None, ASKED_BY, None)
    milestone_question_service.refresh(database)
    with database.reading() as connection:
        assert len(question_rows.history_of(connection, tied["milestone"])) == 1


def test_a_cancelled_project_counts_as_closed_and_an_open_one_keeps_the_question_away(database: DeckDatabase, tied) -> None:
    other = item_service.create_item(database, HUMAN, project(parent_id=tied["goal"], title="other")).id or 0
    link_service.add_link(database, ALPHA, other, MILESTONE, tied["milestone"])
    close_project(database, tied["project"])
    assert last_question(database, tied["milestone"]) is None
    item_service.move_state(database, HUMAN, other, State.CANCELLED, reason="not needed")
    assert last_question(database, tied["milestone"]) is not None


def test_the_projects_of_a_lower_milestone_count_and_a_milestone_with_no_project_is_not_asked(database: DeckDatabase, tied) -> None:
    upper = item_service.create_item(database, HUMAN, milestone(title="Upper", due="2027-01-30")).id or 0
    assert last_question(database, upper) is None and milestone_question_service.refresh(database) == []
    link_service.add_link(database, ALPHA, tied["milestone"], MILESTONE, upper)
    close_project(database, tied["project"])
    assert last_question(database, upper) is not None and last_question(database, tied["milestone"]) is not None


def test_the_question_is_taken_back_when_a_project_opens_again(database: DeckDatabase, tied) -> None:
    close_project(database, tied["project"])
    assert last_question(database, tied["milestone"]) is not None
    item_service.move_state(database, HUMAN, tied["project"], State.DOING)
    assert last_question(database, tied["milestone"]) is None


def test_a_new_open_project_tied_later_takes_the_question_back_and_a_done_one_tied_later_asks(database: DeckDatabase, tied) -> None:
    close_project(database, tied["project"])
    fresh = item_service.create_item(database, HUMAN, project(parent_id=tied["goal"], title="fresh")).id or 0
    link_service.add_link(database, ALPHA, fresh, MILESTONE, tied["milestone"])
    assert last_question(database, tied["milestone"]) is None
    line = next(found for found in read_service.list_links(database) if found.item_id == fresh)
    link_service.remove_link(database, ALPHA, line.id)
    assert last_question(database, tied["milestone"]) is not None


def test_the_question_waits_in_your_turn_and_is_not_a_task_of_a_tab(database: DeckDatabase, tied, tmp_path: Path) -> None:
    close_project(database, tied["project"])
    turn = read_your_turn([("personal", database)])
    asked = [entry for entry in turn["open"] if entry["item"]["id"] == tied["milestone"]]
    assert len(asked) == 1 and asked[0]["kind"] == "question" and asked[0]["item"]["candidates"] == list(CANDIDATES)
    assert asked[0]["item"]["wait_condition"] is None and asked[0]["item"]["state"] == "todo"
    assert all(entry["item"]["id"] != tied["project"] for entry in turn["open"])


def test_only_the_operators_screen_answers_it_and_done_closes_the_milestone(database: DeckDatabase, tied) -> None:
    close_project(database, tied["project"])
    declaration = BookDeclaration(name="personal", database_file=Path("x"), place=Path("."), boundary=None)
    assert codes(lambda: answer_door.answer(database, declaration, ALPHA, tied["milestone"], DONE_CANDIDATE)) == ["operator_only:milestone"]
    answered = answer_door.answer(database, declaration, HUMAN, tied["milestone"], DONE_CANDIDATE)
    assert answered.change.item.state is State.DONE and answered.change.item.answer == DONE_CANDIDATE
    done = last_question(database, tied["milestone"])
    assert done.answer == DONE_CANDIDATE and done.answered_by == HUMAN.id
    assert codes(lambda: answer_door.answer(database, declaration, HUMAN, tied["milestone"], DONE_CANDIDATE)) == ["not_asking"]


def test_more_work_keeps_the_milestone_open_and_the_question_is_not_asked_again_until_a_project_moves(database: DeckDatabase, tied) -> None:
    close_project(database, tied["project"])
    declaration = BookDeclaration(name="personal", database_file=Path("x"), place=Path("."), boundary=None)
    answered = answer_door.answer(database, declaration, HUMAN, tied["milestone"], MORE_WORK_CANDIDATE)
    assert answered.change.item.state is State.TODO
    assert milestone_question_service.refresh(database) == []
    with database.reading() as connection:
        assert len(question_rows.history_of(connection, tied["milestone"])) == 1
    item_service.move_state(database, HUMAN, tied["project"], State.DOING)
    close_project(database, tied["project"])
    with database.reading() as connection:
        history = question_rows.history_of(connection, tied["milestone"])
    assert len(history) == 2 and history[0].answer is None and history[1].answer == MORE_WORK_CANDIDATE
