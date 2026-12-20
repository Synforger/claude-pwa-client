"""The start's move of the tickets kept outside every boundary remembers what it judged: a ticket whose answer cannot change is
not judged again at the next start, a ticket whose keys changed is, and a remembered file that cannot be used never stops a
judgement."""
from __future__ import annotations

import asyncio
import json
import logging
from pathlib import Path
from types import SimpleNamespace

import pytest

from backend._common import paths
from backend._common.state import sessions_meta
from backend._internal.stop_signal import BackendStopping
from backend.tests.async_run import run
from backend.tests.tickets.samples import make_ticket, ticket_env, write_config, writer  # noqa: F401
from backend.tests.tickets.test_ticket_relocate import SECRET, _boundary, _judge, _unjudged_ticket
from backend.tickets import relocate_memory, ticket_checks, ticket_entry, ticket_file, ticket_index, ticket_places, ticket_relocate, ticket_service

DAY_SECONDS = 24 * 60 * 60
OUTSIDE_STAYS = relocate_memory.OUTSIDE_BOUNDARY


@pytest.fixture(autouse=True)
def _memory_in_tmp(monkeypatch, tmp_path):
    """The remembered judgements are written under the test's own folder, not the machine's data folder."""
    monkeypatch.setattr(paths, "DATA_DIR", tmp_path / "data")


@pytest.fixture
def clock(monkeypatch):
    """The time the judging reads, as a one-item list the test moves."""
    now = [1_800_000_000.0]
    monkeypatch.setattr(ticket_relocate, "time", SimpleNamespace(time=lambda: now[0]))
    return now


def _relocate() -> dict[str, str]:
    return run(ticket_relocate.relocate_outside_tickets())


def _rows() -> dict[str, dict]:
    path = relocate_memory.memory_path()
    return json.loads(path.read_text()) if path.exists() else {}


def _write_calls(env) -> int:
    return len(env.guard.calls("write"))


def _remembered_stay(env, opener: str = "ses_a") -> str:
    """A ticket whose judgement ended in `outside_boundary` (= its opener's place is the place outside), and is remembered."""
    ticket = make_ticket(opener, "Title", SECRET)
    _judge(env, str(env.tickets))
    assert _relocate()[ticket] == OUTSIDE_STAYS
    return ticket


def _records(caplog, level: int) -> list[str]:
    return [record.getMessage() for record in caplog.records if record.levelno == level and record.name == ticket_relocate.logger.name]


# --- the codes a judgement ends in, and which are remembered ---


def _fits(env, monkeypatch) -> str:
    ticket = _unjudged_ticket("nothing secret")
    _judge(env, _boundary(env))
    return ticket


def _moved(env, monkeypatch) -> str:
    ticket = _unjudged_ticket()
    _judge(env, _boundary(env))
    return ticket


def _opener_removed(env, monkeypatch) -> str:
    ticket = _unjudged_ticket()
    sessions_meta.pop("ses_a")
    _judge(env, _boundary(env))
    return ticket


def _outside_boundary(env, monkeypatch) -> str:
    ticket = _unjudged_ticket()
    _judge(env, str(env.tickets))
    return ticket


def _place_split(env, monkeypatch) -> str:
    ticket = _unjudged_ticket()
    _judge(env, "", place_answer={"status": 1, "stderr": "two boundaries"})
    return ticket


def _not_fit(env, monkeypatch) -> str:
    ticket = _unjudged_ticket()
    place = _boundary(env)
    _judge(env, place, refuse_at={str(env.tickets): SECRET, place: SECRET})
    return ticket


def _write_judgement_did_not_run(env, monkeypatch) -> str:
    ticket = _unjudged_ticket()
    env.guard.use("place", "write", place={"stdout": _boundary(env)}, write={"status": 2})
    return ticket


def _place_judgement_did_not_run(env, monkeypatch) -> str:
    ticket = _unjudged_ticket()
    _judge(env, "", place_answer={"status": 2, "stderr": "the guard failed"})
    return ticket


