"""Reading a ticket, listing them, and the write the move into Deck uses (a line and its row together, two lines at once)."""
from __future__ import annotations

import threading

import pytest
from fastapi import HTTPException

from backend.tests.async_run import run
from backend.tests.tickets.samples import add_line, ask_line, close_line, make_ticket, ticket_env  # noqa: F401
from backend.tickets import ticket_entry, ticket_file, ticket_index, ticket_service
from backend.tickets.ticket_entry import Writer


def _code(coroutine) -> str:
    with pytest.raises(HTTPException) as refused:
        run(coroutine)
    return refused.value.detail["code"]


def test_a_closed_ticket_takes_no_more_lines(ticket_env):
    ticket = make_ticket()
    close_line(ticket, "ses_a")
    before = (ticket_env.tickets / f"{ticket}.jsonl").read_text(encoding="utf-8")
    entry = ticket_entry.make_entry(ticket_entry.ADDED, Writer("ses_b", "notes", ""), "late", at="t")
    with pytest.raises(HTTPException) as refused:
        ticket_service.write_entry(ticket, ticket_env.tickets, entry)
    assert refused.value.detail["code"] == "ticket_closed"
    assert (ticket_env.tickets / f"{ticket}.jsonl").read_text(encoding="utf-8") == before


def test_the_closing_of_a_ticket_is_kept_with_the_tally_the_client_adds(ticket_env):
    ticket = make_ticket()
    close_line(ticket, "ses_a", "All done")
    assert [entry["kind"] for entry in ticket_file.read(ticket_env.tickets, ticket)][-2:] == ["closed", "tally"]
    assert ticket_index.get(ticket).status == "closed"


def test_an_unknown_ticket_is_unknown_to_reading(ticket_env):
    assert _code(ticket_service.show("ses_b", "home-261119-09")) == "ticket_unknown"


def test_showing_gives_the_state_the_holder_and_every_line_by_time(ticket_env):
    ticket = make_ticket()
    add_line(ticket, "ses_b", "step 1")
    ask_line(ticket, "ses_a", "plug it in", kind="mac", due="2099-12-31")
    shown = run(ticket_service.show("ses_c", ticket))
    assert (shown["status"], shown["wants"], shown["holder"], shown["opener"], shown["place_outside"]) == (
        "waiting-operator", "mac", "ses_a", "ses_a", True)
    assert [entry["kind"] for entry in shown["entries"]] == ["opened", "added", "asked"]
    assert "answer_waiting" not in shown


def test_listing_gives_each_ticket_with_the_title_read_from_its_place_newest_first(ticket_env):
    first = make_ticket()
    second = make_ticket("ses_b", "Second title", "x")
    listed = run(ticket_service.list_tickets())["tickets"]
    assert [(row["id"], row["title"], row["opener"], row["status"]) for row in listed] == [
        (second, "Second title", "ses_b", "open"), (first, "Title", "ses_a", "open")]


def test_listing_gives_the_first_paragraph_of_the_last_line_a_tab_added_as_the_next_step(ticket_env):
    ticket = make_ticket()
    assert run(ticket_service.list_tickets())["tickets"][0]["next"] == "Request"   # the opening line, until the tab writes another
    add_line(ticket, "ses_a", "Waiting for the sample deck\n\nthe second paragraph is not shown", waiting=True)
    ticket_service.write_entry(ticket, ticket_env.tickets, ticket_entry.make_entry(
        ticket_entry.ADDED, ticket_entry.CLIENT_WRITER, "written by the client", at="9999"))
    [listed] = run(ticket_service.list_tickets())["tickets"]
    assert listed["next"] == "Waiting for the sample deck"   # neither the client's line nor the second paragraph


def test_listing_names_nothing_of_a_delivery_since_none_is_made(ticket_env):
    make_ticket()
    [listed] = run(ticket_service.list_tickets())["tickets"]
    assert not {"answer_pending", "answer_waiting", "last_delivery", "attention"} & set(listed)


def test_listing_gives_an_empty_next_step_for_a_ticket_whose_place_is_not_known(ticket_env):
    ticket_index.put("home-261119-08", ticket_index.IndexRow("0123456789abcdef", "ses_a", "ses_a", "open", None))
    assert [row["next"] for row in run(ticket_service.list_tickets())["tickets"]] == [""]


def test_a_ticket_whose_place_is_not_known_is_listed_without_a_title(ticket_env):
    ticket_index.put("home-261119-07", ticket_index.IndexRow("0123456789abcdef", "ses_a", "ses_a", "open", None))
    listed = run(ticket_service.list_tickets())["tickets"]
    assert [(row["id"], row["title"]) for row in listed] == [("home-261119-07", None)]


def test_lines_added_at_the_same_time_do_not_wipe_each_other_out(ticket_env):
    ticket = make_ticket()
    writer = Writer("ses_b", "notes", "")

    def add_many(worker: int) -> None:
        for number in range(25):
            entry = ticket_entry.make_entry(ticket_entry.ADDED, writer, f"worker {worker} line {number}", at=f"t{worker}-{number}")
            ticket_service.write_entry(ticket, ticket_env.tickets, entry)

    threads = [threading.Thread(target=add_many, args=(worker,)) for worker in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    texts = [entry["text"] for entry in ticket_file.read(ticket_env.tickets, ticket) if entry["kind"] == "added"]
    assert sorted(texts) == sorted(f"worker {w} line {n}" for w in range(8) for n in range(25))
