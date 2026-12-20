"""The changes of Deck that every tab is told once: the declaration file is read, a running tab is sent the note (and a sleeping tab is not woken), a tab that was asleep reads it
once when it starts (`tabs deck mine`), the other machine is told through its door and told once, what the other machine tells is kept and told to this machine's running tabs, and what was
told is kept in a file of the state so that a restart does not say it again."""
from __future__ import annotations

import asyncio
import json
from types import SimpleNamespace

import pytest

from backend._common import paths
from backend._common.state import SessionDef
from backend.deck.doors import change_notice
from backend.deck.rules.change_notes import ChangeNote, change_text, parse_changes

NOTE = {"id": "2026-01-01-one", "title": "one thing", "what": "it changed", "do": "do this"}


@pytest.fixture
def world(isolated_state, tmp_path, monkeypatch):
    """Two tabs (`a` runs, `b` sleeps) and a child, a declaration with one note, and a state file in a temporary folder."""
    for tab_id, parent, child in (("a", None, False), ("b", None, False), ("c", "a", True)):
        isolated_state.sessions_meta[tab_id] = SessionDef(id=tab_id, agent_id="x", title=tab_id, created_at=0, parent_id=parent, child=child)
    declaration = tmp_path / "deck_changes.json"
    declaration.write_text(json.dumps({"changes": [NOTE]}), encoding="utf-8")
    monkeypatch.setattr(change_notice, "DECLARATION_PATH", declaration)
    monkeypatch.setattr(paths, "DATA_DIR", tmp_path / "data")
    sent: list[tuple[str, str]] = []

    async def deliver(tab_id: str, text: str) -> dict:
        sent.append((tab_id, text))
        return {"ok": True}

    calls: list[tuple[str, str, dict]] = []

    async def call(name, peer, path, payload=None, timeout=0):
        calls.append((name, path, payload))
        return SimpleNamespace(answered=True, status=200)

    return SimpleNamespace(sent=sent, calls=calls, deliver=deliver, call=call, running=lambda tab_id: tab_id == "a", declaration=declaration)


def _announce(world, peers=None) -> int:
    return asyncio.run(change_notice.announce(running=world.running, deliver=world.deliver, peers=peers or {}, call=world.call))


def test_the_declaration_the_repo_ships_is_read_and_each_note_says_what_changed_and_what_the_tab_does() -> None:
    notes = parse_changes(change_notice.REPO_DECLARATION_PATH.read_text(encoding="utf-8"))
    assert notes and all(note.what and note.do and note.title for note in notes)
    assert len({note.id for note in notes}) == len(notes)


@pytest.mark.parametrize("text", ['{"changes": 3}', '[]', json.dumps({"changes": [{**NOTE, "do": " "}]}), json.dumps({"changes": [NOTE, NOTE]})])
def test_a_declaration_that_is_not_one_is_refused(text) -> None:
    with pytest.raises(ValueError):
        parse_changes(text)


def test_a_running_tab_is_sent_the_note_once_and_a_sleeping_tab_or_a_child_is_not_woken(world) -> None:
    assert _announce(world) == 1
    assert [tab_id for tab_id, _ in world.sent] == ["a"]
    assert "Deck が変わりました: one thing" in world.sent[0][1] and "何が変わったか: it changed" in world.sent[0][1] and "あなたがする事: do this" in world.sent[0][1]
    assert _announce(world) == 0 and len(world.sent) == 1


def test_a_tab_that_slept_reads_the_note_once_when_it_starts_and_a_child_reads_none(world) -> None:
    _announce(world)
    assert [note.id for note in change_notice.unread_for("b")] == [NOTE["id"]]
    assert change_notice.unread_for("b") == [] and change_notice.unread_for("a") == [] and change_notice.unread_for("c") == []
    assert change_notice.unread_for("nobody") == []


def test_what_was_told_is_kept_in_the_state_so_that_a_restart_says_nothing_again_and_a_new_note_is_told(world) -> None:
    _announce(world)
    world.declaration.write_text(json.dumps({"changes": [NOTE, {**NOTE, "id": "2026-01-02-two"}]}), encoding="utf-8")
    assert _announce(world) == 1 and world.sent[-1][1].count("2026-01-02-two") == 1


def test_the_other_machine_is_told_once_and_a_machine_that_did_not_answer_is_told_again(world) -> None:
    peers = {"other": {"url": "http://other"}}
    _announce(world, peers)
    _announce(world, peers)
    assert [(name, path) for name, path, _ in world.calls] == [("other", change_notice.PEER_PATH)] and world.calls[0][2] == NOTE

    async def silent(name, peer, path, payload=None, timeout=0):
        world.calls.append((name, path, payload))
        return SimpleNamespace(answered=False, status=None)

    world.declaration.write_text(json.dumps({"changes": [{**NOTE, "id": "2026-01-03-three"}]}), encoding="utf-8")
    asyncio.run(change_notice.announce(running=world.running, deliver=world.deliver, peers=peers, call=silent))
    asyncio.run(change_notice.announce(running=world.running, deliver=world.deliver, peers=peers, call=silent))
    assert sum(1 for _, _, payload in world.calls if payload["id"] == "2026-01-03-three") == 2


