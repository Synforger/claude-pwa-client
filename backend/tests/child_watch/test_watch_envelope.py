"""The message to a parent about a child that stopped (`child_watch/watch_envelope.py`)."""
from __future__ import annotations

from backend.child_watch.watch_envelope import TAG, USAGE_TAG, child_stopped_envelope, child_usage_envelope
from backend.child_watch.watch_judgement import IDLE, LIMIT
from backend.jsonl.jsonl_predicates import CLIENT_NOTICE_OPENING, is_client_message


def test_the_first_line_is_the_one_of_the_clients_own_notices():
    text = child_stopped_envelope("ses_c", "Build the parser", IDLE)
    assert text.splitlines()[0] == CLIENT_NOTICE_OPENING and is_client_message(text)


def test_the_block_names_the_child_its_title_and_the_reason():
    text = child_stopped_envelope("ses_c", 'Say "hi"\nnow', LIMIT)
    assert f"<{TAG} child=\"ses_c\" title=\"Say 'hi' now\" reason=\"limit\">" in text and text.rstrip().endswith(f"</{TAG}>")


def test_a_limit_says_claude_code_carries_on_by_itself_and_idle_says_it_waits_without_a_report():
    assert "Once the limit is over it is told to carry on" in child_stopped_envelope("c", "t", LIMIT)
    idle = child_stopped_envelope("c", "t", IDLE)
    assert "waiting for input" in idle and "has not reported" in idle and "usage limit" not in idle


def test_a_window_nobody_answered_says_the_turn_is_open_and_where_to_answer_it():
    from backend.child_watch.watch_judgement import PERMISSION
    text = child_stopped_envelope("c", "t", PERMISSION)
    assert 'reason="permission"' in text and "permission window" in text and "five minutes" in text
    assert "waiting for input" not in text


def test_the_notice_of_a_childs_consumption_is_a_client_message_with_its_own_block():
    text = child_usage_envelope("ses_c", 'Say "hi"\nnow', 0.5234, 0.5, 1)
    assert text.splitlines()[0] == CLIENT_NOTICE_OPENING and is_client_message(text)
    assert f"<{USAGE_TAG} child=\"ses_c\" title=\"Say 'hi' now\" used_pct=\"0.52\" line_pct=\"0.5\" step=\"1\">" in text
    assert text.rstrip().endswith(f"</{USAGE_TAG}>")


def test_the_words_of_a_consumption_notice_name_the_step_reached_and_the_next_one():
    first = child_usage_envelope("c", "t", 0.52, 0.5, 1)
    assert ("used as much as 0.52% of one 7-day window of its account, past the line of 0.5% (step 1; the next notice is at "
            "1%). Read the end of its conversation, then let it go on, narrow its work, or stop it.") in first
    third = child_usage_envelope("c", "t", 2.4, 0.5, 3)
    assert 'line_pct="0.5" step="3"' in third and "past the line of 2% (step 3; the next notice is at 4%)" in third
