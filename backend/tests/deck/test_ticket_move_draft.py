"""What a ticket becomes in Deck: a task for an open or waiting ticket, a question for the operator for one that waits on them
(a provisional row when it has no recommendation, no choices or no day), the choices read from the bullets of its question, a
description that keeps the head of the request and names the ticket, and a log line that holds ids and counts only.
"""
from __future__ import annotations

import pytest

from backend.deck.rules.judged_text import ASK_DONE_CONDITION
from backend.deck.ticket_move import (CREATED, EXISTED, LEFT, TicketMove, candidates_of, counts_of, draft_of, facts_of, moved_words,
                                      summary_of)
from backend.deck.ticket_move.row_draft import DESCRIPTION_HEAD_CHARS

QUESTION = "One line or two?\n\n- `one line`: shorter title\n- `two lines`: keeps every word"
TIER = "agent_a:tiers/AP/tiers/Client"


def _draft(status: str, entries: list[dict], due: str | None = None):
    facts = facts_of({"id": "home-261213-01", "status": status, "due": due}, entries)
    return draft_of(facts, tier_id=TIER, owner_tab="ses_client", project_id=10, waiting_task_id=11)


def _opened(text: str = "Move the title.\nKeep it short.", title: str = "Fix the title") -> dict:
    return {"kind": "opened", "title": title, "text": text, "tab": "ses_client"}


def _asked(text: str = QUESTION, **extra: str) -> dict:
    return {"kind": "asked", "text": text, "ask_kind": "decide", "tab": "ses_client", **extra}


def test_an_open_ticket_becomes_a_task_of_its_tier_under_its_standing_project():
    draft = _draft("open", [_opened()], due="2099-12-30")
    assert draft.kind == "task"
    assert (draft.fields["level"], draft.fields["parent_id"], draft.fields["assignee"], draft.fields["state"], draft.fields["due"]) == (
        "task", 10, TIER, "todo", "2099-12-30")
    assert draft.fields["title"] == "Fix the title" and "home-261213-01" in draft.fields["done_condition"]


def test_a_waiting_ticket_becomes_a_waiting_task_that_says_what_it_waits_for():
    waiting = {"kind": "added", "text": "Waiting for the sample deck\nmore words", "waiting": True, "tab": "ses_client"}
    draft = _draft("waiting", [_opened(), waiting])
    assert (draft.fields["state"], draft.fields["wait_condition"]) == ("waiting", "Waiting for the sample deck")
    assert "wait_condition" not in _draft("open", [_opened(), waiting]).fields


def test_a_question_with_a_recommendation_choices_and_a_day_is_the_operators_to_answer_and_otherwise_provisional():
    full = _draft("waiting-operator", [_opened(), _asked(recommend="one line", due="2099-12-31")])
    assert full.kind == "ask"
    assert (full.fields["level"], full.fields["parent_id"], full.fields["assignee"], full.fields["counterpart_tab"],
            full.fields["state"]) == ("subtask", 11, "operator", "ses_client", "todo")
    assert (full.fields["recommendation"], full.fields["candidates"], full.fields["due"], full.fields["done_condition"]) == (
        "one line", ["one line", "two lines"], "2099-12-31", ASK_DONE_CONDITION)
    for entries in ([_asked(due="2099-12-31")], [_asked(recommend="one line", due="2099-12-31", text="Which colour?")],
                    [_asked(recommend="one line")]):
        bare = _draft("waiting-operator", [_opened(), *entries])
        assert (bare.kind, bare.fields["state"]) == ("provisional-ask", "provisional")


def test_the_choices_of_a_question_are_the_labels_of_its_bullets():
    assert candidates_of(QUESTION) == ["one line", "two lines"]
    assert candidates_of("Pick one:\n1. A: first\n2) B — second\n* **C**") == ["A", "B", "C"]
    assert candidates_of("Only one:\n- lonely") == []
    assert candidates_of("No bullets at all") == []


def test_a_row_takes_the_head_of_a_long_request_and_names_the_ticket_for_the_rest():
    description = _draft("open", [_opened(text="x" * (DESCRIPTION_HEAD_CHARS + 50))]).fields["description"]
    assert description.startswith("x" * DESCRIPTION_HEAD_CHARS + "…") and "home-261213-01" in description
    assert "x" * (DESCRIPTION_HEAD_CHARS + 1) not in description


def test_a_ticket_with_no_title_line_is_named_by_its_first_words_and_else_by_its_id():
    assert facts_of({"id": "t-1", "status": "open"}, [{"kind": "opened", "text": "First words\nsecond"}]).title == "First words"
    assert facts_of({"id": "t-1", "status": "open"}, []).title == "t-1"


def test_the_log_line_holds_ids_and_counts_and_no_word_of_a_ticket():
    moves = [TicketMove("t-1", CREATED, "personal", 5), TicketMove("t-2", EXISTED, "personal", 6),
             TicketMove("t-3", LEFT, reason="no_owner")]
    assert (counts_of(moves).created, counts_of(moves).existed, counts_of(moves).left) == (1, 1, 1)
    assert summary_of(moves) == "created=1 existed=1 left=1 t-3=no_owner"
    assert moved_words("personal", 5) == "Deck #personal#5 へ移した"


def test_a_book_with_no_standing_rows_gets_tasks_with_no_parent_and_no_row_for_a_question():
    task = draft_of(facts_of({"id": "home-261213-01", "status": "open", "due": None}, [_opened()]), tier_id=TIER, owner_tab="ses_client",
                    project_id=None, waiting_task_id=None)
    assert (task.fields["level"], task.fields["parent_id"]) == ("task", None)
    with pytest.raises(ValueError):
        draft_of(facts_of({"id": "home-261213-01", "status": "waiting-operator", "due": None},
                          [_opened(), _asked(recommend="one line", due="2099-12-31")]), tier_id=TIER, owner_tab="ses_client",
                 project_id=None, waiting_task_id=None)
