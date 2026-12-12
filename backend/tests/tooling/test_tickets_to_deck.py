"""`scripts/tickets_to_deck.py`: every ticket that is not closed becomes one Deck row (a task for an open or waiting ticket, a
question for the operator for one that waits on them, a provisional row for a question with no recommendation or no choices), a
closed ticket is left, a dry run writes nothing, and a second `--apply` makes no row twice.

The backend is the real doors of Deck and of the tickets (in this process, with the guard replaced), and the move talks to them in
HTTP, as it does to a running backend.
"""
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from starlette.testclient import TestClient

from backend._common import paths
from backend.deck.rules.judged_text import ASK_DONE_CONDITION
from backend.routes import deck as deck_routes
from backend.routes import tickets as ticket_routes
from backend.tests.deck.deck_env import CLIENT_TIER_ID, DECK_TIER_ID, deck_env  # noqa: F401
from backend.tickets import ticket_add_refusals, ticket_places

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from scripts import tickets_to_deck  # noqa: E402
from scripts.ticket_move import BackendRefused, DeckBackend, apply_moves, plan_moves  # noqa: E402
from scripts.ticket_move.row_draft import DESCRIPTION_HEAD_CHARS, candidates_of  # noqa: E402
from scripts.ticket_move.ticket_facts import facts_of  # noqa: E402

RUNNER = "ses_deck"
QUESTION = "One line or two?\n\n- `one line`: shorter title\n- `two lines`: keeps every word"
FAR_DAY = "2099-12-31"


def _call(client: TestClient):
    def call(method, path, form, body):
        answer = client.request(method, path, data=form, json=body)
        return answer.status_code, answer.json()

    return call


@pytest.fixture
def moving(deck_env, monkeypatch):  # noqa: F811
    """The doors of Deck and of the tickets under one app, the tickets kept under the test's folder, and one ticket of each
    kind: open (held by `ses_client`), waiting (held by `ses_deck`), a question with a recommendation and choices, a question
    with neither, a closed one, and an open one held by the tab of the company's boundary, whose book `ses_deck` may not read."""
    monkeypatch.setattr(paths, "TICKETS_DIR", deck_env.root / "tickets")
    ticket_places.forget_all()
    ticket_add_refusals.remove_all()
    app = FastAPI()
    app.include_router(deck_routes.router)
    app.include_router(ticket_routes.router)
    with TestClient(app) as client:
        tickets = {}

        def open_ticket(name: str, tab: str, title: str, text: str, **form: str) -> str:
            made = client.post("/tickets", data={"from": tab, "title": title, "text": text, **form})
            assert made.status_code == 200, made.text
            tickets[name] = made.json()["id"]
            return tickets[name]

        open_ticket("open", "ses_client", "Fix the wrapped title", "The title wraps on page 3.\nKeep it on one line.", due=FAR_DAY)
        waiting = open_ticket("waiting", "ses_deck", "Wait for the sample deck", "Needs the sample deck.")
        client.post(f"/tickets/{waiting}/entries", data={"from": "ses_deck", "text": "Waiting for the sample deck", "waiting": "true"})
        asked = open_ticket("asked", "ses_client", "Shorten the title?", "A question follows.")
        client.post(f"/tickets/{asked}/asks", data={"from": "ses_client", "kind": "decide", "text": QUESTION,
                                                     "recommend": "one line", "due": FAR_DAY})
        bare = open_ticket("bare", "ses_client", "Which colour?", "No choices here.")
        client.post(f"/tickets/{bare}/asks", data={"from": "ses_client", "kind": "decide", "text": "Which colour?", "due": FAR_DAY})
        done = open_ticket("closed", "ses_client", "Already done", "Done long ago.")
        client.post(f"/tickets/{done}/close", data={"from": "ses_client", "text": "done"})
        open_ticket("company", "ses_company", "A company matter", "Kept in the company's book.")
        yield SimpleNamespace(client=client, tickets=tickets, call=_call(client), env=deck_env)


def _backend(moving) -> DeckBackend:
    return DeckBackend(moving.call, RUNNER)


def _source_rows(moving, book: str = "personal") -> dict[str, dict]:
    rows = moving.client.get("/deck/items", params={"tab": RUNNER, "book": book, "state": "all"}).json()["items"]
    return {row["source_id"]: row for row in rows if row["source_name"] == "ticket"}


def _statuses(moving) -> dict[str, str]:
    return {row["id"]: row["status"] for row in moving.client.get("/tickets").json()["tickets"]}


def _last_word(moving, ticket: str) -> str:
    lines = moving.client.get(f"/tickets/{ticket}", params={"reader": RUNNER}).json()["entries"]
    return next((line["text"] for line in reversed(lines) if line["kind"] == "closed"), "")


def test_a_dry_run_writes_nothing_and_says_what_each_open_ticket_becomes(moving, capsys):
    before = _statuses(moving)
    assert tickets_to_deck.main(["--as", RUNNER], call=moving.call) == 1      # the company's ticket cannot be moved
    table = capsys.readouterr().out
    assert _source_rows(moving) == {} and _statuses(moving) == before
    for name in ("open", "waiting", "asked", "bare", "company"):
        assert moving.tickets[name] in table
    assert moving.tickets["closed"] not in table
    assert "票 5 枚: 行を作る 4・行はある 0・移せない 1" in table
    assert "provisional-ask" in table and f"{moving.tickets['company']}: " in table and "deck_unknown_book" in table


