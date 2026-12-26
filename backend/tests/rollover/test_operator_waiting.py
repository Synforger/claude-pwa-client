"""Tests of the reading of what the operator left for a tab (`backend/rollover/operator_waiting.py`): the end of a turn,
the prompts not answered, the words on their way, and the one reading of the operator's words that the envelope of a
rollover, `--operator-said` and the watch share."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import pytest

import backend.rollover.rollover as watch
from backend.tests.ticket_answer_sample import ticket_answer_envelope
from backend.rollover import operator_waiting as ow
from backend.routes import operator_last as ol
from backend.routes.agent_messages import last_operator_text
from backend.tests.rollover.test_rollover_operator_waiting import CLOSE, RELAYED, _prompt, _queued, _result, _wrote


def _record(tmp_path: Path, rows: list[dict]) -> Path:
    path = tmp_path / "r.jsonl"
    path.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")
    return path


def _seconds(at: str) -> float:
    return datetime.fromisoformat(f"2026-12-08T{at}+00:00").astimezone(timezone.utc).timestamp()


@pytest.mark.parametrize("row, ends", [
    (_wrote("done", "14:00:00", stop="end_turn"), True),
    (_wrote("done", "14:00:00", stop="stop_sequence"), True),
    (_wrote("journal を書きます", "14:00:00"), False),                                   # the words before a tool
    (_wrote("API Error", "14:00:00", stop="stop_sequence", isApiErrorMessage=True), False),
    (_wrote("sub-agent", "14:00:00", stop="end_turn", isSidechain=True), False),
    ({"type": "assistant", "message": {"model": "<synthetic>", "stop_reason": "stop_sequence", "content": []}}, False),
    (_prompt("[Request interrupted by user]", "14:00:00"), True),                       # a voice or the stop button
    (_prompt("[Request interrupted by user for tool use]", "14:00:00"), True),
])
def test_what_ends_a_turn(row, ends):
    assert ow.is_turn_end(row) is ends


def test_the_prompt_that_began_the_turn_is_left_out_and_what_was_queued_in_it_is_counted():
    rows = [_wrote("済み", "13:00:00", stop="end_turn"), _prompt("締めて", "14:00:00"), _queued("あと 1 つ", "14:01:00"),
            _queued(RELAYED, "14:02:00"), _wrote("書きます", "14:03:00")]
    assert ow.unanswered_in(reversed(rows)) == [("2026-12-08T14:01:00.000Z", "あと 1 つ")]


def test_a_turn_begun_by_an_envelope_with_the_operator_s_words_after_it_counts_them():
    rows = [_prompt("[Request interrupted by user]", "14:00:00"), _prompt(f"{CLOSE} [voice] 待って", "14:00:01"),
            _wrote("締めます", "14:00:05")]
    assert [words for _, words in ow.unanswered_in(reversed(rows))] == ["[voice] 待って"]


def test_a_record_without_an_end_of_a_turn_begins_its_turn_at_its_first_prompt():
    rows = [_prompt(CLOSE, "14:00:00"), _queued("待って", "14:01:00"), _queued("やっぱりいい", "14:02:00")]
    assert [words for _, words in ow.unanswered_in(reversed(rows))] == ["待って", "やっぱりいい"]


@pytest.mark.parametrize("rows, on_its_way", [
    ([_prompt("ビルドして", "14:00:00"), _wrote("書きます", "14:05:00")], True),
    ([_prompt("ビルドして", "14:00:00"), _queued("待って", "14:10:01")], False),                 # it reached the record
    ([_prompt("ビルドして", "14:00:00"), _prompt("[Request interrupted by user]", "14:10:01")], False),  # dropped
    ([_prompt("ビルドして", "14:00:00"), _queued(RELAYED, "14:10:01")], True),                  # not the operator's
    ([_prompt(CLOSE, "14:10:30")], False),                          # a conversation begun after the send
], ids=["queued", "arrived", "interrupted", "another-tab-after", "newer-conversation"])
def test_words_typed_into_a_turn_are_on_their_way_until_a_newer_row_settles_them(rows, on_its_way):
    assert ow.is_send_on_its_way(reversed(rows), _seconds("14:10:00")) is on_its_way


def test_the_refusal_when_only_a_send_is_on_its_way():
    message = ow.refusal(ow.OperatorWaiting([], 1, True), is_asked_again=False)
    assert message.startswith("操作者の発話が届く途中です。締めを止めて、この会話で答えて turn を返してください。")


def test_the_refusal_says_whether_the_ask_to_close_comes_again():
    waiting = ow.OperatorWaiting([], 1, True)
    again, not_again = (ow.refusal(waiting, is_asked_again=again) for again in (True, False))
    assert "client が締めの頼みをもう一度送ります" in again and "次の言葉を待たずに締めの続きへ戻ってください" in again
    assert "もう一度届くことはありません" in not_again and "もう一度送ります" not in not_again


@pytest.mark.parametrize("text, words, last", [
    (f"{CLOSE} [voice] 待って", "[voice] 待って", "[voice] 待って"),
    (ticket_answer_envelope("home-261208-05", "B で"), "B で", "B で"),
    ("<bash-input>ls</bash-input>", None, "前の発話"),       # a command does not begin a turn: the search goes on
    (RELAYED, None, None),                                   # another tab's message began the turn
])
def test_the_envelope_the_operator_said_and_the_watch_read_the_operator_s_words_alike(tmp_path, text, words, last):
    """`operator_last.operator_words`, `agent_messages.last_operator_text` and the watch's `_decisive` read one prompt
    the same way (`jsonl_predicates.operator_words_in`)."""
    row = _prompt(text, "14:00:00")
    record = _record(tmp_path, [_prompt("前の発話", "13:00:00"), _wrote("済み", "13:30:00", stop="end_turn"), row])
    assert [said for _, said in ol.operator_words(record)][-1:] == [words or "前の発話"]
    assert last_operator_text(record) == last
    assert (watch._decisive(json.dumps(row).encode()) == "operator") is (words is not None)