def test_a_note_the_other_machine_tells_is_kept_told_to_the_running_tabs_and_read_by_the_others(world) -> None:
    other = {"id": "from-the-other", "title": "t", "what": "w", "do": "d"}
    assert asyncio.run(change_notice.receive(other, running=world.running, deliver=world.deliver)) == 1
    assert asyncio.run(change_notice.receive(other, running=world.running, deliver=world.deliver)) == 0
    assert "from-the-other" in world.sent[0][1]
    assert "from-the-other" in [note.id for note in change_notice.unread_for("b")]
    with pytest.raises(ValueError):
        asyncio.run(change_notice.receive({"id": "x"}, running=world.running, deliver=world.deliver))


def test_a_note_the_other_machine_tells_while_this_one_waits_for_its_answer_is_not_sent_again(world) -> None:
    async def call_that_is_told_back(name, peer, path, payload=None, timeout=0):
        world.calls.append((name, path, payload))
        assert await change_notice.receive(payload, running=world.running, deliver=world.deliver) == 0
        return SimpleNamespace(answered=True, status=200)

    asyncio.run(change_notice.announce(running=world.running, deliver=world.deliver, peers={"other": {}}, call=call_that_is_told_back))
    assert [tab_id for tab_id, _ in world.sent] == ["a"] and len(world.calls) == 1


def test_a_tab_a_note_is_being_sent_to_is_passed_over_by_another_sender_and_by_its_own_start(world) -> None:
    async def both() -> tuple[int, int]:
        begun, go = asyncio.Event(), asyncio.Event()

        async def slow(tab_id: str, text: str) -> None:
            begun.set()
            await go.wait()
            await world.deliver(tab_id, text)

        first = asyncio.create_task(change_notice.announce(running=world.running, deliver=slow, peers={}, call=world.call))
        await begun.wait()
        second = await change_notice.receive(NOTE, running=world.running, deliver=world.deliver)
        assert change_notice.unread_for("a") == []
        go.set()
        return await first, second

    assert asyncio.run(both()) == (1, 0)
    assert [tab_id for tab_id, _ in world.sent] == ["a"]


def test_a_tab_that_starts_and_reads_the_note_while_it_goes_round_is_not_sent_it(world) -> None:
    started: list[str] = ["a"]

    async def deliver(tab_id: str, text: str) -> None:
        await world.deliver(tab_id, text)
        if tab_id == "a":
            started.append("b")
            assert [note.id for note in change_notice.unread_for("b")] == [NOTE["id"]]

    assert asyncio.run(change_notice.announce(running=lambda tab_id: tab_id in started, deliver=deliver, peers={}, call=world.call)) == 1
    assert [tab_id for tab_id, _ in world.sent] == ["a"] and change_notice.unread_for("b") == []


def test_a_tab_a_note_could_not_be_delivered_to_is_told_at_the_next_look(world) -> None:
    async def broken(tab_id: str, text: str) -> None:
        raise RuntimeError("the pane is gone")

    assert asyncio.run(change_notice.announce(running=world.running, deliver=broken, peers={}, call=world.call)) == 0
    assert _announce(world) == 1 and [tab_id for tab_id, _ in world.sent] == ["a"]


def test_the_message_of_a_note_carries_the_change_id_in_its_block() -> None:
    text = change_text(ChangeNote("k", "title", "what", "do"), "OPENING")
    assert text.startswith("OPENING\n") and '<deck-notice kind="changed" change="k">' in text and text.endswith("</deck-notice>")


def test_the_door_the_other_machine_tells_a_note_through_keeps_it_and_refuses_a_note_that_is_not_one(world, monkeypatch) -> None:
    from fastapi import FastAPI
    from starlette.testclient import TestClient

    from backend.routes import deck_peer

    monkeypatch.setattr(deck_peer, "require_peer", lambda request: ("other", {}))
    monkeypatch.setattr(change_notice, "tier_tabs", lambda: [])
    app = FastAPI()
    app.include_router(deck_peer.router)
    with TestClient(app) as client:
        taken = client.post(change_notice.PEER_PATH, json={"id": "k", "title": "t", "what": "w", "do": "d"})
        assert taken.status_code == 200 and taken.json()["ok"] is True and taken.json()["told"] == 0
        refused = client.post(change_notice.PEER_PATH, json={"id": "k"})
        assert refused.status_code == 400 and refused.json()["detail"]["code"] == "deck_change_notice_invalid"
    assert "k" in [note.id for note in change_notice.unread_for("b")]
