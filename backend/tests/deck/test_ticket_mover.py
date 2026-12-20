"""The move of the open tickets into Deck when the backend starts: with the setting on and no marker, each open ticket becomes one
row in the default book of its holder's tier and is closed by the client naming the row, a closed ticket is left, a second start
makes no row twice and goes on from a row whose ticket was not closed, the marker is placed only when no ticket is left, and with
the setting off or the marker there nothing is done. The log holds ids and counts, never a title.
"""
from __future__ import annotations

import asyncio
import json
import logging

import pytest
from fastapi import HTTPException

import backend._common.config as config_mod
from backend._common import paths
from backend.deck.doors import ticket_mover
from backend.deck.doors.book_access import default_book_name
from backend.deck.doors.caller import caller_of
from backend.deck.doors.open_books import database_of
from backend.deck.doors.tier_id import standing_name
from backend.deck.rules import permanent_names
from backend.deck.sample import legacy_standing
from backend.deck.service import item_service
from backend.deck.store import item_rows
from backend.deck.vocabulary import State
from backend.deck.store.book_declarations import read_declarations
from backend.tests.async_run import run
from backend.tests.deck.builders import HUMAN
from backend.tests.deck.deck_env import CLIENT_TIER_ID, DECK_TIER_ID, deck_env  # noqa: F401
from backend.tests.tickets.samples import add_line, ask_line, close_line, make_ticket
from backend.tickets import ticket_file, ticket_index, ticket_places

QUESTION = "One line or two?\n\n- `one line`: shorter title\n- `two lines`: keeps every word"
FAR_DAY = "2099-12-31"
SECRET_TITLE = "Fix the wrapped title"


def _set_key(env, value: object) -> None:
    path = config_mod.CONFIG_PATH
    path.write_text(json.dumps({**json.loads(path.read_text()), ticket_mover.CONFIG_KEY: value}))
    config_mod.get_config.cache_clear()


@pytest.fixture
def bare_moving(deck_env, monkeypatch):  # noqa: F811
    """The tickets kept under the test's folder, the data folder (for the marker) too, the setting on, and one ticket of each kind:
    open (held by `ses_client`), waiting (`ses_deck`), a question with a recommendation and choices, a question with neither, a
    closed one, and an open one held by the tab of the company's boundary (whose book is the company's)."""
    monkeypatch.setattr(paths, "TICKETS_DIR", deck_env.root / "tickets")
    monkeypatch.setattr(paths, "DATA_DIR", deck_env.root / "data")
    ticket_places.forget_all()
    _set_key(deck_env, True)
    ids = {}

    def open_ticket(name: str, tab: str, title: str, text: str, due: str | None = None) -> str:
        ids[name] = make_ticket(tab, title, text, due=due)
        return ids[name]

    open_ticket("open", "ses_client", SECRET_TITLE, "The title wraps on page 3.\nKeep it on one line.", due="2099-12-30")
    waiting = open_ticket("waiting", "ses_deck", "Wait for the sample deck", "Needs the sample deck.")
    add_line(waiting, "ses_deck", "Waiting for the sample deck", waiting=True)
    asked = open_ticket("asked", "ses_client", "Shorten the title?", "A question follows.")
    ask_line(asked, "ses_client", QUESTION, recommend="one line", due=FAR_DAY)
    bare = open_ticket("bare", "ses_client", "Which colour?", "No choices here.")
    ask_line(bare, "ses_client", "Which colour?", due=FAR_DAY)
    done = open_ticket("closed", "ses_client", "Already done", "Done long ago.")
    close_line(done, "ses_client", "done")
    open_ticket("company", "ses_company", "A company matter", "Kept in the company's book.")
    deck_env.ids = ids
    return deck_env


@pytest.fixture
def moving(bare_moving):
    """`bare_moving` in a book that still holds the standing rows of the two tabs' tiers, as a book made before Deck stopped making them does."""
    for tab in ("ses_client", "ses_deck"):
        caller = caller_of(tab)
        database = database_of(read_declarations().find(default_book_name(caller)))
        legacy_standing.ensure_standing_rows(database, caller.writer, tab_name=standing_name(caller.tier_id), tier_id=caller.tier_id)
    return bare_moving


