"""A stop of the backend ends the waits of the ticket doors (`tickets/ticket_stop.py`): uvicorn gives the responses 3 seconds,
and a door that waits for the guard's command or for the other machine used to be cut at that time, with a traceback in the log
and a bare 500 for `tabs`. A door that reads now answers that nothing was changed (`ticket_backend_stopping`)."""
from __future__ import annotations

import asyncio
import time

import httpx2
import pytest
from fastapi import FastAPI

from backend._internal import stop_signal
from backend._internal.stop_signal import BackendStopping
from backend.peers import peer_call
from backend.routes import tickets as ticket_routes
from backend.tests.async_run import run
from backend.tests.tickets.samples import outside_ticket, relay_env  # noqa: F401
from backend.tests.tickets.samples import ticket_env  # noqa: F401
from backend.tickets import ticket_checks, ticket_entry

#: How long a guard command or a call to the other machine takes when nothing ends it: much longer than a stop needs
RUNS_ON_SEC = 2.5
#: The stop comes this long after the wait began; the whole request must end within `ENDS_WITHIN_SEC` of it
STOP_AFTER_SEC = 0.05
ENDS_WITHIN_SEC = 1.0
REMOTE = "home-261119-07"       # kept on `home`; this machine is `company`
STOPPING = "backend_stopping"
READ = (503, "ticket_backend_stopping")


@pytest.fixture(autouse=True)
def running(monkeypatch):
    """The backend runs when a test begins, and again for the tests after it."""
    monkeypatch.setattr(stop_signal, "_stopping", False)


async def _door(method: str, path: str, *, stop: bool = True, **fields) -> tuple[tuple[int, str], dict, float]:
    """Call a door of the tickets and, when `stop`, ask the backend to stop shortly after. → ((status, code), the detail, the
    seconds the call took)."""
    app = FastAPI()
    app.include_router(ticket_routes.router)
    if stop:
        asyncio.get_running_loop().call_later(STOP_AFTER_SEC, stop_signal.end_work)
    began = time.monotonic()
    async with httpx2.AsyncClient(transport=httpx2.ASGITransport(app=app), base_url="http://test") as client:
        response = await client.request(method, path, **({"params": fields} if method == "GET" else {"data": fields}))
    detail = response.json().get("detail", {})
    return (response.status_code, detail.get("code")), detail, time.monotonic() - began


def _ends_within_the_grace(took: float) -> None:
    assert took < ENDS_WITHIN_SEC, "the door went on to the end of its wait"


@pytest.fixture
def slow_peer(relay_env, monkeypatch):
    """This machine is `company` and the other machine, `home`, keeps `REMOTE`; every call to it takes `RUNS_ON_SEC`."""
    relay_env.configure("company", "home")

    def slow(url, payload, timeout):
        time.sleep(RUNS_ON_SEC)
        return 200, {"ok": True, "id": REMOTE, "status": "open"}

    monkeypatch.setattr(peer_call, "_call_peer", slow)
    return relay_env


def _line() -> dict:
    return ticket_entry.make_entry(ticket_entry.ADDED, ticket_entry.CLIENT_WRITER, "a line", at="2026-12-01T00:00:00.000+00:00")


def _slow_guard(env, *modes: str) -> None:
    """The guard's commands of `modes` take `RUNS_ON_SEC` to answer, and pass."""
    env.guard.use(*modes, **{mode: {"sleep": RUNS_ON_SEC} for mode in modes})


# --- a guard command is a wait the stop ends ---


def test_a_guard_command_ends_at_the_stop_and_the_command_is_not_waited_for(ticket_env):
    _slow_guard(ticket_env, "read")

    async def check():
        asyncio.get_running_loop().call_later(STOP_AFTER_SEC, stop_signal.end_work)
        began = time.monotonic()
        with pytest.raises(BackendStopping):
            await ticket_checks.filter_for_reader("ses_b", [_line()])
        return time.monotonic() - began

    _ends_within_the_grace(run(check()))


def test_a_guard_command_asked_after_the_stop_is_not_started(ticket_env):
    ticket_env.guard.use("read")
    stop_signal.end_work()
    with pytest.raises(BackendStopping):
        run(ticket_checks.filter_for_reader("ses_b", [_line()]))
    assert ticket_env.guard.calls() == []


# --- the doors that read: nothing is changed, send the same command again ---


def test_show_ends_at_the_stop_and_says_nothing_was_changed(ticket_env):
    ticket = outside_ticket()
    _slow_guard(ticket_env, "read")
    (code, detail, took) = run(_door("GET", f"/tickets/{ticket}", reader="ses_b"))
    assert code == READ and detail["params"]["reason"] == STOPPING
    assert "何も変わっていません" in detail["message"] and "書けて" not in detail["message"]
    _ends_within_the_grace(took)


def test_held_ends_at_the_stop_while_it_waits_for_the_guard(ticket_env):
    """The incident: `tabs ticket mine` was cut at the stop with a bare 500."""
    outside_ticket()
    _slow_guard(ticket_env, "read")
    (code, detail, took) = run(_door("GET", "/tickets/held", tab="ses_a"))
    assert code == READ and detail["params"]["reason"] == STOPPING
    _ends_within_the_grace(took)


def test_a_read_of_a_ticket_of_the_other_machine_ends_at_the_stop(slow_peer):
    (code, _detail, took) = run(_door("GET", f"/tickets/{REMOTE}", reader="ses_a"))
    assert code == READ
    _ends_within_the_grace(took)


# --- the doors that wrote are refused at once, so a stop makes no difference to them ---


def test_a_door_that_wrote_is_refused_for_deck_whether_or_not_the_backend_is_stopping(ticket_env):
    ticket = outside_ticket()
    stop_signal.end_work()
    (code, _detail, _took) = run(_door("POST", f"/tickets/{ticket}/entries", stop=False, **{"from": "ses_a", "text": "step"}))
    assert code == (410, "ticket_moved_to_deck")


def test_a_read_of_the_other_machines_ticket_asked_after_the_stop_is_not_sent(relay_env):
    relay_env.configure("company", "home")
    stop_signal.end_work()
    (code, _detail, _took) = run(_door("GET", f"/tickets/{REMOTE}", stop=False, reader="ses_a"))
    assert code == READ and relay_env.carried == []


def test_a_refusal_of_a_door_is_not_changed_by_a_stop_that_has_nothing_to_do_with_it(ticket_env):
    ticket = outside_ticket()
    stop_signal.end_work()
    (code, _detail, _took) = run(_door("GET", f"/tickets/{ticket}x", stop=False, reader="ses_b"))
    assert code == (404, "ticket_unknown")
