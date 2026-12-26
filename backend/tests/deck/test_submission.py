"""A task or request that somebody looks at before it is done: the holder puts it out (`doing` → `review`) with a sentence and a link, only the reviewer
or the operator passes it or sends it back, a row with a reviewer and no pass is not done (it may be cancelled), the holder neither takes off nor changes
the reviewer, a row with no reviewer is as before; and nothing of it is lost on the other ways a row goes (back to provisional and restored, the
progress of its project, the operator's turn and its push, the notices and their route, the move of a book)."""
from __future__ import annotations

from typing import Any

import pytest

from backend.deck.doors.notice_relay.notice_route import last_tab_writer
from backend.deck.doors.your_turn import read_your_turn
from backend.deck.merge.destination_rewrite import PARTY_COLUMNS as REWRITTEN_COLUMNS
from backend.deck.merge.plan_items import PARTY_COLUMNS
from backend.deck.refused import Refused
from backend.deck.rules.push_lines import turn_lines
from backend.deck.rules.waiting_since import waiting_since
from backend.deck.service import item_service, link_service, read_service, submission_service
from backend.deck.store.deck_database import DeckDatabase
from backend.deck.vocabulary import OPERATOR, Holding, Level, LinkKind, NoticeKind, State
from backend.tests.deck.builders import ACTUALS, ESTIMATES, HUMAN, build_tree, subtask, tab, task

REVIEWER_TIER = "a:beta"
HOLDER = tab("alpha", "tab-alpha")
REVIEWER = tab(REVIEWER_TIER, "tab-beta")
OTHER = tab("a:gamma", "tab-gamma")
SHOWN = "The new column is on the board: https://example.test/page"
EVIDENCE = "merged https://example.test/pull/1"


def codes(call) -> list[str]:
    with pytest.raises(Refused) as caught:
        call()
    return caught.value.codes


def taken_up(database: DeckDatabase, **changes: Any) -> int:
    """A task of `alpha` in `doing` under the sample tree, with its estimates and actuals."""
    ids = build_tree(database)
    values = {"parent_id": ids["project"], **ESTIMATES, **ACTUALS, **changes}
    row = item_service.create_item(database, HOLDER, task(**values)).id or 0
    item_service.move_state(database, HOLDER, row, State.DOING)
    return row


def row_of(database: DeckDatabase, item_id: int):
    found = read_service.get_item(database, item_id)
    assert found is not None
    return found


def put_out(database: DeckDatabase, reviewer: str = REVIEWER_TIER) -> int:
    row = taken_up(database)
    submission_service.submit(database, HOLDER, row, SHOWN, reviewer=reviewer)
    return row


def done(database: DeckDatabase, item_id: int, writer=HOLDER):
    return item_service.move_state(database, writer, item_id, State.DONE, evidence=EVIDENCE)


def test_the_holder_puts_a_row_out_and_the_reviewer_is_told(database: DeckDatabase) -> None:
    row = taken_up(database)
    result = submission_service.submit(database, HOLDER, row, SHOWN, reviewer=REVIEWER_TIER)
    assert (result.item.state, result.item.reviewer, result.item.review_note, result.item.review_passed_at) == (State.REVIEW, REVIEWER_TIER, SHOWN, None)
    assert [(notice.kind, notice.to, notice.item_id) for notice in result.notices] == [(NoticeKind.REVIEW_ASKED, REVIEWER_TIER, row)]


def test_a_row_is_put_out_only_whole_by_its_holder_from_doing(database: DeckDatabase) -> None:
    row = taken_up(database)
    assert codes(lambda: submission_service.submit(database, HOLDER, row, SHOWN)) == ["missing_field:reviewer"]
    assert codes(lambda: submission_service.submit(database, HOLDER, row, None, reviewer=REVIEWER_TIER)) == ["missing_field:review_note"]
    assert codes(lambda: submission_service.submit(database, HOLDER, row, "look at it", reviewer=REVIEWER_TIER)) == ["review_note_without_link"]
    assert codes(lambda: submission_service.submit(database, HOLDER, row, "https://example.test/x", reviewer=REVIEWER_TIER)) == ["review_note_without_sentence"]
    assert codes(lambda: submission_service.submit(database, REVIEWER, row, SHOWN, reviewer=REVIEWER_TIER)) == ["not_your_row"]
    assert codes(lambda: submission_service.submit(database, HOLDER, row, SHOWN, reviewer="alpha")) != []
    assert row_of(database, row).state is State.DOING and row_of(database, row).reviewer is None
    item_service.move_state(database, HOLDER, row, State.TODO)
    assert codes(lambda: submission_service.submit(database, HOLDER, row, SHOWN, reviewer=REVIEWER_TIER)) == ["move_not_allowed:todo>review"]


