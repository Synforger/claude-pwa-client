"""The names the screen writes for the agents of a tier id: this machine's table (`agents` of the settings, `display_name`) comes with "your turn" and the list, and the other machine's table
with the rows it gave (`peer_agents`), since an agent id is that machine's own. This process plays both machines, as `test_deck_peer_routes.py` does."""
from __future__ import annotations

from types import SimpleNamespace

import pytest
from starlette.testclient import TestClient

from backend.deck.doors import agent_names, peer_books
from backend.peers import peer_call, peer_health
from backend.tests.deck.deck_env import deck_env, make_tree  # noqa: F401

PEER_ADDRESS = "203.0.113.9"
PEER_URL = "http://company.test:8766"


@pytest.fixture
def machines(deck_env, monkeypatch):
    deck_env.guard.configure(machine_name="home", agent_message_peers={"company": {"url": PEER_URL, "address": PEER_ADDRESS}},
                             agents={"agent_a": {"display_name": "Helper"}, "agent_b": {}, "agent_c": {"display_name": "  "}})
    other = TestClient(deck_env.client.app, client=(PEER_ADDRESS, 50000))

    def call_peer(url, payload, timeout):
        answer = other.get(url.removeprefix(PEER_URL))
        return answer.status_code, answer.json()

    monkeypatch.setattr(peer_call, "_call_peer", call_peer)
    monkeypatch.setattr(peer_health, "tailnet_peers", SimpleNamespace(peer_status=lambda address: {"online": None, "last_seen": None}))
    deck_env.other = other
    return deck_env


def test_the_table_names_each_agent_by_its_display_name_and_by_its_id_in_capitals_when_it_has_none(machines):
    assert agent_names.agent_names() == {"agent_a": "Helper", "agent_b": "AGENT_B", "agent_c": "AGENT_C"}


def test_the_screens_answers_carry_this_machines_name_and_table_and_the_other_machines(machines):
    make_tree(machines)
    for door in ("/deck/operator/your-turn", "/deck/operator/items"):
        answer = machines.screen.get(door).json()
        assert answer["machine"] == "home" and answer["agents"]["agent_a"] == "Helper"
        # the other machine is this app, so its table is the same one: it comes under the machine's name
        assert answer["peer_agents"] == {"company": {"agent_a": "Helper", "agent_b": "AGENT_B", "agent_c": "AGENT_C"}}


def test_the_doors_the_other_machine_reads_give_the_table_too(machines):
    for door in (peer_books.PEER_YOUR_TURN_PATH, peer_books.PEER_ITEMS_PATH):
        assert machines.other.get(door).json()["agents"]["agent_a"] == "Helper"


def test_a_table_the_other_machine_gave_is_read_as_far_as_it_is_well_formed():
    assert agent_names.table_of({"a": " Scout ", "b": "", "c": 3, 4: "x"}) == {"a": "Scout"}
    assert agent_names.table_of(None) == agent_names.table_of(["a"]) == {}
