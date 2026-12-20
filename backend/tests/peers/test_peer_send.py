"""Handing a message to another machine, or keeping it when that machine does not answer (`peers/peer_send.py`)."""
from __future__ import annotations

import asyncio
import hashlib
import json
import urllib.error
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from backend.peers import outbox_store, peer_call, peer_health, peer_health_store, peer_send, said_store
from backend.tests.async_run import run
from backend.tests.peers.conftest import kept_entry

DOWN = urllib.error.URLError(ConnectionRefusedError("refused"))
OFF = {"online": False, "last_seen": "2026-11-16T09:00:00Z"}


def send(home, **fields):
    args = {"tab": "notes", "sender": "ses_sender", "title": "tools", "text": "hello", **fields}
    return run(peer_send.send("home", home, **args))


def tailnet_says(monkeypatch, says: dict) -> None:
    monkeypatch.setattr(peer_health, "tailnet_peers", SimpleNamespace(peer_status=lambda address: says))


def test_a_message_the_machine_takes_is_not_kept(home, far):
    answer = send(home)
    assert answer == {"ok": True, "delivered": True, "to": "home:ses_far", "operator_said": False}
    assert outbox_store.pending() == []
    assert peer_health_store.get("home")["ok"] is True


def test_a_message_carries_an_id_the_machine_can_remember(home, far):
    send(home)
    send(home)
    first, second = far.relayed
    assert len(first["message_id"]) == 32 and first["message_id"] != second["message_id"]


@pytest.mark.parametrize("says, reason", [
    (OFF, "peer_offline"),
    ({"online": True, "last_seen": "2026-11-16T12:00:00Z"}, "peer_unreachable"),
    ({"online": None, "last_seen": None}, "peer_unreachable"),
])
def test_a_machine_that_cannot_be_reached_keeps_the_message_and_says_why(home, far, monkeypatch, says, reason):
    tailnet_says(monkeypatch, says)
    far.goes_down()
    answer = send(home, text="while you sleep")
    assert (answer["ok"], answer["outbox"], answer["to"], answer["reason"]) == (True, True, "home:notes", reason)
    assert "kept" not in answer and answer["operator_said"] is False
    assert answer["peer_state"]["ok"] is False and answer["peer_state"]["tailnet"] == says
    [entry] = outbox_store.pending("home")
    assert (entry["to"], entry["from_session"], entry["from_title"], entry["text"], entry["tries"]) == (
        "notes", "ses_sender", "tools", "while you sleep", 0)
    assert entry["maybe_delivered"] is False and isinstance(entry["kept_at"], float)


def test_the_answer_says_in_words_that_the_machine_is_off_the_tailnet(home, far, monkeypatch):
    tailnet_says(monkeypatch, OFF)
    far.goes_down()
    message = send(home)["message"]
    assert message.startswith("home の機械は tailnet に出ていません。 最後に見えたのは ")
    assert message.endswith("眠っているか、 電源か網が落ちています")


def test_a_message_that_got_no_answer_after_it_was_sent_is_kept_with_the_same_id_for_the_next_send(home, far):
    """The machine may have taken it and only the answer was lost: it is kept, and sent again with the id it first had, so
    that the machine can tell."""
    far.script = [TimeoutError("timed out")]
    send(home)
    [entry] = outbox_store.pending("home")
    assert entry["maybe_delivered"] is True
    assert entry["id"] == far.relayed[0]["message_id"]


@pytest.mark.parametrize("status, code", [
    (403, "agent_message_refused"), (404, "agent_message_unknown_receiver"), (409, "agent_message_receiver_not_running"),
    (503, "agent_message_check_failed"),
])
def test_a_machine_that_answers_and_refuses_gets_its_refusal_back_and_nothing_is_kept(home, far, status, code):
    far.script = [(status, {"detail": {"code": code, "message": "the words", "params": {"status_code": status, "to": "x"}}})]
    with pytest.raises(HTTPException) as refusal:
        send(home)
    assert refusal.value.status_code == status and refusal.value.detail["code"] == code
    assert refusal.value.detail["params"] == {"to": "x", "peer": "home"}
    assert outbox_store.pending() == []


@pytest.mark.parametrize("status, maybe_delivered", [(502, False), (503, False), (504, True)])
def test_a_message_the_proxy_could_not_hand_to_the_backend_is_kept(home, far, monkeypatch, status, maybe_delivered):
    """The other machine's Tailscale serve answers for a backend that is not there, with no code of the backend's own:
    the message is kept, not given back as a refusal."""
    tailnet_says(monkeypatch, {"online": True, "last_seen": None})
    far.script = [(status, {})]
    answer = send(home, text="while you are stopped")
    assert (answer["outbox"], answer["reason"]) == (True, "peer_unreachable")
    [entry] = outbox_store.pending("home")
    assert entry["text"] == "while you are stopped" and entry["maybe_delivered"] is maybe_delivered
    assert peer_health_store.get("home")["last_error"] == f"http_{status}"


