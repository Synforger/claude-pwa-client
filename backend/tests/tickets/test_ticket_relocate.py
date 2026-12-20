"""Tickets written outside every boundary before the guard judged the tickets: those that may not stay there move to the
place the guard gives for the tab that opened them, once, when the backend starts."""
from __future__ import annotations

import logging
from pathlib import Path

import pytest

from backend._internal.stop_signal import BackendStopping

from backend.tests.async_run import run
from backend._common import paths
from backend._common.state import sessions_meta
from backend.tests.tickets.samples import make_ticket, ticket_env, writer  # noqa: F401
from backend.tickets import relocate_memory, ticket_checks, ticket_entry, ticket_file, ticket_index, ticket_places, ticket_relocate, ticket_service

SECRET = "a line copied from inside a boundary"


@pytest.fixture(autouse=True)
def _memory_in_tmp(monkeypatch, tmp_path):
    """The remembered judgements are written under the test's own folder, not the machine's data folder."""
    monkeypatch.setattr(paths, "DATA_DIR", tmp_path / "data")


def _boundary(env) -> str:
    (env.root / "company").mkdir(exist_ok=True)
    return str(env.root / "company" / "tickets")


def _unjudged_ticket(text: str = SECRET, *, operator_said: bool = False) -> str:
    """A ticket opened while no judgement of the tickets was configured (= it sits outside every boundary)."""
    ticket = make_ticket("ses_a", "Title", text, origin="operator" if operator_said else "self")
    if operator_said:
        ticket_service.record(ticket, paths.TICKETS_DIR, ticket_entry.make_entry(
            ticket_entry.OPERATOR, writer("ses_a"), "please fix the title", at=ticket_service.now(), typed_in="ses_a"))
    return ticket


def _judge(env, place: str, *, place_answer: dict | None = None, refuse_at: dict | None = None) -> None:
    env.guard.use("place", "write", place=place_answer or {"stdout": place},
                  write={"refuse_at": refuse_at if refuse_at is not None else {str(env.tickets): SECRET}})


def test_a_ticket_that_may_not_stay_outside_moves_to_its_openers_place_with_every_line(ticket_env):
    ticket = _unjudged_ticket()
    before = ticket_file.path_of(ticket_env.tickets, ticket).read_text()
    place = _boundary(ticket_env)
    _judge(ticket_env, place)
    outcomes = run(ticket_relocate.relocate_outside_tickets())
    assert outcomes[ticket] == relocate_memory.MOVED
    assert not ticket_file.path_of(ticket_env.tickets, ticket).exists()
    assert ticket_file.path_of(ticket_env.root / "company" / "tickets", ticket).read_text() == before
    key = ticket_index.get(ticket).place_key
    assert key == ticket_places.key_of(ticket_env.root / "company" / "tickets")
    assert run(ticket_places.folder_for(key)) == ticket_env.root / "company" / "tickets"


def test_the_ticket_is_judged_by_its_lines_as_written_with_the_writers_names(ticket_env):
    ticket = _unjudged_ticket("nothing secret")
    place = _boundary(ticket_env)
    _judge(ticket_env, place, refuse_at={str(ticket_env.tickets): "client work"})   # = the opening tab's name
    assert run(ticket_relocate.relocate_outside_tickets())[ticket] == relocate_memory.MOVED


def test_a_ticket_that_may_stay_outside_stays(ticket_env):
    ticket = _unjudged_ticket("nothing secret")
    _judge(ticket_env, _boundary(ticket_env))
    assert run(ticket_relocate.relocate_outside_tickets()) == {ticket: relocate_memory.FITS}
    assert ticket_file.path_of(ticket_env.tickets, ticket).exists()
    assert ticket_index.get(ticket).place_key == ticket_places.outside_key()


def test_a_ticket_whose_opener_has_no_place_inside_a_boundary_stays_and_is_named(ticket_env, caplog):
    ticket = _unjudged_ticket()
    _judge(ticket_env, str(ticket_env.tickets))
    assert run(ticket_relocate.relocate_outside_tickets())[ticket] == relocate_memory.OUTSIDE_BOUNDARY
    assert ticket_file.path_of(ticket_env.tickets, ticket).exists()
    assert ticket in caplog.text


def test_a_ticket_the_guard_cannot_place_stays(ticket_env):
    ticket = _unjudged_ticket()
    _judge(ticket_env, "", place_answer={"status": 1, "stderr": "two boundaries"})
    assert run(ticket_relocate.relocate_outside_tickets())[ticket] == relocate_memory.PLACE_SPLIT


def test_a_ticket_that_does_not_fit_its_openers_place_either_stays(ticket_env):
    ticket = _unjudged_ticket()
    place = _boundary(ticket_env)
    _judge(ticket_env, place, refuse_at={str(ticket_env.tickets): SECRET, place: SECRET})
    assert run(ticket_relocate.relocate_outside_tickets())[ticket] == relocate_memory.NOT_FIT
    assert ticket_file.path_of(ticket_env.tickets, ticket).exists()


