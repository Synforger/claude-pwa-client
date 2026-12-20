"""The doors of `tabs peer-update`: the receiving end answers the configured other machine only and runs one fixed launchctl
command whatever the request says; the door of this machine's programs refuses any other caller and hands the request to the other
machine, giving its refusals back as they were. The launchctl call and the call to the other machine's backend are replaced."""
from __future__ import annotations

import json
import os
import subprocess
import time
import urllib.error

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

import backend._common.config as config_mod
from backend.peer_update import kickstart, relay
from backend.peers import peer_call
from backend.routes import peer_update as routes

PEER_ADDRESS = "100.64.0.2"
RECEIVING = "/agent-messages/peer-update"
FIXED_COMMAND = ["/bin/launchctl", "kickstart", f"gui/{os.getuid()}/com.synforger.platform-update"]


@pytest.fixture(autouse=True)
def _peers(monkeypatch, tmp_path):
    """The other machine `home`, which calls from `PEER_ADDRESS`."""
    path = tmp_path / "config.json"
    path.write_text(json.dumps({"uploads_tmp": str(tmp_path / "uploads"),
                                "agent_message_peers": {"home": {"url": "http://peer.test/", "address": PEER_ADDRESS}}}))
    monkeypatch.setattr(config_mod, "CONFIG_PATH", path)
    config_mod.get_config.cache_clear()


@pytest.fixture(autouse=True)
def _rerun_mark(monkeypatch, tmp_path):
    """The platform's rerun mark, in a state folder of the test's own (= never the machine's real one). → its path."""
    mark = tmp_path / "platform-root" / "state" / "platform" / "update-rerun"
    mark.parent.mkdir(parents=True)
    monkeypatch.setattr(kickstart, "rerun_mark_path", lambda: mark)
    return mark


def _from(address: str, **headers) -> TestClient:
    app = FastAPI()
    app.include_router(routes.router)
    return TestClient(app, client=(address, 50000), headers=headers)


def _launchctl(monkeypatch, exit_code: int = 0, stderr: str = "", error: Exception | None = None) -> list[list[str]]:
    """Replace the process call of `kickstart.py`; → the commands it was asked to run."""
    commands: list[list[str]] = []

    def fake_run(command, **_options):
        commands.append(command)
        if error is not None:
            raise error
        return subprocess.CompletedProcess(command, exit_code, "", stderr)

    monkeypatch.setattr(kickstart.subprocess, "run", fake_run)
    return commands


# --- the receiving end ---


def test_the_other_machine_starts_the_update_with_the_one_fixed_command(monkeypatch):
    commands = _launchctl(monkeypatch)
    with _from(PEER_ADDRESS) as client:
        answer = client.post(RECEIVING)
    assert (answer.status_code, answer.json()) == (200, {"ok": True, "kicked": True})
    assert commands == [FIXED_COMMAND] and "-k" not in commands[0]


def test_the_rerun_mark_is_set_to_now_before_the_start(monkeypatch, _rerun_mark):
    seen: list[float | None] = []

    def fake_run(command, **_options):
        seen.append(_rerun_mark.stat().st_mtime if _rerun_mark.exists() else None)
        return subprocess.CompletedProcess(command, 0, "", "")

    monkeypatch.setattr(kickstart.subprocess, "run", fake_run)
    _rerun_mark.touch()
    os.utime(_rerun_mark, (1_000_000, 1_000_000))
    before = time.time()
    with _from(PEER_ADDRESS) as client:
        assert client.post(RECEIVING).status_code == 200
    assert seen[0] is not None and seen[0] >= before - 1


def test_a_missing_mark_is_made(monkeypatch, _rerun_mark):
    _launchctl(monkeypatch)
    with _from(PEER_ADDRESS) as client:
        assert client.post(RECEIVING).status_code == 200
    assert _rerun_mark.is_file()


def test_the_start_goes_when_the_mark_cannot_be_set(monkeypatch, tmp_path):
    commands = _launchctl(monkeypatch)
    monkeypatch.setattr(kickstart, "rerun_mark_path", lambda: tmp_path / "no-platform" / "state" / "platform" / "update-rerun")
    with _from(PEER_ADDRESS) as client:
        assert client.post(RECEIVING).status_code == 200
    assert commands == [FIXED_COMMAND]
    assert not (tmp_path / "no-platform").exists()


@pytest.mark.parametrize("sent", [
    {"json": {"command": ["rm", "-rf", "/"], "label": "other.label", "argv": ["-k"], "uid": 0}},
    {"content": b"kickstart -k gui/0/x", "headers": {"Content-Type": "text/plain"}},
    {"content": b"{not json", "headers": {"Content-Type": "application/json"}},
])
def test_nothing_the_other_machine_sends_changes_the_command(monkeypatch, sent):
    commands = _launchctl(monkeypatch)
    with _from(PEER_ADDRESS) as client:
        assert client.post(RECEIVING, **sent).status_code == 200
    assert commands == [FIXED_COMMAND]


@pytest.mark.parametrize("address", ["100.64.0.9", "127.0.0.1", "testclient"])
def test_a_caller_that_is_not_the_configured_machine_is_refused_and_nothing_runs(monkeypatch, address):
    commands = _launchctl(monkeypatch)
    with _from(address) as client:
        refused = client.post(RECEIVING)
    assert refused.status_code == 403 and refused.json()["detail"]["code"] == "agent_message_unknown_peer"
    assert commands == []