def test_a_message_that_cannot_be_kept_fails_with_the_code_of_the_reason(home, far, monkeypatch):
    tailnet_says(monkeypatch, OFF)
    far.goes_down()

    def full(entry):
        raise OSError("disk full")

    monkeypatch.setattr(outbox_store, "keep", full)
    with pytest.raises(HTTPException) as failed:
        send(home)
    assert failed.value.status_code == 502 and failed.value.detail["code"] == "agent_message_peer_offline"
    assert "tailnet に出ていません" in failed.value.detail["message"]


# --- the operator's words ------------------------------------------------------------------------

WORDS = "ask the other machine to take the new build"


def test_the_operator_s_words_are_in_the_body_and_the_answer_is_the_machine_s(home, far):
    far.default = (200, {"ok": True, "delivered": True, "to": "ses_far", "operator_said": True})
    answer = send(home, operator_said_text=WORDS)
    assert answer == {"ok": True, "delivered": True, "to": "home:ses_far", "operator_said": True}
    [body] = far.relayed
    assert body["operator_said_text"] == WORDS and body["text"] == "hello"


def test_a_body_without_words_has_no_item_for_them(home, far):
    send(home)
    [body] = far.relayed
    assert "operator_said_text" not in body


def test_the_reason_the_machine_leaves_the_words_out_for_is_given_back(home, far):
    far.default = (200, {"ok": True, "delivered": True, "to": "ses_far", "operator_said": False,
                         "operator_said_left_out": "peer_not_trusted"})
    answer = send(home, operator_said_text=WORDS)
    assert (answer["operator_said"], answer["operator_said_left_out"]) == (False, "peer_not_trusted")


def test_a_machine_that_does_not_say_whether_it_took_the_words_took_none(home, far):
    """Its answer has no `operator_said`: a backend from before the words could travel."""
    answer = send(home, operator_said_text=WORDS)
    assert (answer["operator_said"], answer["operator_said_left_out"]) == (False, "other_machine")


def test_a_message_sent_without_words_does_not_give_a_reason_for_them(home, far):
    answer = send(home)
    assert answer["operator_said"] is False and "operator_said_left_out" not in answer


def test_the_words_are_kept_with_a_message_and_the_answer_says_so(home, far, monkeypatch):
    tailnet_says(monkeypatch, OFF)
    far.goes_down()
    answer = send(home, operator_said_text=WORDS)
    assert answer["outbox"] is True and answer["operator_said"] is False and answer["operator_said_kept"] is True
    [entry] = outbox_store.pending("home")
    assert entry["operator_said_text"] == WORDS


def test_a_message_kept_without_words_does_not_say_they_are_kept(home, far, monkeypatch):
    tailnet_says(monkeypatch, OFF)
    far.goes_down()
    answer = send(home)
    assert "operator_said_kept" not in answer
    [entry] = outbox_store.pending("home")
    assert "operator_said_text" not in entry


def test_the_words_go_with_a_message_queued_behind_earlier_ones(home, far, sender):
    far.goes_down()
    send(home, text="first")
    far.comes_back()
    peer_health_store.update("home", lambda previous: {**previous, "ok": True})

    async def scenario() -> dict:
        answer = await peer_send.send("home", home, tab="notes", sender="ses_sender", title="tools", text="second",
                                      operator_said_text=WORDS)
        await asyncio.gather(*peer_send._flushes)
        return answer

    answer = run(scenario())
    assert answer["outbox"] is True and answer["operator_said_kept"] is True
    first, second = far.relayed[1:]
    assert "operator_said_text" not in first and second["operator_said_text"] == WORDS


def test_the_words_are_written_down_for_the_other_machine_before_the_message_goes_out(home, monkeypatch):
    """The other machine asks back while it waits for the answer to the message, so the row is there before the call."""
    asked = []

    def far(url, payload, timeout):
        asked.append(said_store.read(payload["message_id"]))
        return 200, {"ok": True, "delivered": True, "to": "ses_far", "operator_said": True}

    monkeypatch.setattr(peer_call, "_call_peer", far)
    send(home, operator_said_text=WORDS, text="the build is out")
    [row] = asked
    assert {key: row[key] for key in said_store.ANSWER_FIELDS if key != "message_id"} == {
        "to": "notes", "from_session": "ses_sender", "operator_said_text": WORDS,
        "text_sha256": hashlib.sha256(b"the build is out").hexdigest()}
    assert row["peer"] == "home" and len(row["message_id"]) == 32