def _rows(env, book: str = "personal") -> dict[str, dict]:
    """The rows made from tickets in `book`, read by the tab that may read it."""
    reader = "ses_company" if book == "company" else "ses_deck"
    rows = env.client.get("/deck/items", params={"tab": reader, "book": book, "state": "all"}).json()["items"]
    return {row["source_id"]: row for row in rows if row["source_name"] == "ticket"}


def _status(ticket: str) -> str:
    return ticket_index.get(ticket).status


def _closing_line(ticket: str) -> dict:
    folder = paths.TICKETS_DIR
    return next(line for line in reversed(ticket_file.read(folder, ticket)) if line["kind"] == "closed")


def _start() -> None:
    run(ticket_mover.move_on_start())


def test_with_the_setting_on_and_no_marker_each_open_ticket_becomes_one_row_and_is_closed_naming_it(moving):
    _start()
    ids, rows = moving.ids, _rows(moving)
    assert set(rows) == {ids["open"], ids["waiting"], ids["asked"], ids["bare"]}

    task = rows[ids["open"]]
    assert (task["level"], task["state"], task["assignee"], task["title"], task["due"]) == (
        "task", "todo", CLIENT_TIER_ID, SECRET_TITLE, "2099-12-30")
    assert ids["open"] in task["description"] and "The title wraps on page 3." in task["description"]
    assert (rows[ids["waiting"]]["state"], rows[ids["waiting"]]["assignee"], rows[ids["waiting"]]["wait_condition"]) == (
        "waiting", DECK_TIER_ID, "Waiting for the sample deck")
    question = rows[ids["asked"]]
    assert (question["level"], question["state"], question["assignee"], question["counterpart_tab"], question["recommendation"],
            question["candidates"]) == ("subtask", "todo", "operator", "ses_client", "one line", ["one line", "two lines"])
    assert (rows[ids["bare"]]["state"], rows[ids["bare"]]["candidates"]) == ("provisional", [])

    for name in ("open", "waiting", "asked", "bare"):
        line = _closing_line(ids[name])
        assert (_status(ids[name]), line["text"], line["tab"]) == ("closed", f"Deck #personal#{rows[ids[name]]['id']} へ移した", "")
    assert _status(ids["closed"]) == "closed" and _closing_line(ids["closed"])["text"] == "done"


def test_a_ticket_held_in_the_company_boundary_goes_to_the_book_of_its_tier(moving):
    _start()
    company = _rows(moving, "company")
    assert set(company) == {moving.ids["company"]} and company[moving.ids["company"]]["assignee"] == "agent_a:tiers/Company"
    assert _status(moving.ids["company"]) == "closed"


def test_the_marker_is_placed_when_no_ticket_is_left_and_a_start_after_it_does_nothing(moving):
    assert not ticket_mover.marker_path().is_file()
    _start()
    marker = json.loads(ticket_mover.marker_path().read_text())
    assert (marker["created"], marker["existed"]) == (5, 0)
    later = make_ticket("ses_client", "Opened after", "Later.")
    _start()
    assert _status(later) == "open" and later not in _rows(moving)


def test_with_the_setting_off_or_missing_nothing_is_done(moving):
    for value in (False, "true", None):
        _set_key(moving, value)
        _start()
        assert _rows(moving) == {} and _rows(moving, "company") == {} and not ticket_mover.marker_path().exists()
    assert {ticket for ticket, row in ticket_index.rows().items() if row.status != "closed"} == {
        moving.ids[name] for name in ("open", "waiting", "asked", "bare", "company")}


def test_a_start_that_stopped_before_closing_a_ticket_goes_on_from_its_row_and_makes_none_twice(moving, monkeypatch):
    real_close = ticket_mover._close

    async def close_fails(ticket, folder, words):
        raise HTTPException(503, detail={"code": "ticket_not_sent", "message": "no"})

    monkeypatch.setattr(ticket_mover, "_close", close_fails)
    _start()
    made = {ticket: row["id"] for ticket, row in _rows(moving).items()}
    assert len(made) == 4 and _status(moving.ids["open"]) == "open" and not ticket_mover.marker_path().exists()

    monkeypatch.setattr(ticket_mover, "_close", real_close)
    _start()
    assert {ticket: row["id"] for ticket, row in _rows(moving).items()} == made
    assert _status(moving.ids["open"]) == "closed" and ticket_mover.marker_path().is_file()
    assert json.loads(ticket_mover.marker_path().read_text())["existed"] == 5


