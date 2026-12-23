"""A thing the operator does with their own hands (a do): a request for the operator with no recommendation. It is not a question, it is made with no
recommendation or candidates, an answer can make it in the same write, and it is closed by the operator, by Deck's own look, or by its maker on the operator's words."""
from __future__ import annotations

import pytest

from backend.deck.doors.notice_sender import notice_text
from backend.deck.doors.your_turn import read_your_turn
from backend.deck.refused import Refused
from backend.deck.rules.operator_do import DoSpec, is_open_do, is_operator_do, made_do_problems
from backend.deck.rules.question_rules import is_open_question
from backend.deck.service import item_service, question_service, read_service, review_service
from backend.deck.store.deck_database import DeckDatabase
from backend.deck.vocabulary import NoticeKind, State
from backend.tests.deck.builders import HUMAN, asked_form, build_tree, operator_subtask, tab

ALPHA = tab("alpha", "tab-alpha")
OTHER = tab("beta", "tab-beta")
SAID = ALPHA.with_operator_said("I will do it when I am home", quoted=True)
DO = DoSpec(title="Make the key again", due="2026-12-25", done_condition="The new key works", check=None)


def codes(work) -> list[str]:
    with pytest.raises(Refused) as caught:
        work()
    return list(caught.value.codes)


def a_do(database: DeckDatabase, parent: int, **changes) -> int:
    return item_service.create_item(database, ALPHA, operator_subtask(parent_id=parent, recommendation=None, candidates=(), **changes)).id or 0


def ask(database: DeckDatabase, task_id: int) -> None:
    question_service.ask_item(database, ALPHA, task_id, question="Make the key again?", recommendation="Yes", candidates=["Yes", "No"], due="2026-12-24",
                              **asked_form(["Yes", "No"]))


def test_a_request_for_the_operator_is_a_do_when_it_holds_no_recommendation_or_candidates_and_a_question_when_it_does() -> None:
    do, old = operator_subtask(recommendation=None, candidates=()), operator_subtask()
    assert is_operator_do(do) and is_open_do(do) and not is_open_question(do)
    assert not is_operator_do(old) and not is_open_do(old) and is_open_question(old)
    assert not is_open_do(operator_subtask(recommendation=None, candidates=(), state=State.DONE))
    assert not is_open_do(operator_subtask(recommendation=None, candidates=(), state=State.PROVISIONAL))
    assert made_do_problems(old) == ["operator_request_is_a_do"] and made_do_problems(do) == []


def test_an_answer_makes_the_do_under_the_task_in_the_same_write_and_the_task_is_back_to_doing_not_waiting(database: DeckDatabase) -> None:
    ids = build_tree(database)
    ask(database, ids["task"])
    result = question_service.answer_question(database, SAID, ids["task"], "I will do it at home", operator_does=DO)
    task = read_service.get_item(database, ids["task"])
    assert (task.state, task.waiting_on, task.answer) == (State.DOING, None, "I will do it at home")
    (made,) = [item for item in read_service.list_items(database) if item.parent_id == ids["task"]]
    assert (made.title, made.assignee, made.due, made.done_condition, made.counterpart_tab, made.state) == (
        "Make the key again", "operator", "2026-12-25", "The new key works", "tab-alpha", State.TODO)
    assert is_open_do(made) and result.item.state is State.DOING


def test_a_do_with_no_due_or_done_condition_is_refused_and_the_answer_is_not_written_either(database: DeckDatabase) -> None:
    ids = build_tree(database)
    ask(database, ids["task"])
    bare = DoSpec(title="Make the key again", due=None, done_condition=None)
    assert codes(lambda: question_service.answer_question(database, SAID, ids["task"], "later", operator_does=bare)) == [
        "missing_field:done_condition", "missing_field:due"]
    task = read_service.get_item(database, ids["task"])
    assert task.state is State.WAITING and task.answer is None
    assert [item for item in read_service.list_items(database) if item.parent_id == ids["task"]] == []


def test_a_do_made_with_a_check_that_is_not_one_of_the_kinds_is_refused(database: DeckDatabase) -> None:
    ids = build_tree(database)
    ask(database, ids["task"])
    wrong = DoSpec(title="Stop it", due="2026-12-25", done_condition="stopped", check="nonsense x")
    assert codes(lambda: question_service.answer_question(database, SAID, ids["task"], "later", operator_does=wrong)) == ["invalid_check:unknown_kind"]


