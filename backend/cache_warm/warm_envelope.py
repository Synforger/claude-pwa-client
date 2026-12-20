"""The client's message that keeps a quiet tab's prompt cache warm, and how its rows are told apart in a record. Pure.

The first line is the client's own (`CLIENT_NOTICE_OPENING`), so whatever reads the operator's words (the rollover's
count of asks, the operator's last words a message carries) does not take it for them. The claude answers it with the
one word `REPLY` and nothing else. Built by the warm patrol (`warm_patrol.py`); read by the fold of a record
(`sleep/record_facts.py`) and the hooks (`routes/hooks.py`). The screen reads the same opening and tag
(`frontend/src/features/chat/cacheWarm.js`), which a test holds equal.
"""
from __future__ import annotations

from backend.jsonl.jsonl_predicates import CLIENT_NOTICE_OPENING, unwrap_pasted

TAG = "cache-warm"
# The whole answer the claude is asked to give (= anything else is a broken warm).
REPLY = "warm-ok"
_HEAD = f"{CLIENT_NOTICE_OPENING}\n<{TAG} "


def warm_envelope(count: int, times: int) -> str:
    """The message for the `count`-th warm of `times`."""
    return (f'{_HEAD}n="{count}" of="{times}">\n'
            f"This only keeps the prompt cache of this conversation warm. Reply with exactly: {REPLY}\n"
            "Call no tool, start no work and act on nothing earlier in the conversation; it waits for the operator.\n"
            f"</{TAG}>")


def is_warm_prompt(text: object) -> bool:
    """Whether `text` (a prompt as the record holds it) is the warm message."""
    return isinstance(text, str) and unwrap_pasted(text).lstrip().startswith(_HEAD)


def is_warm_reply(text: str) -> bool:
    """Whether the words of an answer are the one word asked for (= blank words, as in a row of thinking, are too)."""
    return text.strip() in ("", REPLY)