def test_the_reviewer_is_a_tier_or_the_operator_and_not_the_holder(database: DeckDatabase) -> None:
    row = taken_up(database, assignee="a:alpha")
    assert codes(lambda: item_service.update_item(database, HUMAN, row, {"reviewer": "Taro"})) == ["invalid_value:reviewer"]
    assert codes(lambda: item_service.update_item(database, HUMAN, row, {"reviewer": "a:alpha"})) == ["reviewer_is_assignee"]
    project = row_of(database, row).parent_id or 0
    assert codes(lambda: item_service.update_item(database, HUMAN, project, {"reviewer": OPERATOR})) == ["review_only_task_or_subtask"]
    assert item_service.update_item(database, HUMAN, row, {"reviewer": OPERATOR}).item.reviewer == OPERATOR


def test_a_row_enters_review_by_putting_it_out_only(database: DeckDatabase) -> None:
    row = taken_up(database, reviewer=REVIEWER_TIER)
    assert codes(lambda: item_service.move_state(database, HOLDER, row, State.REVIEW)) == ["missing_field:review_note"]
    assert codes(lambda: item_service.update_item(database, HOLDER, row, {"review_note": SHOWN})) == ["field_not_editable:review_note"]
    assert codes(lambda: item_service.update_item(database, HOLDER, row, {"review_passed_at": "2026-12-20T00:00:00+09:00"})) == ["field_not_editable:review_passed_at"]
    assert codes(lambda: item_service.item_from_fields({"level": "task", "title": "t", "review_passed_at": "x"})) == ["field_not_allowed:review_passed_at"]
    assert codes(lambda: item_service.upsert_by_source(database, HOLDER, "list", "1", {"review_passed_at": "x"})) == ["field_not_allowed:review_passed_at"]


def test_only_the_reviewer_and_the_operator_pass_a_row_or_send_it_back(database: DeckDatabase) -> None:
    row = put_out(database)
    for writer in (HOLDER, OTHER):
        assert codes(lambda: submission_service.judge(database, writer, row, "pass")) == ["not_the_reviewer"]
        assert codes(lambda: submission_service.judge(database, writer, row, "fix", reason="no")) == ["not_the_reviewer"]
    assert codes(lambda: submission_service.judge(database, REVIEWER, row, "fix")) == ["missing_field:reason"]
    sent_back = submission_service.judge(database, REVIEWER, row, "fix", reason="The column is cut.\nWiden it.")
    assert (sent_back.item.state, sent_back.item.review_passed_at) == (State.DOING, None)
    assert [(n.kind, n.to, n.detail) for n in sent_back.notices] == [(NoticeKind.REVIEW_FIX, "alpha", "The column is cut.\nWiden it.")]
    assert any(event.payload.get("reason") == "The column is cut.\nWiden it." for event in read_service.events_of(database, row))
    assert codes(lambda: submission_service.judge(database, REVIEWER, row, "pass")) == ["not_in_review"]
    submission_service.submit(database, HOLDER, row, SHOWN)
    passed = submission_service.judge(database, REVIEWER, row, "pass")
    assert passed.item.state is State.DOING and passed.item.review_passed_at
    assert [(n.kind, n.to) for n in passed.notices] == [(NoticeKind.REVIEW_PASSED, "alpha")]


def test_a_tab_passes_for_the_operator_only_with_their_words(database: DeckDatabase) -> None:
    row = put_out(database, OPERATOR)
    assert codes(lambda: submission_service.judge(database, HOLDER, row, "pass")) == ["not_the_reviewer"]
    assert submission_service.judge(database, HOLDER.with_operator_said("pass it"), row, "pass").item.review_passed_at


def test_a_row_with_a_reviewer_is_not_done_until_passed_but_may_be_cancelled(database: DeckDatabase) -> None:
    row = taken_up(database, reviewer=REVIEWER_TIER)
    assert codes(lambda: done(database, row)) == ["review_not_passed"]
    assert codes(lambda: done(database, row, HUMAN)) == ["review_not_passed"]
    submission_service.submit(database, HOLDER, row, SHOWN)
    assert codes(lambda: done(database, row)) == ["review_not_passed"]
    submission_service.judge(database, REVIEWER, row, "pass")
    assert done(database, row).item.state is State.DONE


