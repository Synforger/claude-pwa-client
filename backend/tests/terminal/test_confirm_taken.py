"""What counts as a typed message being taken (`terminal/confirm.py` `wait_body_row`): the row of a prompt, or the row of
its queueing while Claude answers, that carries the message's own tag line and words (not the row of another message,
nor of a person's words); and what counts as the text itself (`wait_text_row`). The rows are shaped as Claude Code
writes them."""
from __future__ import annotations

import json

from backend.terminal import confirm
from backend.tests.async_run import run

MESSAGE = ("Message from another session, relayed by the client (the operator did not type this):\n"
           "<agent-message from=\"x\" session=\"ses_x\">\nPlease look.\n</agent-message>")
ENVELOPE = "Tab opened by the client for its tier (the operator did not type this):\n<tab-open>\ntier=normal\n</tab-open>"
WAIT_SEC = 0.3


def _row(**fields) -> str:
    return json.dumps(fields) + "\n"


def _prompt(text: str) -> str:
    return _row(type="user", message={"role": "user", "content": text}, uuid="u1")


def _enqueue(content: str) -> str:
    return _row(type="queue-operation", operation="enqueue", timestamp="2026-11-09T10:18:20.886Z", content=content)


def _taken(record, initial_pos: int, text: str = MESSAGE) -> bool:
    return run(confirm.wait_body_row(record, initial_pos, WAIT_SEC, text))


def test_a_prompt_row_after_the_typing_is_taken(tmp_path):
    record = tmp_path / "r.jsonl"
    record.write_text(_prompt(MESSAGE))
    assert _taken(record, 0) is True


def test_a_text_queued_while_claude_answers_is_taken(tmp_path):
    record = tmp_path / "r.jsonl"
    record.write_text(_enqueue(f"<pasted_content id=\"cc3c\">\n{MESSAGE}\n</pasted_content id=\"cc3c\">"))
    assert _taken(record, 0) is True


def test_another_queued_text_is_not_this_one(tmp_path):
    record = tmp_path / "r.jsonl"
    record.write_text(_enqueue("<task-notification>\n<task-id>b1</task-id>\n</task-notification>"))
    assert _taken(record, 0) is False


def test_rows_written_before_the_typing_do_not_count(tmp_path):
    record = tmp_path / "r.jsonl"
    before = _prompt("earlier words") + _enqueue(MESSAGE)
    record.write_text(before)
    assert _taken(record, len(before.encode())) is False


def test_the_words_of_a_person_typed_at_the_same_time_are_not_the_message(tmp_path):
    record = tmp_path / "r.jsonl"
    record.write_text(_prompt("please look at the build too"))
    assert _taken(record, 0) is False


def test_a_message_of_the_same_kind_with_other_words_is_not_taken(tmp_path):
    record = tmp_path / "r.jsonl"
    record.write_text(_prompt(MESSAGE.replace("Please look.", "Cancel it.")))
    assert _taken(record, 0) is False


def test_the_same_words_from_another_sender_are_not_taken(tmp_path):
    # Two senders can send the same words; the tag line (the sender) tells them apart.
    record = tmp_path / "r.jsonl"
    record.write_text(_prompt(MESSAGE.replace('from="x"', 'from="other"')) + _enqueue(MESSAGE.replace('from="x"', 'from="other"')))
    assert _taken(record, 0) is False


def test_nothing_written_is_not_taken(tmp_path):
    record = tmp_path / "r.jsonl"
    record.write_text("")
    assert _taken(record, 0) is False


def test_a_record_that_is_bound_later_is_read_from_its_start(tmp_path):
    # A conversation that has not begun has no record when the text is typed: it is the record bound meanwhile that is read.
    record = tmp_path / "r.jsonl"
    record.write_text(_prompt(MESSAGE))
    bound = iter([None, None, record])
    assert run(confirm.wait_body_row(None, 0, WAIT_SEC, MESSAGE, follow=lambda: next(bound, record))) is True


def test_nothing_is_read_while_no_record_is_bound(tmp_path):
    assert run(confirm.wait_body_row(None, 0, 0.05, MESSAGE, follow=lambda: None)) is False