def _write_judgement_of_the_place_did_not_run(env, monkeypatch) -> str:
    """The place outside answers, the opener's place does not: an answer that is not there is no answer of `not_fit`."""
    ticket = _unjudged_ticket()
    place = _boundary(env)
    _judge(env, place)
    real = ticket_relocate._fits

    async def only_outside(folder, text, typed_in_tab=None):
        return await real(folder, text, typed_in_tab) if folder == env.tickets else None

    monkeypatch.setattr(ticket_relocate, "_fits", only_outside)
    return ticket


def _no_file(env, monkeypatch) -> str:
    ticket = _unjudged_ticket()
    ticket_file.path_of(env.tickets, ticket).unlink()
    _judge(env, _boundary(env))
    return ticket


def _changed_meanwhile(env, monkeypatch) -> str:
    ticket = _unjudged_ticket()
    _judge(env, _boundary(env))
    monkeypatch.setattr(ticket_relocate, "_move", lambda *words: False)
    return ticket


CODES = [
    pytest.param(_fits, relocate_memory.FITS, False, id="fits"),
    pytest.param(_moved, relocate_memory.MOVED, False, id="moved"),
    pytest.param(_opener_removed, relocate_memory.OPENER_REMOVED, True, id="opener_removed"),
    pytest.param(_outside_boundary, relocate_memory.OUTSIDE_BOUNDARY, True, id="outside_boundary"),
    pytest.param(_place_split, relocate_memory.PLACE_SPLIT, True, id="place_split"),
    pytest.param(_not_fit, relocate_memory.NOT_FIT, True, id="not_fit"),
    pytest.param(_write_judgement_did_not_run, relocate_memory.JUDGE_FAILED, False, id="judge_failed_write"),
    pytest.param(_place_judgement_did_not_run, relocate_memory.JUDGE_FAILED, False, id="judge_failed_place"),
    pytest.param(_write_judgement_of_the_place_did_not_run, relocate_memory.JUDGE_FAILED, False, id="judge_failed_in_place"),
    pytest.param(_no_file, relocate_memory.NO_FILE, False, id="no_file"),
    pytest.param(_changed_meanwhile, relocate_memory.CHANGED_MEANWHILE, False, id="changed_meanwhile"),
]


@pytest.mark.parametrize(("setup", "code", "is_remembered"), CODES)
def test_each_code_a_judgement_ends_in_is_remembered_only_when_nothing_but_a_person_can_change_it(
        ticket_env, monkeypatch, setup, code, is_remembered):
    ticket = setup(ticket_env, monkeypatch)
    assert _relocate() == {ticket: code}
    assert (ticket in _rows()) is is_remembered
    if is_remembered:
        assert _rows()[ticket]["code"] == code


def test_the_judge_failed_codes_are_told_from_not_fit_by_the_answer_being_none(ticket_env, monkeypatch):
    """A write judgement that gave no answer (`None`) is `judge_failed`; only a refusal (`False`) is `not_fit`."""
    ticket = _write_judgement_of_the_place_did_not_run(ticket_env, monkeypatch)
    assert _relocate() == {ticket: relocate_memory.JUDGE_FAILED}


# --- what a row holds, and when it answers for the ticket ---


def test_a_remembered_row_holds_the_code_and_the_keys_it_was_judged_under(ticket_env, clock):
    ticket = _remembered_stay(ticket_env)
    row = _rows()[ticket]
    raw = ticket_file.path_of(ticket_env.tickets, ticket).read_text()
    assert row["code"] == OUTSIDE_STAYS
    assert row["sha"] == relocate_memory.sha_of(raw)
    assert row["opener_listed"] is True
    assert row["opener_folder"] == str(relocate_memory.tier_folder("ses_a"))
    assert row["at"] == clock[0]
    assert set(row) == {"code", "sha", "rule", "opener_listed", "opener_folder", "at"}