def test_a_ticket_that_cannot_be_moved_stays_open_with_its_code_and_the_next_start_tries_it_again(moving, caplog):
    stray = moving.ids["open"]
    ticket_index.put(stray, ticket_index.get(stray)._replace(holder="elsewhere:ses_far", opener="ses_gone"))
    with caplog.at_level(logging.INFO, logger=ticket_mover.logger.name):
        _start()
    assert _status(stray) == "open" and stray not in _rows(moving) and not ticket_mover.marker_path().exists()
    assert f"left=1 {stray}=no_owner" in caplog.text

    ticket_index.put(stray, ticket_index.get(stray)._replace(holder="ses_client"))
    _start()
    assert _status(stray) == "closed" and stray in _rows(moving) and ticket_mover.marker_path().is_file()


def test_a_row_the_guard_refuses_leaves_its_ticket_open_with_the_code_and_not_the_words(moving, caplog):
    moving.guard.answer(write={"refuse_containing": SECRET_TITLE, "reason": "keeps that out"})
    with caplog.at_level(logging.INFO, logger=ticket_mover.logger.name):
        _start()
    assert _status(moving.ids["open"]) == "open" and moving.ids["open"] not in _rows(moving)
    assert f"{moving.ids['open']}=deck_refused" in caplog.text
    assert "keeps that out" not in caplog.text and SECRET_TITLE not in caplog.text and not ticket_mover.marker_path().exists()


def test_the_log_holds_ids_and_counts_and_no_title(moving, caplog):
    with caplog.at_level(logging.INFO, logger=ticket_mover.logger.name):
        _start()
    assert "ticket move: created=5 existed=0 left=0" in caplog.text
    for title in (SECRET_TITLE, "Shorten the title?", "A company matter", "The title wraps"):
        assert title not in caplog.text


def test_the_move_waits_for_the_task_it_is_given_before_it_reads_the_tickets(moving, monkeypatch):
    order: list[str] = []

    async def relocating() -> None:
        await asyncio.sleep(0.05)
        order.append("relocated")

    async def moving_tickets() -> list:
        order.append("moved")
        return []

    monkeypatch.setattr(ticket_mover, "move_open_tickets", moving_tickets)

    async def start() -> None:
        await ticket_mover.move_on_start(after=asyncio.create_task(relocating()))

    run(start())
    assert order == ["relocated", "moved"]


def test_a_book_with_no_standing_rows_gets_its_tickets_as_tasks_with_no_parent_and_leaves_the_question_open(bare_moving):
    _start()
    ids, rows = bare_moving.ids, _rows(bare_moving)
    assert (rows[ids["open"]]["level"], rows[ids["open"]]["parent_id"]) == ("task", None)
    assert ids["asked"] not in rows and ids["bare"] not in rows
    assert _status(ids["asked"]) != "closed" and _status(ids["open"]) == "closed"


def test_a_standing_project_and_task_that_were_closed_are_not_a_parent_for_a_ticket(moving):
    for tab in ("ses_client", "ses_deck"):
        caller = caller_of(tab)
        database = database_of(read_declarations().find(default_book_name(caller)))
        with database.reading() as connection:
            names = standing_name(caller.tier_id)
            waiting = item_rows.find_by_permanent_key(connection, permanent_names.waiting_task_key(names))
            project = item_rows.find_by_permanent_key(connection, permanent_names.tab_project_key(names))
        for row in (waiting, project):
            item_service.move_state(database, HUMAN, row.id, State.CANCELLED, reason="standing rows are closed")
    _start()
    ids, rows = moving.ids, _rows(moving)
    assert (rows[ids["open"]]["level"], rows[ids["open"]]["parent_id"]) == ("task", None)
    assert ids["asked"] not in rows and _status(ids["asked"]) != "closed"
