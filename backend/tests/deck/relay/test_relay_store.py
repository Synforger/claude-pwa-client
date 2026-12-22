"""The calls this machine carried to the other machine, written down for it to ask back (`backend/deck/relay/relay_store.py`)."""
from __future__ import annotations

import uuid

from backend.deck.relay import relay_store
from backend.deck.relay.relay_store import ANSWER_FIELDS
from backend.deck.relay.relay_take import answer_for

CALL = {"book": "personal", "method": "POST", "path": "/deck/items", "query": {}, "body": {"tab": "ses_deck"}, "caller": {"tab": "ses_deck", "tier": "a:t", "machine": "company"},
        "operator_words": {"kind": "said", "text": "go ahead"}}


def test_a_call_written_down_is_answered_back_for_the_machine_it_was_written_for_only_and_within_an_hour(isolated_state):
    relay_id = uuid.uuid4().hex
    relay_store.keep(relay_id, peer="home", call=CALL)
    written = relay_store.read(relay_id)
    assert answer_for("home", relay_id) == {field: written[field] for field in ANSWER_FIELDS} and answer_for("elsewhere", relay_id) is None
    assert relay_store.read(relay_id, now=written["at"] + relay_store.RETENTION_SEC) is not None
    assert relay_store.read(relay_id, now=written["at"] + relay_store.RETENTION_SEC + 1) is None
    assert {field for field in ANSWER_FIELDS} == {"relay_id", "book", "method", "path", "query", "body", "caller", "operator_words"}


def test_a_row_of_a_call_that_never_left_is_dropped_and_an_id_that_is_not_one_names_no_file(isolated_state):
    relay_id = uuid.uuid4().hex
    relay_store.keep(relay_id, peer="home", call=CALL)
    relay_store.forget(relay_id)
    assert relay_store.read(relay_id) is None
    for odd in ("../peer_health", "short", "G" * 32, ""):
        assert relay_store.read(odd) is None and not relay_store.is_relay_id(odd)
        relay_store.forget(odd)
    assert answer_for("home", "x") is None


def test_old_rows_go_when_a_new_one_is_written(isolated_state):
    old, new = uuid.uuid4().hex, uuid.uuid4().hex
    relay_store.keep(old, peer="home", call=CALL, now=1.0)
    relay_store.keep(new, peer="home", call=CALL, now=1.0 + relay_store.RETENTION_SEC + 5)
    assert not (relay_store.relayed_dir() / f"{old}.json").exists() and (relay_store.relayed_dir() / f"{new}.json").exists()