def test_a_remembered_ticket_with_every_key_the_same_is_not_judged_again(ticket_env):
    ticket = _remembered_stay(ticket_env)
    before = _write_calls(ticket_env)
    assert _relocate() == {}
    assert _write_calls(ticket_env) == before
    assert ticket in _rows()


def test_a_ticket_whose_file_changed_is_judged_again(ticket_env):
    ticket = _remembered_stay(ticket_env)
    old_sha = _rows()[ticket]["sha"]
    ticket_file.append(ticket_env.tickets, ticket, ticket_entry.make_entry(
        ticket_entry.ADDED, writer("ses_a"), "a line added since", at=ticket_service.now()))
    assert _relocate() == {ticket: OUTSIDE_STAYS}
    assert _rows()[ticket]["sha"] != old_sha


def test_a_ticket_is_judged_again_when_the_places_a_ticket_may_be_kept_in_changed(ticket_env):
    ticket = _remembered_stay(ticket_env)
    old_rule = _rows()[ticket]["rule"]
    ticket_env.guard.use("place", "write", "places", places={"stdout": _boundary(ticket_env)})
    assert _relocate() == {ticket: OUTSIDE_STAYS}
    assert _rows()[ticket]["rule"] != old_rule


def test_a_ticket_is_judged_again_when_a_judgement_command_changed(ticket_env, monkeypatch):
    ticket = _remembered_stay(ticket_env)
    keys = ticket_env.guard.keys
    keys["ticket_write_check"] = [*keys["ticket_write_check"], "--stricter"]
    write_config(monkeypatch, ticket_env.root, **ticket_env.guard.base, **keys)
    assert _relocate() == {ticket: OUTSIDE_STAYS}


def test_the_fingerprint_of_the_rules_does_not_depend_on_the_order_of_the_places():
    places = [Path("/a/tickets"), Path("/b/tickets")]
    assert relocate_memory.rule_of(["p"], ["w"], places) == relocate_memory.rule_of(["p"], ["w"], places[::-1])
    assert relocate_memory.rule_of(["p"], ["w"], places) != relocate_memory.rule_of(["p"], ["w2"], places)
    assert relocate_memory.rule_of(["p"], ["w"], places) != relocate_memory.rule_of(["p"], ["w"], places[:1])


def test_a_ticket_whose_opener_came_back_to_the_tab_list_is_judged_again(ticket_env):
    ticket = make_ticket("ses_a", "Title", SECRET)
    tab = sessions_meta.pop("ses_a")
    _judge(ticket_env, str(ticket_env.tickets))
    assert _relocate() == {ticket: relocate_memory.OPENER_REMOVED}
    assert _relocate() == {}
    sessions_meta["ses_a"] = tab
    assert _relocate() == {ticket: OUTSIDE_STAYS}


def test_a_ticket_whose_opener_was_removed_from_the_tab_list_is_judged_again(ticket_env):
    ticket = _remembered_stay(ticket_env)
    sessions_meta.pop("ses_a")
    assert _relocate() == {ticket: relocate_memory.OPENER_REMOVED}


def test_a_ticket_whose_opener_works_in_another_tier_folder_is_judged_again(ticket_env, monkeypatch):
    ticket = _remembered_stay(ticket_env)
    monkeypatch.setattr(relocate_memory, "tier_folder", lambda tab: Path("/another/tier"))
    assert _relocate() == {ticket: OUTSIDE_STAYS}
    assert _rows()[ticket]["opener_folder"] == "/another/tier"


def test_a_judgement_holds_for_seven_days_and_not_longer(ticket_env, clock, caplog):
    ticket = _remembered_stay(ticket_env)
    clock[0] += relocate_memory.REMEMBER_SECONDS
    assert _relocate() == {}
    clock[0] += 1
    caplog.clear()
    with caplog.at_level(logging.INFO, logger=ticket_relocate.logger.name):
        assert _relocate() == {ticket: OUTSIDE_STAYS}
    assert _rows()[ticket]["at"] == clock[0]
    assert _records(caplog, logging.WARNING) == []
    assert any(ticket in line and "stays" in line for line in _records(caplog, logging.INFO))