def _text_row_seen(record, text: str = MESSAGE) -> bool:
    return run(confirm.wait_text_row(record, 0, WAIT_SEC, text, follow=lambda: record))


def test_the_row_of_the_text_itself_is_seen(tmp_path):
    record = tmp_path / "r.jsonl"
    record.write_text(_prompt(MESSAGE))
    assert _text_row_seen(record) is True


def test_the_row_of_a_tier_tabs_envelope_is_not_the_text(tmp_path):
    # A tier tab's conversation starts with the envelope's row, which is a prompt but not the message.
    record = tmp_path / "r.jsonl"
    record.write_text(_prompt(ENVELOPE))
    assert _text_row_seen(record) is False
    assert _taken(record, 0) is False


def test_the_text_queued_while_claude_answers_is_seen(tmp_path):
    record = tmp_path / "r.jsonl"
    record.write_text(_enqueue(MESSAGE))
    assert _text_row_seen(record) is True


def test_a_text_row_in_a_record_bound_later_is_seen(tmp_path):
    record = tmp_path / "r.jsonl"
    record.write_text(_prompt(MESSAGE))
    assert run(confirm.wait_text_row(None, 0, WAIT_SEC, MESSAGE, follow=lambda: record)) is True


# --- typed_body_row: the words of a message without its envelope, after a position and a time ---

def _message(words: str, opening: str = "Message from another session, relayed by the client (the operator did not type this):") -> str:
    return f'{opening}\n<agent-message from="x" session="ses_x">\n{words}\n</agent-message>'


def _stamped(text: str, stamp: str, kind: str = "user") -> str:
    if kind == "queue":
        return _row(type="queue-operation", operation="enqueue", timestamp=stamp, content=text)
    return _row(type="user", message={"role": "user", "content": text}, timestamp=stamp)


AT = 1_800_000_000.0                                    # 2027-01-15T08:00:00Z
BEFORE, AFTER = "2027-01-15T07:59:59.000Z", "2027-01-15T08:00:01.000Z"


def test_a_row_of_the_same_words_after_the_position_and_the_time_is_found(tmp_path):
    record = tmp_path / "r.jsonl"
    record.write_text(_stamped(_message("build the parser please"), AFTER))
    assert confirm.typed_body_row(record, 0, AT, _message("build the parser please")) is True


def test_a_message_of_the_same_kind_with_other_words_is_not_the_message(tmp_path):
    record = tmp_path / "r.jsonl"
    record.write_text(_stamped(_message("cancel the build now"), AFTER))
    assert confirm.typed_body_row(record, 0, AT, _message("build the parser please")) is False


def test_a_row_before_the_position_or_before_the_time_is_not_found(tmp_path):
    record = tmp_path / "r.jsonl"
    old = _stamped(_message("build the parser please"), AFTER)
    record.write_text(old)
    assert confirm.typed_body_row(record, len(old.encode()), AT, _message("build the parser please")) is False
    record.write_text(_stamped(_message("build the parser please"), BEFORE))
    assert confirm.typed_body_row(record, 0, AT, _message("build the parser please")) is False


def test_the_queueing_of_the_message_is_found_too(tmp_path):
    record = tmp_path / "r.jsonl"
    record.write_text(_stamped(_message("build the parser please"), AFTER, kind="queue"))
    assert confirm.typed_body_row(record, 0, AT, _message("build the parser please")) is True


def test_a_missing_record_finds_nothing(tmp_path):
    assert confirm.typed_body_row(tmp_path / "none.jsonl", 0, AT, _message("x")) is False


def test_a_row_of_a_tool_result_or_a_side_conversation_is_not_a_prompt(tmp_path):
    record = tmp_path / "r.jsonl"
    side = json.dumps({"type": "user", "isSidechain": True, "message": {"role": "user", "content": _message("hello there")},
                       "timestamp": AFTER}) + "\n"
    record.write_text(side)
    assert confirm.typed_body_row(record, 0, AT, _message("hello there")) is False
