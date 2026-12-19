"""The doors of `tabs remote-run`: the receiving end answers the configured other machine only and runs the command; the doors of
this machine's programs refuse any other caller and hand the request to the other machine, giving its refusals back as they were.
A run is real (git and a command in a tmp folder); only the call to the other machine's backend is replaced."""
from __future__ import annotations

import json
import time
import urllib.error

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

import backend._common.config as config_mod
from backend.peers import peer_call
from backend.remote_run import run_state, runner
from backend.routes import remote_run as routes
from backend.tests.remote_run.samples import GIT_TEST_TIMEOUT_SEC, REPO_NAME, Platform, fake_guard
from backend.tests.remote_run.samples import _seed, platform  # noqa: F401  (= fixtures, shared)

pytestmark = pytest.mark.timeout(GIT_TEST_TIMEOUT_SEC)

PEER_ADDRESS = "100.64.0.2"
RECEIVING = "/agent-messages/remote-runs"
REQUEST = {"repo": REPO_NAME, "ref": "", "label": "unit:one", "command": ["sh", "-c", "echo hi; exit 3"]}
WAIT_SEC = 20


@pytest.fixture(autouse=True)
def _peers(monkeypatch, tmp_path):
    """The other machine `home`, which calls from `PEER_ADDRESS`, and this machine accepts its runs behind a guard that lets every run
    go; no run is held by this process."""
    _write_config(monkeypatch, tmp_path, remote_run_check=fake_guard(tmp_path, "allow-empty")[0])
    runner._held.clear()
    runner._tasks.clear()


def _write_config(monkeypatch, tmp_path, **settings) -> None:
    path = tmp_path / "config.json"
    path.write_text(json.dumps({"uploads_tmp": str(tmp_path / "uploads"),
                                "agent_message_peers": {"home": {"url": "http://peer.test/", "address": PEER_ADDRESS}},
                                **settings}))
    monkeypatch.setattr(config_mod, "CONFIG_PATH", path)
    config_mod.get_config.cache_clear()


def _app() -> FastAPI:
    app = FastAPI()
    app.include_router(routes.router)
    return app


def _from(address: str, **headers) -> TestClient:
    return TestClient(_app(), client=(address, 50000), headers=headers)


def _request(stage: Platform, **changes) -> dict:
    return {**REQUEST, "ref": stage.head, **changes}


def _until_over(client: TestClient, run_id: str) -> dict:
    deadline = time.monotonic() + WAIT_SEC
    while time.monotonic() < deadline:
        answer = client.get(f"{RECEIVING}/{run_id}").json()
        if answer["state"] != run_state.RUNNING:
            return answer
        time.sleep(0.1)
    raise AssertionError("the run did not end")


# --- the receiving end ---


def test_the_other_machine_starts_a_run_and_reads_its_exit_code_tail_and_log(platform):
    with _from(PEER_ADDRESS) as client:
        started = client.post(RECEIVING, json=_request(platform))
        assert started.status_code == 202
        answer = _until_over(client, started.json()["run_id"])
    assert (answer["state"], answer["exit_code"], answer["tail"]) == (run_state.DONE, 3, "hi")
    assert answer["log_path"].endswith(f"{started.json()['run_id']}.log")


@pytest.mark.parametrize("method, path", [("post", RECEIVING), ("get", f"{RECEIVING}/{'a' * 32}")])
@pytest.mark.parametrize("address", ["100.64.0.9", "127.0.0.1", "testclient"])
def test_a_caller_that_is_not_the_configured_machine_is_refused(platform, method, path, address):
    with _from(address) as client:
        refused = getattr(client, method)(path, **({"json": _request(platform)} if method == "post" else {}))
    assert refused.status_code == 403 and refused.json()["detail"]["code"] == "agent_message_unknown_peer"
    assert runner._held == {} and not run_state.runs_dir().exists()


@pytest.mark.parametrize("settings", [{}, {"remote_run_check": []}, {"remote_run_check": "area-guard"}, {"remote_run_check": [3]},
                                      {"remote_run_accept": True}])
def test_a_machine_with_no_guard_command_refuses_with_403_and_runs_nothing(platform, monkeypatch, tmp_path, settings):
    _write_config(monkeypatch, tmp_path, **settings)
    with _from(PEER_ADDRESS) as client:
        refused = client.post(RECEIVING, json=_request(platform))
    assert refused.status_code == 403 and refused.json()["detail"]["code"] == "remote_run_not_accepted"
    assert runner._held == {} and not run_state.runs_dir().exists()