def test_apply_makes_one_row_for_each_open_ticket_and_closes_it_naming_the_row(moving):
    assert tickets_to_deck.main(["--apply", "--as", RUNNER], call=moving.call) == 1
    rows, ids = _source_rows(moving), moving.tickets
    assert set(rows) == {ids["open"], ids["waiting"], ids["asked"], ids["bare"]}

    task = rows[ids["open"]]
    assert (task["level"], task["state"], task["assignee"], task["title"], task["due"]) == (
        "task", "todo", CLIENT_TIER_ID, "Fix the wrapped title", FAR_DAY)
    assert ids["open"] in task["description"] and "The title wraps on page 3." in task["description"]
    assert rows[ids["waiting"]]["state"] == "waiting" and rows[ids["waiting"]]["assignee"] == DECK_TIER_ID
    assert rows[ids["waiting"]]["wait_condition"] == "Waiting for the sample deck"

    question = rows[ids["asked"]]
    assert (question["level"], question["state"], question["assignee"], question["counterpart_tab"]) == (
        "subtask", "todo", "operator", "ses_client")
    assert (question["recommendation"], question["candidates"], question["due"], question["done_condition"]) == (
        "one line", ["one line", "two lines"], FAR_DAY, ASK_DONE_CONDITION)
    assert rows[ids["bare"]]["state"] == "provisional" and rows[ids["bare"]]["candidates"] == []

    statuses = _statuses(moving)
    for name in ("open", "waiting", "asked", "bare"):
        assert statuses[ids[name]] == "closed"
        assert _last_word(moving, ids[name]) == f"Deck #personal#{rows[ids[name]]['id']} へ移した"
    assert statuses[ids["company"]] == "open" and statuses[ids["closed"]] == "closed"
    assert _last_word(moving, ids["closed"]) == "done"


def test_a_second_apply_makes_no_row_twice(moving):
    tickets_to_deck.main(["--apply", "--as", RUNNER], call=moving.call)
    first = _source_rows(moving)
    assert tickets_to_deck.main(["--apply", "--as", RUNNER], call=moving.call) == 1
    again = _source_rows(moving)
    assert {key: row["id"] for key, row in again.items()} == {key: row["id"] for key, row in first.items()}
    assert len(moving.client.get("/deck/items", params={"tab": RUNNER, "book": "personal", "state": "all"}).json()["items"]) == len(
        again) + _standing_rows(moving)


def _standing_rows(moving) -> int:
    rows = moving.client.get("/deck/items", params={"tab": RUNNER, "book": "personal", "state": "all"}).json()["items"]
    return sum(row["source_name"] != "ticket" for row in rows)


def test_a_run_that_stopped_before_closing_a_ticket_goes_on_from_its_row(moving, monkeypatch):
    backend = _backend(moving)
    plans = [plan for plan in plan_moves(backend) if plan.ticket == moving.tickets["open"]]
    real_close = DeckBackend.close_ticket

    def close_fails(self, ticket, words):
        raise BackendRefused("close", 0, {"detail": {"code": "deck_not_sent", "message": "no answer"}})

    monkeypatch.setattr(DeckBackend, "close_ticket", close_fails)
    [failed] = apply_moves(backend, plans)
    assert failed.result == "failed" and _statuses(moving)[moving.tickets["open"]] == "open"
    made = _source_rows(moving)[moving.tickets["open"]]["id"]

    monkeypatch.setattr(DeckBackend, "close_ticket", real_close)
    [plan] = [plan for plan in plan_moves(backend) if plan.ticket == moving.tickets["open"]]
    assert (plan.action, plan.row) == ("attach", made)
    [moved] = apply_moves(backend, [plan])
    assert (moved.result, moved.row) == ("moved", made)
    assert _statuses(moving)[moving.tickets["open"]] == "closed"
    assert [row["id"] for row in _source_rows(moving).values()].count(made) == 1


def test_a_ticket_whose_book_this_tab_may_not_read_stays_open_with_the_reason(moving):
    [company] = [plan for plan in plan_moves(_backend(moving)) if plan.ticket == moving.tickets["company"]]
    assert company.action == "skip" and "deck_unknown_book" in company.reason


def test_the_choices_of_a_question_are_the_labels_of_its_bullets():
    assert candidates_of(QUESTION) == ["one line", "two lines"]
    assert candidates_of("Pick one:\n1. A: first\n2) B — second\n* **C**") == ["A", "B", "C"]
    assert candidates_of("Only one:\n- lonely") == []
    assert candidates_of("No bullets at all") == []


def test_a_row_takes_the_head_of_a_long_request_and_names_the_ticket_for_the_rest():
    long_request = "x" * (DESCRIPTION_HEAD_CHARS + 50)
    facts = facts_of({"id": "home-261213-01", "status": "open", "title": "T"},
                     [{"kind": "opened", "text": long_request, "title": "T"}])
    from scripts.ticket_move.row_draft import draft_of
    description = draft_of(facts, tier_id="a:b", owner_tab="ses_x", project_id=1, waiting_task_id=2).fields["description"]
    assert description.startswith("x" * DESCRIPTION_HEAD_CHARS + "…") and "home-261213-01" in description
    assert "x" * (DESCRIPTION_HEAD_CHARS + 1) not in description


def test_a_line_the_guard_hid_gives_no_words_to_the_row():
    facts = facts_of({"id": "t-1", "status": "open", "title": "Listed title"},
                     [{"kind": "opened", "hidden": True, "text": "読めない境界の書き足し"}])
    assert (facts.title, facts.body) == ("Listed title", "")
