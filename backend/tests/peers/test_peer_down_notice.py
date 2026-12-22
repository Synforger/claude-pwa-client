"""The notices to the operator about another machine (`peers/peer_health_judgement.py`, `peer_health.py`,
`peer_patrol.py`): one push when it has not answered for ten minutes, one when it answers again after that."""
from __future__ import annotations

import asyncio
import json
import logging
import socket
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

import backend._common.config as config_mod
from backend.peers import peer_health, peer_health_store, peer_patrol
from backend.peers.peer_call import PeerReply
from backend.peers.peer_health_judgement import (
    DOWN_NOTICE_FIELD, DOWN_NOTICE_SEC, NOTICE_BACK, NOTICE_DOWN, next_record, notice_of, notice_words,
)
from backend.push import push
from backend.tests.async_run import run

PEER = {"url": "http://peer.test", "address": "100.64.0.2"}
OFF = {"online": False, "last_seen": "2026-12-19T09:00:00Z"}
ON = {"online": True, "last_seen": "2026-12-19T11:59:00Z"}
UNKNOWN = {"online": None, "last_seen": None}
NOT_ANSWERED = PeerReply(None, connected=False)
ANSWERED = PeerReply(200, {"tabs": []}, connected=True)


def now() -> datetime:
    """The real clock, read when the test runs: `record_reply` reads it too, and a test of a whole run starts minutes after
    the file was imported."""
    return datetime.now(timezone.utc).replace(microsecond=0)


def stamp(minutes_ago: float) -> str:
    return (now() - timedelta(minutes=minutes_ago)).isoformat(timespec="seconds")


def down_record(minutes_ago: float, *, marked: bool = False, tailnet: dict = UNKNOWN, error: str = "unreachable") -> dict:
    """What the file says of a machine that has not answered for `minutes_ago` minutes."""
    record = {"ok": False, "since": stamp(minutes_ago), "checked_at": stamp(1), "last_error": error, "tailnet": tailnet}
    if marked:
        record[DOWN_NOTICE_FIELD] = record["since"]
    return record


@pytest.fixture
def pushes(monkeypatch) -> list[dict]:
    """The pushes that were asked for (= nothing is sent), and the tailnet that knows nothing."""
    sent: list[dict] = []

    async def broadcast_push(message, title=None, session_id=None):
        sent.append({"title": title, "message": message, "session_id": session_id})

    monkeypatch.setattr(push, "broadcast_push", broadcast_push)
    monkeypatch.setattr(peer_health, "tailnet_peers", SimpleNamespace(peer_status=lambda address: UNKNOWN))
    monkeypatch.delenv("CPC_PEER_DOWN_NOTICE_SEC", raising=False)
    return sent


def seed(record: dict) -> None:
    peer_health_store.update("home", lambda previous: record)


def look(reply: PeerReply) -> dict:
    return run(peer_health.record_reply("home", PEER, reply))


# --- when a notice is due -----------------------------------------------------------------------------------------


def test_a_machine_that_has_not_answered_for_less_than_ten_minutes_gets_no_notice(pushes):
    seed(down_record(9))
    look(NOT_ANSWERED)
    assert pushes == []


def test_the_first_look_after_ten_minutes_pushes_one_notice_and_marks_the_record(pushes):
    seeded = down_record(11)   # compared with what was seeded: reading the clock again may fall in the next second
    seed(seeded)
    record = look(NOT_ANSWERED)
    assert [(p["title"], p["session_id"]) for p in pushes] == [("home の client に 10 分届きません", None)]
    assert record[DOWN_NOTICE_FIELD] == record["since"] == seeded["since"]
    assert peer_health_store.get("home")[DOWN_NOTICE_FIELD] == seeded["since"]


def test_looking_again_and_again_pushes_no_second_notice(pushes):
    seed(down_record(11))
    for _ in range(4):
        look(NOT_ANSWERED)
    assert len(pushes) == 1


def test_a_record_read_again_after_a_restart_pushes_no_second_notice(pushes):
    seed(down_record(11))
    look(NOT_ANSWERED)
    reread = json.loads(peer_health_store.PEER_HEALTH_PATH.read_text())["home"]
    assert reread[DOWN_NOTICE_FIELD] == reread["since"]
    seed(reread)                                   # nothing of the first run is left but the file
    look(NOT_ANSWERED)
    assert len(pushes) == 1


def test_a_machine_that_answers_after_the_down_notice_gets_one_back_notice_and_the_mark_goes(pushes):
    seed(down_record(25, marked=True))
    record = look(ANSWERED)
    assert [(p["title"], p["message"], p["session_id"]) for p in pushes] == [
        ("home の client に届くようになりました", "25 分届いていませんでした", None)]
    assert DOWN_NOTICE_FIELD not in record and DOWN_NOTICE_FIELD not in peer_health_store.get("home")
    look(ANSWERED)
    assert len(pushes) == 1