def test_a_machine_with_no_update_service_is_404_no_label(monkeypatch):
    _launchctl(monkeypatch, 113, 'Could not find service "com.synforger.platform-update" in domain for user gui: 501')
    with _from(PEER_ADDRESS) as client:
        answer = client.post(RECEIVING)
    assert answer.status_code == 404 and answer.json()["detail"]["code"] == "peer_update_no_label"


@pytest.mark.parametrize("failure", [{"exit_code": 5, "stderr": "Input/output error"}, {"error": FileNotFoundError("/bin/launchctl")},
                                     {"error": subprocess.TimeoutExpired("launchctl", 20)}])
def test_a_start_that_did_not_go_is_502_with_the_reason(monkeypatch, failure):
    _launchctl(monkeypatch, **failure)
    with _from(PEER_ADDRESS) as client:
        answer = client.post(RECEIVING)
    assert answer.status_code == 502 and answer.json()["detail"]["code"] == "peer_update_failed"
    assert answer.json()["detail"]["message"].startswith("更新を起こせませんでした: ") and len(answer.json()["detail"]["message"]) > 15


# --- the door of this machine's programs ---


def _fake_peer(monkeypatch, status: int = 200, body: dict | None = None, error: Exception | None = None) -> list[tuple[str, dict | None]]:
    calls: list[tuple[str, dict | None]] = []

    def fake_call(url, payload, timeout):
        calls.append((url, payload))
        if error is not None:
            raise error
        return status, {"ok": True, "kicked": True} if body is None else body

    monkeypatch.setattr(peer_call, "_call_peer", fake_call)
    return calls


@pytest.mark.parametrize("headers", [{}, {"X-Forwarded-For": "100.64.0.5"}])
def test_the_local_door_refuses_a_caller_that_is_not_a_program_of_this_machine(headers, monkeypatch):
    calls = _fake_peer(monkeypatch)
    for address in ("100.64.0.2", "100.64.0.9") if not headers else ("127.0.0.1",):
        with _from(address, **headers) as client:
            refused = client.post("/peer-update/home")
        assert refused.status_code == 403 and refused.json()["detail"]["code"] == "peer_update_local_only"
    assert calls == []


def test_a_request_goes_to_the_other_machine_with_no_words_of_the_caller_and_its_answer_comes_back(monkeypatch):
    calls = _fake_peer(monkeypatch)
    with _from("127.0.0.1") as client:
        answer = client.post("/peer-update/home", json={"command": ["rm", "-rf", "/"]})
    assert (answer.status_code, answer.json()) == (200, {"ok": True, "kicked": True})
    assert calls == [("http://peer.test/agent-messages/peer-update", {})]


def test_a_machine_that_is_not_a_peer_is_400_and_nothing_is_called(monkeypatch):
    calls = _fake_peer(monkeypatch)
    with _from("127.0.0.1") as client:
        answer = client.post("/peer-update/nowhere")
    assert answer.status_code == 400 and answer.json()["detail"]["code"] == "peer_update_unknown_machine"
    assert calls == []


def test_the_other_machines_refusal_comes_back_as_it_was_given(monkeypatch):
    detail = {"code": "peer_update_no_label", "message": "この機械に更新の service がありません"}
    _fake_peer(monkeypatch, 404, {"detail": detail})
    with _from("127.0.0.1") as client:
        answer = client.post("/peer-update/home")
    assert answer.status_code == 404 and answer.json()["detail"] == {**detail, "params": {"peer": "home"}}


def test_a_machine_that_does_not_answer_is_503(monkeypatch):
    _fake_peer(monkeypatch, error=urllib.error.URLError("no route"))
    with _from("127.0.0.1") as client:
        answer = client.post("/peer-update/home")
    assert answer.status_code == 503 and answer.json()["detail"]["code"] == "peer_update_peer_down"


def test_a_machine_that_was_reached_but_gave_no_answer_is_504_unconfirmed(monkeypatch):
    _fake_peer(monkeypatch, error=TimeoutError("read timed out"))
    with _from("127.0.0.1") as client:
        answer = client.post("/peer-update/home")
    assert answer.status_code == 504 and answer.json()["detail"]["code"] == "peer_update_unconfirmed"


def test_a_call_that_never_returns_is_given_up_when_the_wait_ends_not_when_the_machine_answers(monkeypatch):
    """The wait is the whole call, so a connection that opens and an answer that never comes cannot hold the command past it."""
    monkeypatch.setattr(relay, "WHOLE_CALL_LIMIT_SEC", 0.2)
    monkeypatch.setattr(peer_call, "_call_peer", lambda url, payload, timeout: (time.sleep(1.0), (200, {}))[1])
    with _from("127.0.0.1") as client:
        began = time.monotonic()
        answer = client.post("/peer-update/home")
        waited = time.monotonic() - began
    assert answer.status_code == 504 and answer.json()["detail"]["code"] == "peer_update_unconfirmed"
    assert waited < 0.8


def test_the_waits_of_the_backend_and_of_the_receiving_end_fit_inside_the_command_s_10_seconds():
    from backend.cli import peer_update as command
    assert kickstart.KICKSTART_TIMEOUT_SEC < relay.CALL_TIMEOUT_SEC < relay.WHOLE_CALL_LIMIT_SEC < command.CALL_TIMEOUT_SEC < 10