@pytest.mark.parametrize("mode, status, code", [
    ("deny", 403, "remote_run_guard_refused"), ("exit-2", 403, "remote_run_guard_refused"),
    ("updated-input", 403, "remote_run_guard_refused"), ("exit-1", 503, "remote_run_guard_failed"),
    ("garbage", 503, "remote_run_guard_failed")])
def test_a_command_the_guard_does_not_let_run_is_refused_with_its_status_and_code_and_nothing_runs(
        platform, monkeypatch, tmp_path, mode, status, code):
    _write_config(monkeypatch, tmp_path, remote_run_check=fake_guard(tmp_path, mode)[0])
    with _from(PEER_ADDRESS) as client:
        refused = client.post(RECEIVING, json=_request(platform))
    assert refused.status_code == status and refused.json()["detail"]["code"] == code
    assert runner._held == {} and not run_state.runs_dir().exists()


@pytest.mark.parametrize("changes, code", [
    ({"repo": "private"}, "remote_run_unknown_repo"),
    ({"ref": "main"}, "remote_run_bad_ref"),
    ({"label": "Bad Label"}, "remote_run_bad_label"),
    ({"command": []}, "remote_run_bad_command"),
    ({"cwd": "/etc"}, "remote_run_bad_cwd"),
    ({"cwd": "frontend/../.."}, "remote_run_bad_cwd"),
])
def test_a_request_that_is_not_accepted_is_refused_with_400_and_runs_nothing(platform, changes, code):
    with _from(PEER_ADDRESS) as client:
        refused = client.post(RECEIVING, json=_request(platform, **changes))
    assert refused.status_code == 400 and refused.json()["detail"]["code"] == code
    assert not run_state.runs_dir().exists()


def test_a_folder_asked_for_runs_the_command_there_and_one_the_commit_lacks_is_400(platform):
    sha = platform.push({"sub/marker.txt": "x"})
    with _from(PEER_ADDRESS) as client:
        started = client.post(RECEIVING, json={**REQUEST, "ref": sha, "command": ["ls"], "cwd": "sub"})
        answer = _until_over(client, started.json()["run_id"])
        missing = client.post(RECEIVING, json={**REQUEST, "ref": sha, "cwd": "nothing"})
    assert (answer["exit_code"], answer["tail"]) == (0, "marker.txt")
    assert missing.status_code == 400 and missing.json()["detail"]["code"] == "remote_run_bad_cwd"
    assert runner._held == {}


def test_a_commit_that_cannot_be_fetched_is_502_not_started(platform):
    with _from(PEER_ADDRESS) as client:
        refused = client.post(RECEIVING, json=_request(platform, ref="0" * 40))
    assert refused.status_code == 502 and refused.json()["detail"]["code"] == "remote_run_not_started"


def test_the_same_label_at_the_same_commit_while_it_runs_is_409_and_the_first_goes_on(platform):
    release = platform.root / "release"
    waiting = ["sh", "-c", f"while [ ! -f {release} ]; do sleep 0.05; done; echo first"]
    with _from(PEER_ADDRESS) as client:
        first = client.post(RECEIVING, json=_request(platform, command=waiting))
        second = client.post(RECEIVING, json=_request(platform))
        release.write_text("go")
        answer = _until_over(client, first.json()["run_id"])
    assert second.status_code == 409 and second.json()["detail"]["code"] == "remote_run_duplicate"
    assert answer["exit_code"] == 0 and answer["tail"] == "first"


def test_a_run_that_a_stopped_backend_left_going_is_lost_when_read_after_the_restart(platform):
    state = run_state.RunState("d" * 32, REPO_NAME, "e" * 40, "unit", ["true"], run_state.RUNNING, None, str(platform.root / "x.log"))
    run_state.save(state)
    (platform.root / "x.log").write_text("half\n")
    with _from(PEER_ADDRESS) as client:
        answer = client.get(f"{RECEIVING}/{state.run_id}").json()
    assert (answer["state"], answer["exit_code"], answer["tail"]) == (run_state.LOST, None, "half")


@pytest.mark.parametrize("run_id", ["f" * 32, "not-a-run", "..%2Fx"])
def test_a_run_nobody_knows_is_404(platform, run_id):
    with _from(PEER_ADDRESS) as client:
        assert client.get(f"{RECEIVING}/{run_id}").status_code == 404


