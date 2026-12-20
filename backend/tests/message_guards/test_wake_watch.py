"""The line the log gets when a sender wakes many tabs at once: written by the message doors, and nothing is stopped."""
from __future__ import annotations

import logging

import pytest
from fastapi import FastAPI
from starlette.testclient import TestClient

from backend._common.state import SessionDef
from backend.message_guards import wake_watch
from backend.message_guards.wake_burst import WakeBurst
from backend.routes import agent_messages as am
from backend.tests.routes.test_agent_messages import (  # noqa: F401 (= fixtures)
    PEER_ADDRESS, _config, _peers, _send, carried, client, tabs, typed)

RECEIVERS = ("ses_receiver", "ses_one", "ses_two", "ses_three")


@pytest.fixture
def four_tabs(tabs, monkeypatch):
    monkeypatch.setattr(wake_watch, "wake_burst", WakeBurst())
    for sid in RECEIVERS[1:]:
        tabs[sid] = SessionDef(id=sid, agent_id="agent_a", title=sid, created_at=0)
    tabs["ses_one"].child, tabs["ses_one"].parent_id = True, "ses_sender"
    return tabs


def _lines(caplog) -> list[str]:
    return [record.getMessage() for record in caplog.records if record.name == wake_watch.logger.name]


def test_a_message_to_a_third_tab_writes_one_line_and_every_message_is_delivered(client, four_tabs, typed, caplog):
    with caplog.at_level(logging.INFO):
        for sid in RECEIVERS[:2]:
            assert _send(client, to=sid).status_code == 200
        assert _lines(caplog) == []
        assert _send(client, to="ses_two").status_code == 200
    assert _lines(caplog) == ["agent message burst: sender=ses_sender tabs=3 window_sec=6 own_children=1 "
                              "receivers=ses_receiver,ses_one,ses_two"]
    assert len(typed) == 3


def test_a_message_that_woke_nobody_is_not_counted(client, four_tabs, typed, caplog, monkeypatch):
    from backend.account_hold import hold_mail
    monkeypatch.setattr(hold_mail, "must_keep", lambda sid: sid == "ses_two")
    monkeypatch.setattr(hold_mail, "no_account_clear", lambda sid: sid == "ses_two")
    monkeypatch.setattr(hold_mail, "tab_kind", lambda sid: "a sleeping tab")
    with caplog.at_level(logging.INFO):
        for sid in RECEIVERS[:3]:
            _send(client, to=sid)
    assert _lines(caplog) == []


def test_a_refused_message_is_not_counted(client, four_tabs, typed, caplog, monkeypatch, tmp_path):
    _config(monkeypatch, tmp_path, agent_message_receivers={"ses_two": {"senders": []}})
    with caplog.at_level(logging.INFO):
        for sid in RECEIVERS[:3]:
            _send(client, to=sid)
    assert _lines(caplog) == []


def test_messages_leaving_for_another_machine_and_arriving_from_it_are_counted(
        client, four_tabs, typed, carried, caplog, monkeypatch, tmp_path):
    _peers(monkeypatch, tmp_path)
    app = FastAPI()
    app.include_router(am.router)
    peer = TestClient(app, client=(PEER_ADDRESS, 50000))
    with caplog.at_level(logging.INFO):
        for to in ("ses_receiver", "ses_two", "home:notes"):
            assert _send(client, to=to).status_code == 200
        for to in RECEIVERS[:3]:
            assert peer.post(am.RELAYED_PATH, json={"to": to, "from_title": "far", "from_session": "ses_far",
                                                    "text": "hello"}).status_code == 200
    assert [line.split()[3] for line in _lines(caplog)] == ["sender=ses_sender", "sender=home:ses_far"]
    assert _lines(caplog)[0].endswith("receivers=ses_receiver,ses_two,home:ses_far")