def test_a_row_put_out_again_has_no_pass(database: DeckDatabase) -> None:
    row = put_out(database)
    submission_service.judge(database, REVIEWER, row, "pass")
    assert submission_service.submit(database, HOLDER, row, SHOWN).item.review_passed_at is None
    assert codes(lambda: done(database, row)) == ["review_not_passed"]


def test_a_row_in_review_is_cancelled(database: DeckDatabase) -> None:
    row = put_out(database)
    cancelled = item_service.move_state(database, HUMAN, row, State.CANCELLED, reason="not needed")
    assert cancelled.item.state is State.CANCELLED


def test_the_holder_draws_a_row_back_without_a_pass(database: DeckDatabase) -> None:
    row = put_out(database)
    assert codes(lambda: item_service.start_item(database, OTHER, row, "conversation")) == ["not_your_row"]
    drawn = item_service.start_item(database, HOLDER, row, "conversation").item
    assert (drawn.state, drawn.review_passed_at) == (State.DOING, None)
    assert codes(lambda: done(database, row)) == ["review_not_passed"]


def test_the_holder_neither_takes_off_nor_changes_the_reviewer(database: DeckDatabase) -> None:
    ids = build_tree(database)
    asker = tab("a:asker", "tab-asker")
    row = item_service.create_item(database, asker, task(parent_id=ids["project"], reviewer=REVIEWER_TIER)).id or 0
    for value in (None, "", "a:gamma"):
        assert codes(lambda: item_service.update_item(database, HOLDER, row, {"reviewer": value})) == ["reviewer_locked"]
    assert codes(lambda: item_service.update_item(database, OTHER, row, {"reviewer": None})) == ["reviewer_locked"]
    assert item_service.update_item(database, asker, row, {"reviewer": "a:gamma"}).item.reviewer == "a:gamma"
    assert item_service.update_item(database, OTHER, row, {"reviewer": REVIEWER_TIER}).item.reviewer == REVIEWER_TIER
    assert item_service.update_item(database, HOLDER.with_operator_said("drop it"), row, {"reviewer": ""}).item.reviewer is None


def test_the_holder_cannot_change_the_reviewer_by_putting_the_row_out(database: DeckDatabase) -> None:
    row = taken_up(database, reviewer=REVIEWER_TIER)
    assert codes(lambda: submission_service.submit(database, HOLDER, row, SHOWN, reviewer="a:gamma")) == ["reviewer_locked"]
    assert row_of(database, row).reviewer == REVIEWER_TIER


def test_another_reviewer_is_told_and_no_reviewer_puts_the_row_back_to_work(database: DeckDatabase) -> None:
    row = put_out(database)
    changed = item_service.update_item(database, HUMAN, row, {"reviewer": "a:gamma"})
    assert [(n.kind, n.to) for n in changed.notices] == [(NoticeKind.REVIEW_ASKED, "a:gamma")]
    dropped = item_service.update_item(database, HUMAN, row, {"reviewer": None})
    assert (dropped.item.state, dropped.item.review_note, dropped.item.review_passed_at) == (State.DOING, None, None)
    assert [(n.kind, n.to, n.detail) for n in dropped.notices] == [(NoticeKind.REVIEW_FIX, "alpha", "")]


def test_a_row_with_no_reviewer_is_done_as_before(database: DeckDatabase) -> None:
    row = taken_up(database)
    assert done(database, row).item.state is State.DONE


def test_a_row_put_back_to_provisional_comes_back_in_review_with_its_fields(database: DeckDatabase) -> None:
    row = put_out(database)
    words = HOLDER.with_operator_said("put it back")
    with database.transaction() as connection:
        item_service.back_to_provisional_within(connection, database.now(), words, row, "bundle")
    held = row_of(database, row)
    assert (held.state, held.reviewer, held.review_note) == (State.PROVISIONAL, REVIEWER_TIER, SHOWN)
    with database.transaction() as connection:
        item_service.restore_within(connection, database.now(), words, row, State.REVIEW, "bundle")
    back = row_of(database, row)
    assert (back.state, back.reviewer, back.review_note) == (State.REVIEW, REVIEWER_TIER, SHOWN)


