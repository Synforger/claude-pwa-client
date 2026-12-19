"""What the sender of a kept message is told by (`peers/outbox_notify.py`): a sender that runs is told at once of every
event; a sender that sleeps or has no claude is told only of a refusal or an expiry, by the messages kept for it."""
from __future__ import annotations

import pytest

from backend.account_hold import hold_mail
from backend.peers import outbox_notice, outbox_notify
from backend.routes import agent_messages as am
from backend.tests.async_run import run
from backend.tests.peers.conftest import kept_entry


@pytest.fixture
def kept(monkeypatch) -> list[tuple[str, str, str | None]]:
    """What is handed to the messages kept for a tab, as (tab id, text, sender)."""
    handed: list[tuple[str, str, str | None]] = []

    async def keep_and_deliver(session_id, text, sender):
        handed.append((session_id, text, sender))
        return {"ok": True, "kept": True}

    monkeypatch.setattr(hold_mail, "keep_and_deliver", keep_and_deliver)
    return handed


def _notify(event: str) -> bool:
    entry = kept_entry("m1")
    return run(outbox_notify.notify_sender(entry, outbox_notice.notice_envelope(event, entry), event))


@pytest.mark.parametrize("event", [outbox_notice.DELIVERED, outbox_notice.REFUSED, outbox_notice.UNCONFIRMED,
                                   outbox_notice.EXPIRED])
def test_a_sender_that_runs_is_typed_the_notice_whatever_became_of_the_message(sender, kept, event):
    assert _notify(event) is True
    assert [tab for tab, _ in sender] == ["ses_sender"] and f'event="{event}"' in sender[0][1] and kept == []


@pytest.mark.parametrize("event", [outbox_notice.REFUSED, outbox_notice.UNCONFIRMED, outbox_notice.EXPIRED])
def test_a_sender_that_sleeps_is_told_that_the_message_did_not_arrive_by_the_kept_messages(sender, kept, monkeypatch,
                                                                                         event):
    monkeypatch.setattr(am, "_tab_running", lambda tab_id: False)
    assert _notify(event) is True
    assert sender == []
    (tab, text, from_tab), = kept
    assert tab == "ses_sender" and from_tab is None and f'event="{event}" to="home:notes"' in text


def test_a_sender_that_sleeps_is_not_told_that_the_message_arrived(sender, kept, monkeypatch, caplog):
    monkeypatch.setattr(am, "_tab_running", lambda tab_id: False)
    with caplog.at_level("INFO"):
        assert _notify(outbox_notice.DELIVERED) is False
    assert sender == [] and kept == [] and "is not running, so it was not told" in caplog.text


@pytest.mark.parametrize("event", [outbox_notice.DELIVERED, outbox_notice.REFUSED, outbox_notice.UNCONFIRMED,
                                   outbox_notice.EXPIRED])
def test_a_sender_that_is_gone_is_told_nothing(sender, kept, isolated_state, event):
    del isolated_state.sessions_meta["ses_sender"]
    assert _notify(event) is False
    assert sender == [] and kept == []