def test_a_result_that_is_not_remembered_removes_the_row_an_earlier_judgement_left(ticket_env):
    ticket = _remembered_stay(ticket_env)
    ticket_env.guard.use("place", "write", "places", write={"refuse_at": {}}, places={"stdout": _boundary(ticket_env)})
    assert _relocate() == {ticket: relocate_memory.FITS}
    assert ticket not in _rows()


# --- a remembered file that cannot be used ---


def test_a_remembered_file_that_is_not_there_is_said_in_one_line_and_every_ticket_is_judged(ticket_env, caplog):
    ticket = _remembered_stay(ticket_env)
    relocate_memory.memory_path().unlink()
    caplog.clear()
    with caplog.at_level(logging.INFO, logger=ticket_relocate.logger.name):
        assert _relocate() == {ticket: OUTSIDE_STAYS}
    assert len([line for line in _records(caplog, logging.INFO) if "remembered" in line]) == 1


@pytest.mark.parametrize("text", ["not json {", "[]", '"a string"', ""], ids=["garbage", "list", "string", "empty"])
def test_a_remembered_file_that_is_broken_is_said_in_one_line_and_every_ticket_is_judged(ticket_env, caplog, text):
    first, second = _remembered_stay(ticket_env), _remembered_stay(ticket_env, "ses_b")
    relocate_memory.memory_path().write_text(text)
    caplog.clear()
    with caplog.at_level(logging.INFO, logger=ticket_relocate.logger.name):
        assert _relocate() == {first: OUTSIDE_STAYS, second: OUTSIDE_STAYS}
    assert len([line for line in _records(caplog, logging.INFO) if "not readable" in line]) == 1
    assert set(_rows()) == {first, second}


CORRUPTIONS = [
    pytest.param(lambda row: {key: value for key, value in row.items() if key != "sha"}, id="a field is missing"),
    pytest.param(lambda row: {**row, "opener_listed": "yes"}, id="a field has another type"),
    pytest.param(lambda row: {**row, "at": "yesterday"}, id="the time is not a number"),
    pytest.param(lambda row: {**row, "at": 10 ** 12}, id="the time is in the future"),
    pytest.param(lambda row: {**row, "code": "fits"}, id="the code is not remembered"),
    pytest.param(lambda row: "not a row", id="the row is not an object"),
]


@pytest.mark.parametrize("corrupt", CORRUPTIONS)
def test_a_row_that_is_not_valid_is_judged_again_and_the_other_rows_still_hold(ticket_env, caplog, corrupt):
    bad, good = _remembered_stay(ticket_env), _remembered_stay(ticket_env, "ses_b")
    rows = _rows()
    rows[bad] = corrupt(rows[bad])
    relocate_memory.memory_path().write_text(json.dumps(rows))
    caplog.clear()
    with caplog.at_level(logging.INFO, logger=ticket_relocate.logger.name):
        assert _relocate() == {bad: OUTSIDE_STAYS}
    assert [line for line in _records(caplog, logging.INFO) if "not valid" in line] == \
        [f"ticket relocate: the remembered judgement of {bad} is not valid; it is judged again"]
    assert good in _rows() and _rows()[bad]["code"] == OUTSIDE_STAYS


# --- which rows are dropped ---


def test_the_row_of_a_ticket_that_left_the_tickets_outside_every_boundary_is_removed(ticket_env):
    left, stays = _remembered_stay(ticket_env), _remembered_stay(ticket_env, "ses_b")
    row = ticket_index.get(left)
    ticket_index.put(left, row._replace(place_key=ticket_places.remember(Path(_boundary(ticket_env)))))
    assert _relocate() == {}
    assert set(_rows()) == {stays}


def test_the_rows_stay_when_no_ticket_is_kept_outside_every_boundary(ticket_env):
    left = _remembered_stay(ticket_env)
    row = ticket_index.get(left)
    ticket_index.put(left, row._replace(place_key=ticket_places.remember(Path(_boundary(ticket_env)))))
    assert _relocate() == {}
    assert set(_rows()) == {left}