def test_a_project_counts_its_rows_in_review(database: DeckDatabase) -> None:
    row = put_out(database)
    project = row_of(database, row).parent_id or 0
    progress = read_service.derived_of_all(database)[project].progress
    assert (progress.review, progress.doing, progress.total) == (1, 0, 2)


def test_a_row_for_the_operator_to_review_is_on_their_turn_and_pushed_again_when_put_out_again(database: DeckDatabase) -> None:
    row = put_out(database, OPERATOR)
    first = read_your_turn([("personal", database)])
    assert [(entry["item"]["id"], entry["kind"]) for entry in first["open"]] == [(row, "review")] and first["count"] == 1
    line = turn_lines("personal", first)[0]
    assert line.title == "task" and ":review:" in line.key
    submission_service.judge(database, HUMAN, row, "fix", reason="again")
    assert read_your_turn([("personal", database)])["open"] == []
    submission_service.submit(database, HOLDER, row, SHOWN)
    assert turn_lines("personal", read_your_turn([("personal", database)]))[0].key != line.key


def test_a_row_in_review_is_pushed_once_however_often_its_other_fields_are_written(database: DeckDatabase) -> None:
    row = put_out(database, OPERATOR)
    line = turn_lines("personal", read_your_turn([("personal", database)]))[0]
    item_service.update_item(database, HOLDER, row, {"next_step": "wait for the answer"})
    assert turn_lines("personal", read_your_turn([("personal", database)]))[0].key == line.key


def test_the_reviewer_finds_the_row_in_their_own_list_while_it_is_in_review(database: DeckDatabase) -> None:
    row = taken_up(database, reviewer=REVIEWER_TIER)
    assert read_service.list_mine(database, REVIEWER_TIER) == []
    submission_service.submit(database, HOLDER, row, SHOWN)
    assert [(item.id, how) for item, how in read_service.list_mine(database, REVIEWER_TIER)] == [(row, (Holding.REVIEWER,))]
    submission_service.judge(database, REVIEWER, row, "pass")
    assert read_service.list_mine(database, REVIEWER_TIER) == []


def test_a_row_that_waits_behind_one_the_operator_reviews_waits_behind_the_operator(database: DeckDatabase) -> None:
    row = put_out(database, OPERATOR)
    behind = item_service.create_item(database, HOLDER, task(parent_id=row_of(database, row).parent_id, title="behind")).id or 0
    link_service.add_link(database, HOLDER, behind, LinkKind.DEPENDS, row)
    assert read_service.operator_waits_of_all(database) == {behind: [row]}
    submission_service.judge(database, HUMAN, row, "pass")
    assert read_service.operator_waits_of_all(database) == {}


def test_a_row_for_the_operator_to_review_has_waited_since_it_was_put_out(database: DeckDatabase) -> None:
    row = taken_up(database)
    put = submission_service.submit(database, HOLDER, row, SHOWN, reviewer=OPERATOR, at="2030-01-02T03:04:05+09:00").item
    assert waiting_since(read_service.events_of(database, row), "made") == put.updated_at


def test_a_row_for_another_tier_to_review_is_not_on_the_operators_turn(database: DeckDatabase) -> None:
    put_out(database)
    assert read_your_turn([("personal", database)])["open"] == []


def test_a_verdict_does_not_say_who_holds_the_row(database: DeckDatabase) -> None:
    row = put_out(database)
    submission_service.judge(database, REVIEWER, row, "pass")
    assert last_tab_writer(read_service.events_of(database, row)) == "tab-alpha"


def test_a_request_is_reviewed_as_a_task_is(database: DeckDatabase) -> None:
    ids = build_tree(database)
    row = item_service.create_item(database, HOLDER, subtask(parent_id=ids["task"], **ESTIMATES, **ACTUALS)).id or 0
    item_service.move_state(database, HOLDER, row, State.DOING)
    assert submission_service.submit(database, HOLDER, row, SHOWN, reviewer=REVIEWER_TIER).item.level is Level.SUBTASK
    assert codes(lambda: done(database, row)) == ["review_not_passed"]


def test_the_move_of_a_book_rewrites_the_reviewer_as_it_does_the_holder() -> None:
    assert "reviewer" in PARTY_COLUMNS and ("items", "reviewer") in REWRITTEN_COLUMNS