# --- the doors of this machine's programs ---


def _fake_peer(monkeypatch, status: int = 202, body: dict | None = None, error: Exception | None = None) -> list[tuple[str, dict | None]]:
    calls: list[tuple[str, dict | None]] = []

    def fake_call(url, payload, timeout):
        calls.append((url, payload))
        if error is not None:
            raise error
        return status, {"run_id": "a" * 32} if body is None else body

    monkeypatch.setattr(peer_call, "_call_peer", fake_call)
    return calls


@pytest.mark.parametrize("headers", [{}, {"X-Forwarded-For": "100.64.0.5"}])
def test_the_local_doors_refuse_a_caller_that_is_not_a_program_of_this_machine(headers, monkeypatch):
    calls = _fake_peer(monkeypatch)
    for address in ("100.64.0.2", "100.64.0.9") if not headers else ("127.0.0.1",):
        with _from(address, **headers) as client:
            for refused in (client.post("/remote-runs/home", json=REQUEST), client.get(f"/remote-runs/home/{'a' * 32}")):
                assert refused.status_code == 403 and refused.json()["detail"]["code"] == "remote_run_local_only"
    assert calls == []


def test_a_start_goes_to_the_other_machine_with_the_four_fields_alone_and_its_answer_comes_back(monkeypatch):
    calls = _fake_peer(monkeypatch)
    with _from("127.0.0.1") as client:
        answer = client.post("/remote-runs/home", json={**REQUEST, "from": "ses_x", "extra": 1})
    assert (answer.status_code, answer.json()) == (202, {"run_id": "a" * 32})
    assert calls == [("http://peer.test/agent-messages/remote-runs", {key: REQUEST[key] for key in REQUEST})]


def test_a_folder_goes_to_the_other_machine_with_the_request(monkeypatch):
    calls = _fake_peer(monkeypatch)
    with _from("127.0.0.1") as client:
        client.post("/remote-runs/home", json={**REQUEST, "cwd": "frontend"})
    assert calls[0][1] == {**REQUEST, "cwd": "frontend"}


def test_a_read_goes_to_the_other_machine_s_run(monkeypatch):
    calls = _fake_peer(monkeypatch, 200, {"state": "running", "exit_code": None, "tail": "", "log_path": "/l"})
    with _from("127.0.0.1") as client:
        answer = client.get(f"/remote-runs/home/{'b' * 32}")
    assert answer.json()["state"] == "running"
    assert calls == [(f"http://peer.test/agent-messages/remote-runs/{'b' * 32}", None)]


def test_a_machine_that_is_not_a_peer_is_400_and_a_run_id_that_is_not_one_is_404(monkeypatch):
    calls = _fake_peer(monkeypatch)
    with _from("127.0.0.1") as client:
        assert client.post("/remote-runs/nowhere", json=REQUEST).json()["detail"]["code"] == "remote_run_unknown_machine"
        assert client.get("/remote-runs/home/not-a-run").status_code == 404
    assert calls == []


def test_the_other_machines_refusal_comes_back_as_it_was_given(monkeypatch):
    detail = {"code": "remote_run_unknown_repo", "message": "その repo は一覧にありません: x"}
    _fake_peer(monkeypatch, 400, {"detail": detail})
    with _from("127.0.0.1") as client:
        answer = client.post("/remote-runs/home", json=REQUEST)
    assert answer.status_code == 400 and answer.json()["detail"]["code"] == "remote_run_unknown_repo"
    assert answer.json()["detail"]["message"] == detail["message"]


def test_a_machine_that_does_not_answer_is_503_and_nothing_was_started(monkeypatch):
    _fake_peer(monkeypatch, error=urllib.error.URLError("no route"))
    with _from("127.0.0.1") as client:
        assert client.post("/remote-runs/home", json=REQUEST).json()["detail"]["code"] == "remote_run_peer_down"
        assert client.get(f"/remote-runs/home/{'a' * 32}").status_code == 503


def test_a_start_whose_answer_never_came_is_504_unconfirmed(monkeypatch):
    _fake_peer(monkeypatch, error=TimeoutError("read timed out"))
    with _from("127.0.0.1") as client:
        answer = client.post("/remote-runs/home", json=REQUEST)
    assert answer.status_code == 504 and answer.json()["detail"]["code"] == "remote_run_unconfirmed"
