"""The operator's own words in the conversation of a tab, for a write that is made with them: the last thing a person typed there
(`--operator-said`), or a quote of what a person said there (`--operator-quote`). Both are read from the record of the conversation
by the same reader that `tabs send --operator-said` uses, never from what the tab says: the last words are None when the work the
tab is in was not begun by a person's words (a message of another tab, an automatic hand-over) or the record cannot be read, and a
quote is found only when it is part of what a person typed there, of the words another tab carried with `tabs send --operator-said`
(`<operator-said>` in the envelope of a message), or of the words the client carried over a rollover (`<operator-last>` in the
envelope that starts the next conversation, which only the client writes: what is written inside an envelope of another tab, or in
the handover, is made plain and holds no such element). Used by `routes/deck.py`.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from backend.jsonl.jsonl_predicates import AGENT_MESSAGE_TAG, OPERATOR_SAID_TAG, ROLLOVER_TAG, client_blocks_in, operator_words_in
from backend.routes.agent_messages import entered_text, last_operator_text, lines_from_the_end
from backend.routes.operator_last import TAG as OPERATOR_LAST_TAG
from backend.terminal.runner import jsonl_path_for_session

# A quote shorter than this says too little as a part of an utterance: it is found only when it is a whole utterance (「はい」).
MIN_QUOTE_CHARS = 3
_CARRIED_RE = re.compile(rf"<{OPERATOR_SAID_TAG}>\n?(.*?)\n?</{OPERATOR_SAID_TAG}>", re.S)
_LAST_RE = re.compile(rf"<{OPERATOR_LAST_TAG}\b[^>]*>(.*?)</{OPERATOR_LAST_TAG}>", re.S)
_SAID_ELEMENT_RE = re.compile(r'<said at="[^"]*">\n?(.*?)\n?</said>', re.S)


def operator_words_of(tab_id: str) -> str | None:
    """What the operator last typed in the conversation of the tab `tab_id`."""
    return last_operator_text(jsonl_path_for_session(tab_id))


def operator_quote_is_said(tab_id: str, quote: str) -> bool:
    """Whether `quote` is part of the operator's words in the conversation of the tab `tab_id`: of what a person typed there, or
    of the words carried to it by another tab's message. White space is not compared (a line break in the record is a space in a quote).
    A quote shorter than `MIN_QUOTE_CHARS` is found only when it is the whole of an utterance."""
    wanted = _squeezed(quote)
    if not wanted:
        return False
    said = (_squeezed(words) for words in operator_utterances(jsonl_path_for_session(tab_id)))
    if len(wanted) < MIN_QUOTE_CHARS:
        return wanted in set(said)
    return any(wanted in words for words in said)


def operator_utterances(record: Path | None) -> list[str]:
    """Every utterance of the operator in `record`, newest first: each prompt a person typed, each `<operator-said>` another tab's
    message carried (the backend writes it there only after it read it from the sender's own record), and each `<said>` of the
    `<operator-last>` of the envelope of a rollover that started the conversation (the client writes it from the closed conversation's
    record). Only the envelopes at the head of a prompt are read, each by its own tag. [] when it cannot be read."""
    found: list[str] = []
    if record is None:
        return found
    try:
        for raw in lines_from_the_end(record):
            if b'"user"' not in raw and b"queued_command" not in raw:
                continue
            try:
                row = json.loads(raw)
            except ValueError:
                continue
            text = entered_text(row) if isinstance(row, dict) else None
            if not text:
                continue
            blocks, _ = client_blocks_in(text)
            found += [said.group(1) for _, tag, block in blocks if tag == AGENT_MESSAGE_TAG and (said := _CARRIED_RE.search(block))]
            found += [words for _, tag, block in blocks if tag == ROLLOVER_TAG for words in _carried_over_rollover(block)]
            if words := operator_words_in(text):
                found.append(words)
    except OSError:
        return []
    return found


def _carried_over_rollover(block: str) -> list[str]:
    """The words in the `<operator-last>` of the envelope of a rollover that starts a conversation (each `<said>`, with the escaping the
    client puts on a tag-like text taken back)."""
    last = _LAST_RE.search(block)
    return [said.replace("&lt;", "<") for said in _SAID_ELEMENT_RE.findall(last.group(1))] if last else []


def _squeezed(text: str) -> str:
    return " ".join(text.split())
