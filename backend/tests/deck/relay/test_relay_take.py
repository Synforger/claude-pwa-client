"""The machine that keeps a book takes a call the other machine carried (`POST /agent-messages/deck/relay`) only from a machine it trusts with the operator's word, for a book it gives, in a
well-formed body, and, for the operator's own call or one that carries the operator's words, only when the other machine says it carried exactly this call (`GET .../relayed/<id>`)."""
from __future__ import annotations

import uuid

from starlette.testclient import TestClient

from backend.deck.relay import relay_store
from backend.tests.deck.deck_env import deck_env, make_tree  # noqa: F401
from backend.tests.deck.relay.two_machines import ADDRESSES, machines  # noqa: F401

RELAY = "/agent-messages/deck/relay"
WORDS = {"kind": "said", "text": "go ahead"}


def _error(response) -> tuple[int, str]:
    return response.status_code, response.json()["detail"]["code"]


def _titles_at_home(env) -> set[str]:
    env.machines.use("home")
    try:
        return {row["title"] for row in env.client.get("/deck/items", params={"tab": "ses_deck", "book": "personal", "state": "all"}).json()["items"]}
    finally:
        env.machines.use("company")


def _call(env, *, book: str = "personal", path: str = "/deck/items", method: str = "POST", words: dict | None = WORDS, tab: str | None = "ses_deck",
          title: str = "Forged", relay_id: str | None = None, kept: bool = False, sender: str = "company") -> tuple:
    """A call as the company's backend would carry it, posted to the home machine's door from the company's address. → (the answer, the body sent)."""
    body = {"relay_id": relay_id or uuid.uuid4().hex, "book": book, "method": method, "path": path, "query": {},
            "body": {"tab": tab or "x", "book": book, "fields": {"level": "goal", "title": title, "owner": "operator", "deadline": "2099-12-31", "deadline_with": "the operator", "due": "2099-12-28",
                                                                  "done_condition": "shipped"}, "operator_said": True},
            "caller": {"tab": tab, "tier": "agent_a:tiers/AP/tiers/Deck" if tab else None, "machine": "company"}, "operator_words": words}
    if kept:
        relay_store.keep(body["relay_id"], peer="home", call=body)
    machines_ = env.machines
    machines_.use("home")
    try:
        return TestClient(env.client.app, client=(ADDRESSES[sender], 50000)).post(RELAY, json=body), body
    finally:
        machines_.use("company")


def test_a_call_that_carries_the_operators_words_is_taken_only_when_the_sender_says_it_carried_exactly_this(machines):
    refused, _ = _call(machines)
    assert _error(refused) == (409, "deck_relay_unverified") and _titles_at_home(machines) == set()

    kept = {"relay_id": uuid.uuid4().hex}
    body_sent = _call(machines, kept=True, relay_id=kept["relay_id"], title="Real")
    assert body_sent[0].status_code == 200, body_sent[0].text
    assert _titles_at_home(machines) == {"Real"}

    # the sentence is changed after the sender wrote it down: not taken, and nothing written
    other = uuid.uuid4().hex
    row = _call(machines, relay_id=other, title="Changed")[1]  # refused: nothing was written down for it yet
    relay_store.keep(other, peer="home", call={**row, "operator_words": {"kind": "said", "text": "something else"}})
    changed, _ = _call(machines, relay_id=other, title="Changed")
    assert _error(changed) == (409, "deck_relay_unverified") and _titles_at_home(machines) == {"Real"}


def test_the_operators_own_call_from_the_screen_is_asked_back_too_and_a_call_for_another_machine_is_not_answered(machines):
    refused, _ = _call(machines, path="/deck/operator/items", words=None, tab=None)
    assert _error(refused) == (409, "deck_relay_unverified")
    asked = TestClient(machines.client.app, client=(ADDRESSES["company"], 50000))
    machines.machines.use("home")
    try:
        unknown = asked.get("/agent-messages/deck/relayed/" + uuid.uuid4().hex)
        assert _error(unknown) == (404, "deck_relay_unknown")
        relay_store.keep("a" * 32, peer="elsewhere", call={"book": "personal"})
        assert _error(asked.get("/agent-messages/deck/relayed/" + "a" * 32)) == (404, "deck_relay_unknown")
        assert _error(TestClient(machines.client.app, client=("198.51.100.1", 50000)).get("/agent-messages/deck/relayed/" + "a" * 32)) == (403, "agent_message_unknown_peer")
    finally:
        machines.machines.use("company")


def test_a_machine_that_is_not_trusted_with_the_operators_word_is_refused_and_nothing_is_written(machines):
    machines.machines.trust_nothing_from("company")
    refused, _ = _call(machines, kept=True, words=None)
    assert _error(refused) == (403, "deck_relay_not_trusted") and _titles_at_home(machines) == set()


def test_a_stranger_a_book_inside_a_boundary_and_a_body_of_another_shape_are_refused(machines):
    stranger, _ = _call(machines, kept=True, sender="home")
    assert _error(stranger) == (403, "agent_message_unknown_peer")
    machines.machines.use("home")
    try:
        (machines.root / "books-home" / "firm.txt").write_text(f"firm {machines.root / 'home' / 'firm.sqlite'} {machines.root / 'home'} firm\n")
    finally:
        machines.machines.use("company")
    inside, _ = _call(machines, kept=True, book="firm")
    assert _error(inside) == (403, "deck_peer_book_not_given")
    # the book the call says it is for is the one it names: a call for `personal` cannot reach the book inside a boundary by its path or its body
    for path in ("/deck/items/firm/1/state", "/deck/proposals/firm/1/decide"):
        sneaky, _ = _call(machines, kept=True, path=path)
        assert _error(sneaky) == (400, "deck_relay_bad_request"), path
    unknown, _ = _call(machines, kept=True, book="nowhere")
    assert _error(unknown) == (403, "deck_peer_book_not_given")
    # the doors of the tabs and of the screen are told apart by the caller; nothing else of the backend is reached
    for path, tab in (("/deck/operator/items", "ses_deck"), ("/deck/items", None), ("/agent-messages/tabs", "ses_deck"), ("/terminal", "ses_deck")):
        bad, _ = _call(machines, kept=True, path=path, tab=tab, words=WORDS if tab else None)
        assert _error(bad) == (400, "deck_relay_bad_request"), path
    odd, body = _call(machines, kept=True)
    assert odd.status_code == 200 and body["caller"]["tab"] == "ses_deck"
    assert _titles_at_home(machines) == {"Forged"}


def test_both_machines_naming_the_other_as_the_keeper_carry_nothing_around_in_a_circle(machines):
    machines.machines.use("home")
    try:
        (machines.root / "books-home" / "personal.txt").write_text(f"personal peer:company {machines.root / 'home'} -\n")
    finally:
        machines.machines.use("company")
    looped = machines.client.post("/deck/items", json={"tab": "ses_deck", "book": "personal", "operator_said": True, "fields": {"level": "goal", "title": "Loop"}})
    assert _error(looped) == (403, "deck_peer_book_not_given")
    assert len(machines.machines.calls_to(RELAY)) == 1