def test_the_rows_stay_when_the_judgement_commands_are_not_configured(ticket_env):
    ticket = _remembered_stay(ticket_env)
    ticket_env.guard.use("write", write={"refuse_at": {str(ticket_env.tickets): SECRET}})
    assert _relocate() == {}
    assert set(_rows()) == {ticket}


# --- the start of the backend ---


def test_a_second_start_judges_only_the_ticket_that_is_judged_every_time_and_says_nothing_to_warn_about(ticket_env, caplog):
    fits = _unjudged_ticket("nothing secret")
    stays = _unjudged_ticket()
    removed = make_ticket("ses_b", "Title", SECRET)
    sessions_meta.pop("ses_b")
    _judge(ticket_env, str(ticket_env.tickets))
    with caplog.at_level(logging.INFO, logger=ticket_relocate.logger.name):
        assert _relocate() == {fits: relocate_memory.FITS, stays: OUTSIDE_STAYS, removed: relocate_memory.OPENER_REMOVED}
        assert len(_records(caplog, logging.WARNING)) == 2
        caplog.clear()
        calls_before = _write_calls(ticket_env)
        assert _relocate() == {fits: relocate_memory.FITS}
    assert _write_calls(ticket_env) - calls_before == 1
    assert _records(caplog, logging.WARNING) == []
    assert _records(caplog, logging.INFO) == [
        "ticket relocate: 2 kept from earlier judgements (opener_removed 1, outside_boundary 1); 1 judged"]


def test_a_judgement_that_did_not_run_is_not_remembered_and_the_next_start_judges_the_ticket_again(ticket_env, caplog):
    ticket = _write_judgement_did_not_run(ticket_env, None)
    with caplog.at_level(logging.INFO, logger=ticket_relocate.logger.name):
        assert _relocate() == {ticket: relocate_memory.JUDGE_FAILED}
    assert _rows() == {}
    assert len(_records(caplog, logging.WARNING)) == 1
    _judge(ticket_env, str(ticket_env.tickets))
    assert _relocate() == {ticket: OUTSIDE_STAYS}
    assert ticket in _rows()


def test_a_stay_is_a_warning_the_first_time_and_again_only_when_its_code_changed(ticket_env, caplog):
    ticket = _remembered_stay(ticket_env)
    with caplog.at_level(logging.INFO, logger=ticket_relocate.logger.name):
        sessions_meta.pop("ses_a")
        caplog.clear()
        _relocate()
        assert [line for line in _records(caplog, logging.WARNING) if ticket in line]


def test_the_tickets_are_judged_a_few_at_a_time(ticket_env, monkeypatch):
    _judge(ticket_env, _boundary(ticket_env))
    tickets = [_unjudged_ticket() for _ in range(3 * ticket_checks.READ_PARALLEL)]
    running, peak = 0, 0

    async def judging(ticket, opener, raw):
        nonlocal running, peak
        running += 1
        peak = max(peak, running)
        await asyncio.sleep(0.01)
        running -= 1
        return ticket_relocate.Outcome(relocate_memory.FITS)

    monkeypatch.setattr(ticket_relocate, "_relocate_one", judging)
    assert set(_relocate()) == set(tickets)
    assert peak == ticket_checks.READ_PARALLEL


def test_a_stop_of_the_backend_keeps_what_was_judged_before_it(ticket_env, monkeypatch):
    _judge(ticket_env, _boundary(ticket_env))
    tickets = [_unjudged_ticket() for _ in range(3)]
    calls = 0

    async def judging(ticket, opener, raw):
        nonlocal calls
        calls += 1
        if calls == 3:
            raise BackendStopping()
        return ticket_relocate.Outcome(relocate_memory.OUTSIDE_BOUNDARY)

    monkeypatch.setattr(ticket_relocate, "_relocate_one", judging)
    with pytest.raises(BackendStopping):
        _relocate()
    assert len(_rows()) == 2 and set(_rows()) < set(tickets)
