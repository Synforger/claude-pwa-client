"""What `tabs` keeps is written whole or not at all, read oldest first, and a file that is not a message is set aside; the
`tabs` command and the backend meet at the folder `cli_spool/` of the data folder."""
from __future__ import annotations

import json

import pytest

from backend._common.paths import DATA_DIR
from backend.cli_spool import spool_judgement, spool_keep, spool_store
from backend.routes import agent_messages as am
from backend.tests.async_run import run
from backend.tests.cli_spool.conftest import CHILD, PARENT, keep_message


def test_the_folder_is_the_one_the_tabs_command_and_the_backend_both_resolve(monkeypatch):
    monkeypatch.undo()
    assert spool_store.SPOOL_DIR == DATA_DIR / "cli_spool" and spool_store.BROKEN_DIR == DATA_DIR / "cli_spool" / "_broken"


def test_a_message_is_written_to_a_temporary_name_and_renamed(spool_folder):
    keep_message(message_id="a" * 32)
    assert sorted(path.name for path in spool_folder.iterdir()) == ["a" * 32 + ".json"]
    (spool_folder / ("b" * 32 + ".json.tmp")).write_text("{half a message", encoding="utf-8")
    assert [message["message_id"] for message in spool_store.pending()] == ["a" * 32]
    assert not (spool_folder / "_broken").exists()


def test_the_messages_are_read_oldest_first(spool_folder):
    keep_message(message_id="b" * 32, age_sec=10)
    keep_message(message_id="a" * 32, age_sec=20)
    keep_message(message_id="c" * 32, age_sec=30)
    assert [message["message_id"] for message in spool_store.pending()] == ["c" * 32, "a" * 32, "b" * 32]


def test_a_file_named_for_another_id_or_missing_a_field_is_set_aside(spool_folder):
    message = keep_message(message_id="a" * 32)
    (spool_folder / ("b" * 32 + ".json")).write_text(json.dumps(message), encoding="utf-8")     # named for another id
    (spool_folder / ("c" * 32 + ".json")).write_text(json.dumps({**message, "message_id": "c" * 32, "kind": "other"}),
                                                     encoding="utf-8")
    assert [kept["message_id"] for kept in spool_store.pending()] == ["a" * 32]
    assert sorted(path.name for path in (spool_folder / "_broken").iterdir()) == ["b" * 32 + ".json", "c" * 32 + ".json"]


def test_looking_for_the_same_message_does_not_move_what_it_cannot_read(spool_folder):
    keep_message(text="same")
    (spool_folder / ("b" * 32 + ".json")).write_text("{", encoding="utf-8")
    assert spool_store.find_same(CHILD, PARENT, "same") is not None and spool_store.find_same(CHILD, PARENT, "other") is None
    assert not (spool_folder / "_broken").exists()


def test_a_message_kept_again_is_not_kept_twice_and_the_sentences_tell_which(spool_folder):
    first = spool_keep.keep_unanswered("send", CHILD, PARENT, "hi", message_id="a" * 32)
    again = spool_keep.keep_unanswered("send", CHILD, PARENT, "hi", message_id="b" * 32)
    assert (first, again) == (spool_keep.KEPT_SENTENCE, spool_keep.ALREADY_KEPT_SENTENCE)
    assert len(spool_store.pending()) == 1


def test_only_ids_and_machine_tabs_are_kept_not_names():
    assert [spool_keep.names_a_tab_by_id(to) for to in
            ("ses_0123456789ab", "home:ses_0123456789ab", "home:client work", "main", "ses_short", "client work")] == [
        True, True, False, False, False, False]


def test_a_file_is_a_message_only_with_every_field_in_its_type():
    message = {"message_id": "a" * 32, "kind": "send", "from": "x", "to": "y", "text": "t", "hands_work": True, "created_at": 1.0}
    assert spool_judgement.is_message(message)
    assert not any(spool_judgement.is_message({**message, **bad}) for bad in (
        {"kind": "ask"}, {"hands_work": "yes"}, {"created_at": "now"}, {"to": ""}, {"text": None}))
    assert not spool_judgement.is_message([message]) and not spool_judgement.is_message({**message, "from": 3})


def test_no_test_of_the_spool_can_start_a_session_in_a_real_tmux():
    with pytest.raises(AssertionError, match="reached a real tmux"):
        run(am.ensure_pty_session_for(CHILD))
