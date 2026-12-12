"""The guard's commands as the tickets use them: 0, 1, 2 and no key, for the place and the read of a ticket that is read."""
from __future__ import annotations

import json
import sys

import pytest
from fastapi import HTTPException

from backend._common import paths
from backend.tests.async_run import run
from backend.tests.tickets.samples import add_line, make_ticket, ticket_env  # noqa: F401
from backend.terminal.tab_memo import tier_folder
from backend.tickets import ticket_checks, ticket_entry, ticket_index, ticket_service


def _code(coroutine) -> str:
    with pytest.raises(HTTPException) as refused:
        run(coroutine)
    return refused.value.detail["code"]


def _boundary(env, name="company") -> str:
    """A boundary's `tickets/` folder whose parent is there, as the guard names it."""
    (env.root / name).mkdir(exist_ok=True)
    return str(env.root / name / "tickets")


def _open(tab="ses_a") -> str:
    return make_ticket(tab, "Title", "Request")


# --- where a ticket is kept -------------------------------------------------------------------------------------------


def test_without_the_place_command_the_place_is_the_one_outside_every_boundary(ticket_env):
    assert run(ticket_checks.decide_place("ses_a")) == paths.TICKETS_DIR


def test_the_folder_the_guard_prints_is_the_place_as_it_is_with_nothing_added(ticket_env):
    folder = _boundary(ticket_env)
    ticket_env.guard.use("place", place={"stdout": folder})
    assert run(ticket_checks.decide_place("ses_a")) == ticket_env.root / "company" / "tickets"


def test_the_guard_is_told_the_tabs_session_and_the_flag_for_the_operators_session_only_when_there_is_one(ticket_env):
    ticket_env.guard.use("place", place={"stdout": str(ticket_env.tickets)})
    run(ticket_checks.decide_place("ses_a"))
    run(ticket_checks.decide_place("ses_a", "ses_a"))
    flags = [call["flags"] for call in ticket_env.guard.calls("place")]
    assert flags == [{"--place-for": "conv-ses_a"}, {"--place-for": "conv-ses_a", "--typed-in": "conv-ses_a"}]


def test_a_place_that_does_not_fit_one_folder_is_said_to_cross_the_boundary(ticket_env):
    ticket_env.guard.use("place", place={"status": 1, "stderr": "two boundaries"})
    assert _code(ticket_checks.decide_place("ses_a")) == "ticket_place_split"


@pytest.mark.parametrize("answer", [{"status": 2}, {"status": 5}, {"status": 0, "stdout": ""},
                                    {"status": 0, "stdout": "relative/folder"}])
def test_any_other_answer_is_an_unknown_place(ticket_env, answer):
    ticket_env.guard.use("place", place=answer)
    assert _code(ticket_checks.decide_place("ses_a")) == "ticket_place_unknown"


def test_the_place_command_that_cannot_run_is_an_unknown_place(ticket_env):
    from backend.tests.tickets.samples import write_config  # noqa: PLC0415
    write_config(ticket_env.guard._monkeypatch, ticket_env.root, ticket_place_check=["/no/such/program"])
    assert _code(ticket_checks.decide_place("ses_a")) == "ticket_place_unknown"


#: A word the fake guard takes for the name of another boundary (= a sample, never a real name)
OTHER_BOUNDARY_NAME = "OTHER-BOUNDARY-NAME"


# --- what is read -------------------------------------------------------------------------------------------------------


def test_a_line_the_reader_may_not_read_is_replaced_and_the_others_are_shown(ticket_env):
    ticket = _open()
    add_line(ticket, "ses_b", "a line from another boundary")
    add_line(ticket, "ses_b", "a plain line")
    ticket_env.guard.use("read", read={"refuse_containing": "another boundary"})
    shown = run(ticket_service.show("ses_c", ticket))["entries"]
    assert [entry.get("text") for entry in shown] == ["Request", ticket_entry.HIDDEN_TEXT, "a plain line"]
    assert shown[1] == {"kind": "added", "at": shown[1]["at"], "hidden": True, "text": ticket_entry.HIDDEN_TEXT}
    assert all(call["flags"]["--to"] == "conv-ses_c" for call in ticket_env.guard.calls("read"))


def test_the_title_is_judged_as_part_of_the_first_line(ticket_env):
    ticket = make_ticket("ses_a", "A title with SECRET", "plain body")
    ticket_env.guard.use("read", read={"refuse_containing": "SECRET"})
    shown = run(ticket_service.show("ses_c", ticket))["entries"]
    assert shown == [{"kind": "opened", "at": shown[0]["at"], "hidden": True, "text": ticket_entry.HIDDEN_TEXT}]


@pytest.mark.parametrize("status", [1, 2, 7])
def test_a_read_check_that_does_not_say_yes_shows_nothing_of_the_line(ticket_env, status):
    ticket = _open()
    ticket_env.guard.use("read", read={"status": status})
    assert run(ticket_service.show("ses_c", ticket))["entries"][0].get("hidden") is True


def test_without_the_read_key_every_line_is_shown(ticket_env):
    ticket = _open()
    assert run(ticket_service.show("ses_c", ticket))["entries"][0]["text"] == "Request"


def test_a_writer_the_reader_may_not_know_is_not_named_while_its_line_is_shown(ticket_env):
    ticket = _open()
    add_line(ticket, "ses_b", "a plain line")
    add_line(ticket, "ses_b", "one more")
    ticket_env.guard.use("read", read={"refuse_containing": "notes"})
    shown = run(ticket_service.show("ses_c", ticket))["entries"]
    assert [entry["text"] for entry in shown] == ["Request", "a plain line", "one more"]
    assert [(entry["tab"], entry["tab_title"]) for entry in shown] == [
        ("ses_a", "client work"), ("ses_b", "別の境界のタブ"), ("ses_b", "別の境界のタブ")]
    assert [bool(entry["tier"]) for entry in shown] == [True, False, False]
    assert [call["text"].split("\n")[0] for call in ticket_env.guard.calls("read")].count("notes") == 1