def test_a_do_is_closed_by_the_operator_by_the_machine_and_by_its_maker_only_on_the_operators_words(database: DeckDatabase) -> None:
    ids = build_tree(database)
    row = a_do(database, ids["task"])
    assert codes(lambda: item_service.move_state(database, ALPHA, row, State.DONE)) == ["operator_words_required:do"]
    assert codes(lambda: item_service.move_state(database, OTHER, row, State.DONE)) == ["not_the_closer:subtask"]
    assert item_service.move_state(database, SAID, row, State.DONE).item.state is State.DONE
    second = a_do(database, ids["task"], title="Second")
    assert item_service.move_state(database, HUMAN, second, State.DONE).item.state is State.DONE


def test_the_maker_is_told_when_the_operator_closes_a_do_naming_it_with_their_sentence_when_they_wrote_one(database: DeckDatabase) -> None:
    ids = build_tree(database)
    plain, said = a_do(database, ids["task"], title="Plain"), a_do(database, ids["task"], title="Said")
    told = item_service.move_state(database, HUMAN, plain, State.DONE).notices
    assert [(notice.kind, notice.to, notice.detail) for notice in told] == [(NoticeKind.DID, "tab-alpha", "Plain")]
    told = item_service.move_state(database, HUMAN, said, State.DONE, evidence="At home, done").notices
    assert [(notice.kind, notice.to, notice.detail) for notice in told] == [(NoticeKind.DID, "tab-alpha", "Said\nAt home, done")]
    assert notice_text(told[0], "personal").split("\n")[2] == "操作者が『Said』をやったと押しました: At home, done。 中身は `tabs deck show %d --book personal` で読めます" % said
    assert "操作者が『Plain』をやったと押しました。" in notice_text(item_service.move_state(database, HUMAN, a_do(database, ids["task"], title="Plain"), State.DONE).notices[0], "personal")


def test_your_turn_says_what_each_row_asks_the_dos_stay_when_the_task_is_answered_and_the_answered_row_names_them(database: DeckDatabase) -> None:
    ids = build_tree(database)
    ask(database, ids["task"])
    question_service.answer_question(database, SAID, ids["task"], "I will do it at home", operator_does=DO)
    turn = read_your_turn([("personal", database)])
    assert [(entry["item"]["title"], entry["kind"]) for entry in turn["open"]] == [("Make the key again", "do")]
    (answered,) = turn["answered"]
    assert answered["item"]["id"] == ids["task"] and answered["item"]["state"] == "doing"
    assert [row["title"] for row in answered["dos"]] == ["Make the key again"]
    assert turn["count"] == 1


def test_a_do_that_is_done_leaves_your_turn_and_is_not_an_answer(database: DeckDatabase) -> None:
    ids = build_tree(database)
    row = a_do(database, ids["task"])
    assert [entry["kind"] for entry in read_your_turn([("personal", database)])["open"]] == ["do"]
    item_service.move_state(database, HUMAN, row, State.DONE)
    turn = read_your_turn([("personal", database)])
    assert turn["open"] == [] and turn["answered"] == []


def test_a_request_the_operator_asked_for_that_someone_else_did_is_news_until_seen_and_for_fourteen_days(database: DeckDatabase) -> None:
    ids = build_tree(database)
    asked = item_service.create_item(database, ALPHA, build_tree_task(database, ids, request_text="Please write the note")).id
    item_service.move_state(database, ALPHA, asked, State.DOING)
    item_service.move_state(database, ALPHA, asked, State.DONE, evidence="Written https://example.test/proof")
    (news,) = read_your_turn([("personal", database)])["news"]
    assert news["item"]["id"] == asked and read_your_turn([("personal", database)])["count"] == 0, "a row done is only looked at"
    review_service.look_at_changes(database, HUMAN, [news["event_id"]], how="seen")
    assert read_your_turn([("personal", database)])["news"] == []


def test_a_row_without_the_operators_words_or_done_by_the_operator_is_no_news(database: DeckDatabase) -> None:
    ids = build_tree(database)
    plain = item_service.create_item(database, ALPHA, build_tree_task(database, ids)).id
    own = item_service.create_item(database, ALPHA, build_tree_task(database, ids, request_text="Please")).id
    for row in (plain, own):
        item_service.move_state(database, ALPHA, row, State.DOING)
    item_service.move_state(database, ALPHA, plain, State.DONE, evidence="Written https://example.test/proof")
    item_service.move_state(database, HUMAN, own, State.DONE, evidence="I did it https://example.test/proof")
    assert read_your_turn([("personal", database)])["news"] == []


def build_tree_task(database: DeckDatabase, ids: dict[str, int], **changes):
    from backend.tests.deck.builders import ESTIMATES, task

    return task(parent_id=ids["project"], title=changes.pop("title", "A row"), **ESTIMATES, actual_head_pct=0.1, actual_children_pct=0.0, actual_hours=0.1, **changes)
