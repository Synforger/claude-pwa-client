"""The warm's message (`cache_warm/warm_envelope.py`): its form, how its rows are told apart, and the same opening,
tag and word on the screen's side (`frontend/src/features/chat/cacheWarm.js`)."""
from __future__ import annotations

from pathlib import Path

from backend.cache_warm.warm_envelope import REPLY, TAG, is_warm_prompt, is_warm_reply, warm_envelope
from backend.jsonl.jsonl_predicates import CLIENT_NOTICE_OPENING, is_client_message

ROOT = Path(__file__).resolve().parents[3]


def test_the_message_is_a_client_notice_that_asks_for_one_word_and_no_tool():
    text = warm_envelope(2, 4)
    assert text.startswith(f'{CLIENT_NOTICE_OPENING}\n<cache-warm n="2" of="4">\n') and text.endswith("</cache-warm>")
    assert f"Reply with exactly: {REPLY}" in text and "Call no tool" in text
    assert is_client_message(text)                     # not taken for the operator's words


def test_its_rows_are_told_apart():
    assert is_warm_prompt(warm_envelope(1, 4))
    assert is_warm_prompt("\n\n" + warm_envelope(1, 4))
    assert not is_warm_prompt(f"{CLIENT_NOTICE_OPENING}\n<limit-resume account=\"p\">\ngo on\n</limit-resume>")
    assert not is_warm_prompt("warm-ok") and not is_warm_prompt(None)
    assert is_warm_reply(" warm-ok\n") and is_warm_reply("") and not is_warm_reply("warm-ok, and I will go on")


def test_the_screen_reads_the_same_tag_and_word():
    source = (ROOT / "frontend/src/features/chat/cacheWarm.js").read_text()
    assert f"CACHE_WARM_TAG = '{TAG}'" in source and f"CACHE_WARM_REPLY = '{REPLY}'" in source
    assert "import { CLIENT_NOTICE_OPENING } from './agentMessage.js'" in source