def test_the_words_of_a_kept_message_are_written_down_under_its_id(home, far, monkeypatch):
    tailnet_says(monkeypatch, OFF)
    far.goes_down()
    send(home, operator_said_text=WORDS)
    [entry] = outbox_store.pending("home")
    assert said_store.read(entry["id"])["operator_said_text"] == WORDS


def test_a_message_without_words_writes_nothing_down(home, far):
    send(home)
    assert not said_store.PEER_SAID_DIR.exists() or list(said_store.PEER_SAID_DIR.iterdir()) == []


def test_a_message_whose_words_cannot_be_written_down_is_not_sent(home, far, monkeypatch):
    def full(*args, **kwargs):
        raise OSError("disk full")

    monkeypatch.setattr(said_store, "keep", full)
    with pytest.raises(HTTPException) as failed:
        send(home, operator_said_text=WORDS)
    assert failed.value.status_code == 502 and failed.value.detail["code"] == "agent_message_said_not_kept"
    assert far.calls == [] and outbox_store.pending() == []


def test_the_words_are_answered_for_the_kept_time_and_an_hour_longer_and_then_dropped(home):
    said_store.keep("a" * 32, peer="home", to="notes", from_session="ses_sender", text="x", said=WORDS, now=1_000.0)
    assert said_store.read("a" * 32, now=1_000.0 + said_store.RETENTION_SEC)["operator_said_text"] == WORDS
    assert said_store.read("a" * 32, now=1_001.0 + said_store.RETENTION_SEC) is None
    assert said_store.RETENTION_SEC == 73 * 3600
    said_store.keep("b" * 32, peer="home", to="notes", from_session="ses_sender", text="y", said=WORDS,
                    now=2_000.0 + said_store.RETENTION_SEC)
    assert not (said_store.PEER_SAID_DIR / ("a" * 32 + ".json")).exists()


@pytest.mark.parametrize("message_id", ["../peer_outbox/x", "A" * 32, "a" * 31, "", "a" * 32 + ".json"])
def test_an_id_that_is_not_a_message_id_names_no_file(home, message_id):
    assert said_store.read(message_id) is None


# --- behind earlier messages ---------------------------------------------------------------------


def test_a_message_for_a_machine_with_messages_kept_waits_behind_them_without_a_call(home, far):
    far.goes_down()
    send(home, text="first")
    calls = len(far.calls)
    answer = send(home, text="second")
    assert answer["outbox"] is True and answer["reason"] == "peer_unreachable"
    assert len(far.calls) == calls                       # the machine is known to be down: no call is made for it
    assert [e["text"] for e in outbox_store.pending("home")] == ["first", "second"]


def test_a_message_behind_earlier_ones_goes_out_after_them_when_the_machine_is_back(home, far, sender):
    far.goes_down()
    send(home, text="first")
    far.comes_back()
    peer_health_store.update("home", lambda previous: {**previous, "ok": True})   # the watch saw it come back

    async def scenario() -> dict:
        answer = await peer_send.send("home", home, tab="notes", sender="ses_sender", title="tools", text="second")
        await asyncio.gather(*peer_send._flushes)
        return answer

    answer = run(scenario())
    assert (answer["outbox"], answer["reason"]) == (True, "earlier_waiting")
    assert "先に預かった連絡" in answer["message"]
    assert [payload["text"] for payload in far.relayed[1:]] == ["first", "second"]   # [0] was the first, failed, try
    assert outbox_store.pending() == []


def test_a_new_message_does_not_overtake_one_kept_earlier(home, far, sender):
    """The machine answers again before the watch has seen it: the earlier message still goes first."""
    far.goes_down()
    send(home, text="first")
    far.comes_back()
    send(home, text="second")                             # health still says down: it is kept behind the first
    assert far.relayed[1:] == []
    from backend.peers import outbox_flush
    run(outbox_flush.flush_peer("home"))
    assert [payload["text"] for payload in far.relayed[1:]] == ["first", "second"]


def test_kept_messages_of_another_machine_do_not_hold_this_one_back(home, far):
    outbox_store.keep({**kept_entry("a" * 32), "peer": "lab"})
    assert send(home)["delivered"] is True


def test_the_record_of_a_machine_that_failed_a_send_is_updated_at_once(home, far):
    far.goes_down()
    send(home)
    record = json.loads(peer_health_store.PEER_HEALTH_PATH.read_text())["home"]
    assert (record["ok"], record["last_error"]) == (False, "unreachable")
