"""What a refused write says to a tab: each refusal that a tab cannot get past by itself says what to do, and a parent that is not there is
said to be not there."""
from __future__ import annotations

import pytest
from fastapi import HTTPException

from backend.deck.doors.refusal import raise_refused
from backend.deck.refused import Refused
from backend.deck.service import item_service
from backend.deck.store.deck_database import DeckDatabase
from backend.tests.deck.builders import tab, task

ALPHA = tab("alpha", "tab-alpha")


def said(*codes: str) -> tuple[int, str]:
    """The status and the message of the refusal with `codes`."""
    with pytest.raises(HTTPException) as caught:
        raise_refused(Refused(list(codes)))
    return caught.value.status_code, caught.value.detail["message"]


@pytest.mark.parametrize("code, words", [
    ("operator_only:confirm_provisional", ["--operator-said", "decide", "確定"]),
    ("human_answer_required", ["answer", "--operator-quote"]),
    ("operator_only:goal", ["--proposal", "cancel", "テーマ"]),
    ("operator_only:milestone", ["操作者の画面だけ", "link"]),
    ("theme_cycle", ["輪", "show"]),
    ("milestone_cycle", ["輪", "show"]),
    ("not_the_closer:project", ["持ち主", "show"]),
    ("not_the_closer:task", ["担当", "show"]),
    ("not_the_closer:subtask", ["担当", "問い"]),
    ("not_found:parent", ["--parent", "--under", "list"]),
    ("permanent_cannot_close", ["下の開いた行を先に移してください", "cancel", "list"]),
])
def test_a_refusal_a_tab_cannot_get_past_by_itself_says_what_to_do(code: str, words: list[str]) -> None:
    status, message = said(code)
    assert message.startswith(f"Deck が書きを断りました: {code} (") and all(word in message for word in words)
    assert status in (403, 404, 409)


@pytest.mark.parametrize("code, status, words", [
    ("theme_link_not_for_task", 400, ["タスクと依頼", "theme"]),
    ("milestone_after_upper", 400, ["期日", "上のマイルストーン"]),
    ("task_after_milestone", 400, ["期日", "親のマイルストーン"]),
    ("depends_same_level", 400, ["同じ段"]),
    ("theme_cycle", 409, ["輪"]),
    ("milestone_cycle", 409, ["輪"]),
    ("operator_only:goal", 403, ["操作者の画面だけ"]),
    ("operator_only:milestone", 403, ["操作者の画面だけ"]),
])
def test_a_refusal_about_the_kinds_of_rows_has_its_status_and_its_words(code: str, status: int, words: list[str]) -> None:
    found_status, message = said(code)
    assert found_status == status and message.startswith(f"Deck が書きを断りました: {code} (") and all(word in message for word in words)


def test_an_assignee_that_cannot_read_the_book_is_a_conflict_and_the_words_send_the_asking_by_a_message():
    status, message = said("assignee_cannot_read_book:agent_a:tiers/Guard")
    assert status == 409
    assert "担当の段 agent_a:tiers/Guard はこの帳面を読めません" in message and "`tabs send <段> <本文の file>`" in message and "行を作らずに" in message


def test_a_refusal_that_needs_no_words_stays_as_it_was() -> None:
    assert said("move_not_allowed:todo>todo") == (409, "Deck が書きを断りました: move_not_allowed:todo>todo")


def test_a_row_under_a_parent_that_is_not_there_is_not_found_and_the_words_say_where_to_look(database: DeckDatabase) -> None:
    with pytest.raises(Refused) as refused:
        item_service.create_item(database, ALPHA, task(parent_id=404))
    assert refused.value.codes == ["not_found:parent"]
    assert said(*refused.value.codes)[0] == 404