def test_the_place_is_asked_with_the_tab_where_the_operator_typed_the_quoted_words(ticket_env):
    _unjudged_ticket(operator_said=True)
    _judge(ticket_env, _boundary(ticket_env))
    run(ticket_relocate.relocate_outside_tickets())
    assert ticket_env.guard.calls("place")[-1]["flags"] == {"--place-for": "conv-ses_a", "--typed-in": "conv-ses_a"}


def test_nothing_is_judged_or_moved_without_the_place_and_write_judgements(ticket_env):
    ticket = _unjudged_ticket()
    ticket_env.guard.use("write", write={"refuse_at": {str(ticket_env.tickets): SECRET}})
    assert run(ticket_relocate.relocate_outside_tickets()) == {}
    assert ticket_file.path_of(ticket_env.tickets, ticket).exists()


def test_a_ticket_already_inside_a_boundary_is_not_judged(ticket_env):
    place = _boundary(ticket_env)
    ticket = make_ticket("ses_a", "Title", SECRET, folder=Path(place))
    _judge(ticket_env, place)
    assert ticket not in run(ticket_relocate.relocate_outside_tickets())


def test_a_ticket_whose_opener_is_gone_from_the_tab_list_is_skipped_with_a_warning_and_the_next_is_judged(ticket_env, caplog):
    gone = _unjudged_ticket()
    sessions_meta.pop("ses_a")
    later = make_ticket("ses_b", "Title", SECRET)
    place = _boundary(ticket_env)
    _judge(ticket_env, place)
    with caplog.at_level(logging.WARNING, logger=ticket_relocate.logger.name):
        outcomes = run(ticket_relocate.relocate_outside_tickets())
    assert outcomes[gone] == relocate_memory.OPENER_REMOVED
    assert outcomes[later] == relocate_memory.MOVED
    assert ticket_file.path_of(ticket_env.tickets, gone).exists()
    assert [record.levelno for record in caplog.records if gone in record.getMessage()] == [logging.WARNING]
    assert not any(record.exc_info for record in caplog.records)


def test_one_ticket_failing_unexpectedly_is_logged_with_its_traceback_and_the_next_is_judged(ticket_env, monkeypatch, caplog):
    broken = _unjudged_ticket()
    later = make_ticket("ses_b", "Title", SECRET)
    _judge(ticket_env, _boundary(ticket_env))
    original = ticket_checks.decide_place

    async def failing_for_the_first(opener, typed_in=None):
        if opener == "ses_a":
            raise RuntimeError("broken")
        return await original(opener, typed_in)

    monkeypatch.setattr(ticket_checks, "decide_place", failing_for_the_first)
    with caplog.at_level(logging.WARNING, logger=ticket_relocate.logger.name):
        outcomes = run(ticket_relocate.relocate_outside_tickets())
    assert outcomes[broken] == relocate_memory.JUDGE_FAILED
    assert outcomes[later] == relocate_memory.MOVED
    assert any(record.exc_info and broken in record.getMessage() for record in caplog.records)


def test_a_stop_of_the_backend_while_judging_one_ticket_ends_the_judging(ticket_env, monkeypatch):
    _unjudged_ticket()
    _judge(ticket_env, _boundary(ticket_env))

    async def stopping(opener, typed_in=None):
        raise BackendStopping()

    monkeypatch.setattr(ticket_checks, "decide_place", stopping)
    with pytest.raises(BackendStopping):
        run(ticket_relocate.relocate_outside_tickets())


def _relocate_on_start_raising(monkeypatch, caplog, error: Exception) -> list[logging.LogRecord]:
    async def raising() -> dict[str, str]:
        raise error

    monkeypatch.setattr(ticket_relocate, "relocate_outside_tickets", raising)
    with caplog.at_level(logging.INFO, logger=ticket_relocate.logger.name):
        run(ticket_relocate.relocate_on_start())
    return [record for record in caplog.records if record.name == ticket_relocate.logger.name]


def test_a_stop_of_the_backend_in_the_middle_of_the_start_is_logged_as_no_error(monkeypatch, caplog):
    records = _relocate_on_start_raising(monkeypatch, caplog, BackendStopping())
    assert [record.levelno for record in records] == [logging.INFO]
    assert "next start" in records[0].getMessage()


def test_a_failure_of_the_judging_at_the_start_is_logged_as_an_error_and_the_start_goes_on(monkeypatch, caplog):
    records = _relocate_on_start_raising(monkeypatch, caplog, RuntimeError("broken"))
    assert [record.levelno for record in records] == [logging.ERROR]
