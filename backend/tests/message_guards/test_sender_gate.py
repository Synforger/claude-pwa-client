"""A tab that takes messages only from named senders (`agent_message_receivers`): what the message doors refuse and let
through, with nothing configured and with a rule. Tmux and claude are not started (= the stand-ins of
`routes/test_agent_messages.py`)."""
from __future__ import annotations

import logging
import sys

import pytest
from fastapi import FastAPI
from starlette.testclient import TestClient

import backend._common.config as config_mod
from backend._common.state import SessionDef
from backend.routes import agent_messages as am
from backend.tests.routes.test_agent_messages import (  # noqa: F401 (= fixtures)
    ACCOUNTS, PEER_ADDRESS, _config, _send, client, tabs, typed)

REFUSAL = "send it to the coordinator tab"
CODE = "agent_message_sender_not_allowed"


def _rule(monkeypatch, tmp_path, senders: list[str], **values) -> None:
    """Only `senders` may write to `ses_receiver`; the machine `other` is a configured peer."""
    _config(monkeypatch, tmp_path, accounts=ACCOUNTS,
            agent_message_peers={"other": {"url": "http://peer.test/", "address": PEER_ADDRESS}},
            agent_message_receivers={"ses_receiver": {"senders": senders, "refusal": REFUSAL}}, **values)


def _relay(from_session: str):
    app = FastAPI()
    app.include_router(am.router)
    return TestClient(app, client=(PEER_ADDRESS, 50000)).post(am.RELAYED_PATH, json={
        "to": "ses_receiver", "from_title": "far", "from_session": from_session, "text": "hello"})


def test_with_nothing_configured_every_tab_may_write(client, tabs, typed):
    assert _send(client).status_code == 200
    assert [sid for sid, _payload in typed] == ["ses_receiver"]


def test_a_sender_that_is_not_named_is_refused_with_where_to_go_and_nothing_is_typed(
        client, tabs, typed, monkeypatch, tmp_path, caplog):
    _rule(monkeypatch, tmp_path, ["ses_idle"])
    with caplog.at_level(logging.INFO):
        r = _send(client)
    assert r.status_code == 403
    detail = r.json()["detail"]
    assert detail["code"] == CODE and detail["message"].endswith(REFUSAL) and detail["params"] == {"reason": REFUSAL}
    assert typed == []
    assert "sender not allowed sender=ses_sender receiver=ses_receiver" in caplog.text


def test_a_refused_sender_neither_wakes_the_receiver_nor_runs_the_message_check(
        client, tabs, typed, monkeypatch, tmp_path):
    ran = tmp_path / "ran"
    script = tmp_path / "check.py"
    script.write_text(f"open({str(ran)!r}, 'w').write('x')\n")
    _rule(monkeypatch, tmp_path, [], agent_message_check=[sys.executable, str(script)])
    woken: list[str] = []

    async def fake_wake(sid):
        woken.append(sid)
        return False

    monkeypatch.setattr(am, "wake_tab", fake_wake)
    assert _send(client).json()["detail"]["code"] == CODE
    assert woken == [] and typed == [] and not ran.exists()


def test_a_named_sender_reaches_the_receiver(client, tabs, typed, monkeypatch, tmp_path):
    _rule(monkeypatch, tmp_path, ["ses_sender"])
    assert _send(client).status_code == 200
    assert [sid for sid, _payload in typed] == ["ses_receiver"]


def test_the_rule_of_one_tab_leaves_the_other_tabs_open(client, tabs, typed, monkeypatch, tmp_path):
    _rule(monkeypatch, tmp_path, [])
    r = _send(client, to="ses_sender", **{"from": "ses_receiver"})
    assert r.status_code == 200


def test_the_receiver_named_by_its_title_is_guarded_too(client, tabs, typed, monkeypatch, tmp_path):
    _rule(monkeypatch, tmp_path, [])
    assert _send(client, to="client work").json()["detail"]["code"] == CODE


def test_a_child_of_the_receiver_may_write_to_it_since_its_report_comes_this_way(
        client, tabs, typed, monkeypatch, tmp_path):
    _rule(monkeypatch, tmp_path, [])
    tabs["ses_child"] = SessionDef(id="ses_child", agent_id="agent_a", title="a child", created_at=0,
                                   child=True, parent_id="ses_receiver")
    assert _send(client, **{"from": "ses_child"}).status_code == 200


@pytest.mark.parametrize("child, parent", [(False, "ses_receiver"), (True, "ses_idle")])
def test_a_fork_of_the_receiver_and_a_child_of_another_tab_are_refused(
        client, tabs, typed, monkeypatch, tmp_path, child, parent):
    _rule(monkeypatch, tmp_path, [])
    tabs["ses_other"] = SessionDef(id="ses_other", agent_id="agent_a", title="other", created_at=0,
                                   child=child, parent_id=parent)
    assert _send(client, **{"from": "ses_other"}).json()["detail"]["code"] == CODE


def test_a_named_tab_of_the_other_machine_reaches_the_receiver(client, tabs, typed, monkeypatch, tmp_path):
    _rule(monkeypatch, tmp_path, ["other:ses_far"])
    assert _relay("ses_far").status_code == 200
    assert [sid for sid, _payload in typed] == ["ses_receiver"]


@pytest.mark.parametrize("senders", [["other:ses_near"], ["ses_far"]])
def test_a_tab_of_the_other_machine_that_is_not_named_with_its_machine_is_refused(
        client, tabs, typed, monkeypatch, tmp_path, senders):
    _rule(monkeypatch, tmp_path, senders)
    r = _relay("ses_far")
    assert r.status_code == 403 and r.json()["detail"]["code"] == CODE
    assert typed == []


@pytest.mark.parametrize("value", [["ses_receiver"], {"ses_receiver": []}, {"ses_receiver": {"senders": "ses_a"}},
                                   {"ses_receiver": {"senders": [1]}}])
def test_a_miswritten_rule_guards_nothing_and_the_start_check_says_so(monkeypatch, tmp_path, caplog, value):
    _config(monkeypatch, tmp_path, agent_message_receivers=value)
    assert config_mod.AGENT_MESSAGE_RECEIVERS == {}
    with caplog.at_level(logging.WARNING):
        config_mod.validate_runtime_paths()
    assert "config.agent_message_receivers" in caplog.text


def test_a_refusal_that_is_no_text_keeps_the_rule(monkeypatch, tmp_path):
    _config(monkeypatch, tmp_path, agent_message_receivers={"ses_a": {"senders": ["ses_b"], "refusal": 3}})
    assert config_mod.AGENT_MESSAGE_RECEIVERS == {"ses_a": {"senders": ["ses_b"], "refusal": ""}}