def test_a_writers_tier_alone_hides_the_writer(ticket_env):
    ticket = _open()
    ticket_env.guard.use("read", read={"refuse_containing": "tiers/AP"})
    first = run(ticket_service.show("ses_c", ticket))["entries"][0]
    assert (first["tab_title"], first["tier"], first["text"]) == ("別の境界のタブ", "", "Request")


# A tab that has read a boundary named by the sample below works in a tier whose name and path carry it. The tickets the tab
# opens are kept outside every boundary, so a reader that has not read that boundary must not be given the name or the path.
SAMPLE_TIER = f"tiers/{OTHER_BOUNDARY_NAME}/tiers/sample-tier"
SAMPLE_TAB_NAME = f"{OTHER_BOUNDARY_NAME}-tab"


def _tab_of_another_boundary() -> None:
    from backend._common.state import sessions_meta  # noqa: PLC0415
    sessions_meta["ses_a"].title = SAMPLE_TAB_NAME
    sessions_meta["ses_a"].tier = SAMPLE_TIER


def test_show_gives_a_reader_that_has_not_read_the_boundary_neither_the_name_nor_the_path_of_the_tier_in_any_line(ticket_env):
    _tab_of_another_boundary()
    ticket = _open()
    add_line(ticket, "ses_a", "a plain line")
    ticket_env.guard.use("read", read={"refuse_containing": OTHER_BOUNDARY_NAME})
    answer = run(ticket_service.show("ses_c", ticket))
    assert [(entry["kind"], entry["tab_title"], entry["tier"], entry["text"]) for entry in answer["entries"]] == [
        ("opened", "別の境界のタブ", "", "Request"), ("added", "別の境界のタブ", "", "a plain line")]
    assert OTHER_BOUNDARY_NAME not in json.dumps(answer, ensure_ascii=False)


def test_show_gives_a_reader_that_has_read_the_boundary_the_name_and_the_path(ticket_env):
    _tab_of_another_boundary()
    ticket = _open()
    ticket_env.guard.use("read")
    first = run(ticket_service.show("ses_c", ticket))["entries"][0]
    assert (first["tab_title"], first["tier"]) == (SAMPLE_TAB_NAME, SAMPLE_TIER)


def test_the_list_of_what_a_tab_holds_carries_no_name_or_path_of_a_tier(ticket_env):
    from backend.tickets import ticket_held  # noqa: PLC0415
    _tab_of_another_boundary()
    ticket = _open()
    add_line(ticket, "ses_a", "a plain line")
    ticket_index.put(ticket, ticket_index.get(ticket)._replace(holder="ses_c"))
    ticket_env.guard.use("read", read={"refuse_containing": OTHER_BOUNDARY_NAME})
    answer = run(ticket_held.held_by("ses_c", None))
    assert [item["id"] for item in answer["tickets"]] == [ticket]
    assert OTHER_BOUNDARY_NAME not in json.dumps(answer, ensure_ascii=False)


def test_reading_a_ticket_logs_how_many_lines_and_writers_were_judged_and_how_long_it_took(ticket_env, caplog):
    ticket = _open()
    add_line(ticket, "ses_b", "a line from another boundary")
    ticket_env.guard.use("read", read={"refuse_containing": "another boundary"})
    with caplog.at_level("INFO", logger="backend.tickets.ticket_checks"):
        run(ticket_service.show("ses_c", ticket))
    lines = [record.getMessage() for record in caplog.records if record.getMessage().startswith("ticket read check:")]
    assert any(line.startswith("ticket read check: kind=lines session=conv-ses_c judged=2 hidden=1 slowest_s=")
               for line in lines)
    assert any(line.startswith("ticket read check: kind=writers session=conv-ses_c judged=") for line in lines)
    assert all("total_s=" in line for line in lines)


def test_the_listing_judges_no_line(ticket_env):
    _open()
    ticket_env.guard.use("read", read={"status": 1})
    assert run(ticket_service.list_tickets())["tickets"][0]["title"] == "Title"
    assert ticket_env.guard.calls() == []


# --- a judgement left out on a machine whose messages the guard judges ------------------------------------------------


def _guarded_without(env, *modes: str) -> None:
    """The guard judges the messages, and of the tickets' judgements only `modes`."""
    env.guard.base = {**env.guard.base, "agent_message_check": ["peers.py", "--to", "{session}"]}
    env.guard.use(*modes, place={"stdout": str(env.tickets)})


def test_a_ticket_is_not_shown_unjudged_where_the_guard_judges_the_messages(ticket_env):
    ticket = _open()
    _guarded_without(ticket_env, "place", "places", "write")
    assert _code(ticket_service.show("ses_a", ticket)) == "ticket_check_missing"


def test_the_place_command_may_name_the_folder_of_the_opening_tabs_tier(ticket_env):
    from backend.tests.tickets.samples import COMMANDS, FAKE_GUARD, write_config  # noqa: PLC0415
    ticket_env.guard.answer(place={"stdout": str(ticket_env.tickets)})
    command = [sys.executable, str(FAKE_GUARD), "place", str(ticket_env.guard.rules_file), *COMMANDS["place"],
               "--folder", "{folder}"]
    write_config(ticket_env.guard._monkeypatch, ticket_env.root, ticket_place_check=command)
    run(ticket_checks.decide_place("ses_a"))
    assert ticket_env.guard.calls("place")[-1]["flags"]["--folder"] == str(tier_folder("ses_a"))
