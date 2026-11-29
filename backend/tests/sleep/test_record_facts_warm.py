"""What the rows of a record say to the warm of a quiet tab (`sleep/record_facts.py`): when the conversation last
called the API, how its last turn ended, the warms of the quiet spell, a broken warm, and a warm's turn that a limit
or an API error ended without booking a carry-on."""
from __future__ import annotations

from backend.cache_warm.warm_envelope import warm_envelope
from backend.sleep.record_facts import RecordFacts, fold_row

T0 = "2026-11-30T05:00:00+00:00"
T1 = "2026-11-30T05:55:00+00:00"


def _prompt(text: str = "go on", origin: str = "human") -> dict:
    return {"type": "user", "origin": {"kind": origin}, "message": {"content": text}, "timestamp": T0}


def _answer(text: str = "done", *, stop: str | None = "end_turn", usage: bool = True, tool: str | None = None,
            at: str = T0) -> dict:
    content = [{"type": "text", "text": text}] if tool is None else [{"type": "tool_use", "id": "t", "name": tool,
                                                                         "input": {}}]
    message = {"content": content, "stop_reason": stop}
    if usage:
        message["usage"] = {"input_tokens": 3, "cache_read_input_tokens": 90_000}
    return {"type": "assistant", "message": message, "timestamp": at}


def _thinking() -> dict:
    return {"type": "assistant", "message": {"content": [{"type": "thinking", "thinking": ""}], "stop_reason": None,
                                             "usage": {"input_tokens": 1}}, "timestamp": T1}


def _queued() -> dict:
    return {"type": "attachment", "attachment": {"type": "queued_command", "commandMode": "prompt",
                                                  "origin": {"kind": "human"}, "prompt": "later"}}


def _limit_row() -> dict:
    return {"type": "assistant", "isApiErrorMessage": True, "error": "rate_limit", "timestamp": T1,
            "message": {"content": [{"type": "text", "text": "You've hit your limit · resets 2am"}]}}


def _error_row() -> dict:
    return {"type": "assistant", "isApiErrorMessage": True, "error": "server_error", "apiError": "overloaded_error",
            "timestamp": T1, "message": {"content": [{"type": "text", "text": "API Error: overloaded"}]}}


def _fold(*rows: object) -> RecordFacts:
    facts = RecordFacts()
    for row in rows:
        fold_row(facts, row)
    return facts


def test_the_last_answer_with_usage_is_when_the_api_was_last_called():
    facts = _fold(_prompt(), _answer(at=T0), {"type": "system", "subtype": "informational", "content": "x",
                                              "timestamp": T1})
    assert facts.last_answer_at is not None
    assert facts.last_row_at > facts.last_answer_at          # a row without usage does not move the cache's age


def test_an_answer_without_usage_does_not_move_the_cache_s_age():
    assert _fold(_prompt(), _answer(usage=False)).last_answer_at is None


def test_a_turn_ends_clean_only_at_an_end_of_turn():
    assert _fold(_prompt(), _answer()).last_turn_clean
    assert not _fold(_prompt(), _answer(stop="max_tokens")).last_turn_clean
    assert not _fold(_prompt(), _answer(stop="tool_use", tool="Bash")).last_turn_clean
    assert not _fold(_prompt(), _answer(), _prompt("[Request interrupted by user]")).last_turn_clean
    assert not _fold(_prompt(), _error_row()).last_turn_clean


def test_warms_count_until_a_row_that_is_not_one():
    warm = _prompt(warm_envelope(1, 4))
    facts = _fold(_prompt(), _answer(), warm, _thinking(), _answer("warm-ok", at=T1), _prompt(warm_envelope(2, 4)),
                  _answer("warm-ok", at=T1))
    assert (facts.warm_count, facts.warm_broken, facts.last_turn_clean) == (2, False, True)
    assert _fold(warm, _answer("warm-ok"), _prompt("hello")).warm_count == 0
    assert _fold(warm, _answer("warm-ok"), _prompt("<task-notification>done</task-notification>",
                                                   origin="task-notification")).warm_count == 0


def test_a_prompt_queued_while_the_warm_answers_ends_its_turn():
    facts = _fold(_prompt(warm_envelope(1, 4)), _queued(), _answer("Here is what you asked for"))
    assert (facts.warm_count, facts.warm_turn_open, facts.warm_broken) == (0, False, False)


def test_a_warm_that_calls_a_tool_or_says_other_words_breaks_and_stays_broken():
    warm = _prompt(warm_envelope(1, 4))
    assert _fold(warm, _answer(tool="Bash", stop="tool_use")).warm_broken
    assert _fold(warm, _answer("了解です。続きをやります")).warm_broken
    assert _fold(warm, _answer("Sure"), _prompt("hello"), _answer()).warm_broken      # kept for the conversation


def test_what_broke_a_warm_first_is_kept_for_the_log():
    warm = _prompt(warm_envelope(1, 4))
    assert _fold(warm, _answer(tool="Bash", stop="tool_use")).warm_broke_by == "tool=Bash"
    assert _fold(warm, _answer("了解です。\n続きを やります")).warm_broke_by == "reply=了解です。 続きを やります"
    assert _fold(warm, _answer("Sure"), _answer(tool="Bash", stop="tool_use")).warm_broke_by == "reply=Sure"
    assert _fold(warm, _answer("x" * 60)).warm_broke_by == "reply=" + "x" * 40
    assert _fold(warm, _answer("warm-ok")).warm_broke_by == ""


def test_a_limit_inside_a_warm_s_turn_books_no_carry_on():
    facts = _fold(_prompt(), _answer(), _prompt(warm_envelope(1, 4)), _limit_row())
    assert facts.limit_stop is not None and facts.continuation_owed is None and facts.warm_stopped
    outside = _fold(_prompt(), _limit_row())
    assert outside.continuation_owed is not None and not outside.warm_stopped


def test_an_api_error_inside_a_warm_s_turn_leaves_nothing_to_carry_on():
    facts = _fold(_prompt(), _answer(), _prompt(warm_envelope(1, 4)), _error_row())
    assert facts.error_stop is None and facts.warm_stopped
    assert _fold(_prompt(), _error_row()).error_stop is not None


def test_a_stopped_warm_is_forgotten_by_the_next_prompt():
    facts = _fold(_prompt(warm_envelope(1, 4)), _error_row(), _prompt("hello"))
    assert (facts.warm_stopped, facts.warm_count) == (False, 0)