def test_a_machine_that_answers_without_a_down_notice_gets_no_back_notice(pushes):
    seed(down_record(5))
    look(ANSWERED)
    assert pushes == []


def test_a_machine_that_goes_down_again_after_coming_back_gets_a_new_down_notice(pushes):
    seed(down_record(25, marked=True))
    look(ANSWERED)
    seed({**peer_health_store.get("home"), "ok": False, "since": stamp(12), "last_error": "unreachable"})
    look(NOT_ANSWERED)
    assert [p["title"] for p in pushes] == ["home の client に届くようになりました", "home の client に 10 分届きません"]


def test_a_push_that_fails_does_not_stop_the_record(pushes, monkeypatch, caplog):
    async def failing(message, title=None, session_id=None):
        raise RuntimeError("no subscription")

    monkeypatch.setattr(push, "broadcast_push", failing)
    seeded = down_record(11)
    seed(seeded)
    with caplog.at_level(logging.WARNING):
        record = look(NOT_ANSWERED)
    assert record["ok"] is False and peer_health_store.get("home")[DOWN_NOTICE_FIELD] == seeded["since"]
    assert "peer home: the down notice could not be pushed: no subscription" in caplog.text


# --- the words ----------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("record, body", [
    (down_record(11, tailnet=OFF), "機械が tailnet に居ません (眠り・電源・網)"),
    (down_record(11, tailnet=ON, error="unreachable"), "接続が開きません (backend が止まっているか、ログインが切れています)"),
    (down_record(11, tailnet=UNKNOWN, error="unreachable"), "接続が開きません (backend が止まっているか、ログインが切れています)"),
    (down_record(11, tailnet=ON, error="no_answer"), "接続は開きますが答えません (backend が固まっています)"),
    (down_record(11, tailnet=ON, error="http_502"), "backend に繋がりません (http_502。backend が止まっているか、ログインが切れています)"),
    (down_record(11, tailnet=ON, error="http_403"), "誤りを返します (http_403)"),
])
def test_the_body_of_the_down_notice_says_why_the_machine_does_not_answer(record, body):
    assert notice_words(NOTICE_DOWN, "home", None, record, now()) == ("home の client に 10 分届きません", body)


def test_the_back_notice_counts_the_minutes_from_the_since_it_was_sent_for():
    previous = down_record(37, marked=True)
    assert notice_words(NOTICE_BACK, "home", previous, next_record(previous, ok=True, error=None, tailnet=UNKNOWN, now=now()), now()) == (
        "home の client に届くようになりました", "37 分届いていませんでした")


def test_the_judgement_is_the_same_for_the_same_records():
    previous = down_record(11)
    record = next_record(previous, ok=False, error="unreachable", tailnet=UNKNOWN, now=now())
    assert notice_of(previous, record, now(), down_after_sec=DOWN_NOTICE_SEC) == NOTICE_DOWN
    assert notice_of(previous, record, now(), down_after_sec=DOWN_NOTICE_SEC * 2) is None


@pytest.mark.parametrize("value, seconds", [("2", 2.0), ("soon", DOWN_NOTICE_SEC), (None, DOWN_NOTICE_SEC)])
def test_the_wait_is_ten_minutes_unless_a_test_shortens_it(monkeypatch, value, seconds):
    if value is None:
        monkeypatch.delenv("CPC_PEER_DOWN_NOTICE_SEC", raising=False)
    else:
        monkeypatch.setenv("CPC_PEER_DOWN_NOTICE_SEC", value)
    assert peer_health._down_notice_sec() == seconds


# --- the whole path -----------------------------------------------------------------------------------------------


def test_the_watch_pushes_one_notice_for_a_machine_nobody_answers_for(pushes, monkeypatch, tmp_path):
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]               # nobody listens here once the socket is closed
    config = tmp_path / "config.json"
    config.write_text(json.dumps({"uploads_tmp": str(tmp_path / "uploads"), "agent_message_peers": {
        "home": {"url": f"http://127.0.0.1:{port}", "address": "100.64.0.2"}}}))
    monkeypatch.setattr(config_mod, "CONFIG_PATH", config)
    config_mod.get_config.cache_clear()
    monkeypatch.setenv("CPC_PEER_CHECK_INTERVAL_SEC", "0.1")
    monkeypatch.setenv("CPC_PEER_DOWN_NOTICE_SEC", "0.3")
    monkeypatch.setattr(peer_patrol, "STARTUP_DELAY_SEC", 0.0)

    async def watch_for(seconds: float) -> None:
        try:
            await asyncio.wait_for(peer_patrol.peer_loop(), seconds)
        except asyncio.TimeoutError:
            pass

    run(watch_for(1.5))
    assert [p["title"] for p in pushes] == ["home の client に 10 分届きません"]
    assert pushes[0]["message"].startswith("接続が開きません")
