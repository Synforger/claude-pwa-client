"""Whether a tab that asks to start again with `mode=wait` was asked to close or allowed to by the operator: the door
that starts a tab again (`routes/rollover.py`) refuses a `wait` the tab chose by itself after the notice ahead of the
close, which throws away what it read for the operator and leaves the operator's answer to a session that never read
it.

A `wait` (the next session greets and waits) is for a close the client asked for or the operator allowed:

- The conversation was asked to close: one of its prompts has the client's ask to close (`ROLLOVER_OPENING`, block
  `phase="close"`) at its head, whenever it came. An ask quoted inside another tab's message is not at the head and does
  not count. An ask the watch typed that has not reached the record yet (`rollover.is_ask_typed`) counts too.
- Or the operator's words began the turn in hand (`operator_waiting.turn_prompts`, read with `operator_words_in`, an
  answer to a ticket included), and no notice (`phase="notice"`) was queued into that turn after them. A turn begun by
  the notice, another tab's message or the start of a new conversation is not the operator's.

`mode` is read from the last `mode=` line of the text the next session opens with (`tabs rollover` writes it there, and
so may a tab that calls the door itself). A text with no `mode=` line, and a child tab (its `wait` means "nothing to
carry on" and waits for its parent), are not judged. The record is read only when it is the conversation's that asks,
as `operator_waiting` reads it.

The judgement on rows (`mode_in`, `is_wait_asked`) and the short reading of the record (`wait_asked`) share this file,
as `operator_waiting.py` does. Used by `routes/rollover.py`.
"""
from __future__ import annotations

from collections.abc import Iterable

from backend.jsonl.jsonl_predicates import (
    CLIENT_NOTICE_OPENING, ROLLOVER_OPENING, operator_words_in, rollover_phases_in,
)
from backend.rollover.operator_waiting import is_turn_end, rows_from_the_end, turn_prompts
from backend.routes.agent_messages import entered_text
from backend.terminal.runner import jsonl_path_for_session

#: The mode that the door judges
WAIT = "wait"
#: The error code of the refusal
REFUSED = "rollover_wait_not_asked"
#: The words of the refusal (no `continue` offered: the tab that read a hand-back as a stopping point would take it)
REFUSAL = ("知らせの後に自分から締める時、操作者に頼まれた物を返してから操作者が受けるまでの間と、操作者の答え待ちは区切りでは"
           "ありません。この turn を終えて、操作者の言葉を待ってください。`wait` で締めるのは、締めの頼みが届いた後か、"
           "操作者が締めてよいと言った turn です。")
_ASK_TO_CLOSE = (ROLLOVER_OPENING, "close")
_NOTICE = (CLIENT_NOTICE_OPENING, "notice")


def mode_in(text: str) -> str | None:
    """The mode the text the next session opens with says (`continue` / `wait`), from its last `mode=` line. None
    when it has none."""
    for line in reversed(text.splitlines()):
        key, sign, value = line.strip().partition("=")
        if sign and key == "mode":
            return value.strip()
    return None


def is_wait_asked(rows: Iterable[dict]) -> bool:
    """Whether a `wait` was asked for: an ask to close in the record, or the operator's words began the turn in hand
    and no notice was queued into it after them. `rows`: the whole record's rows from its end (read back only as far as
    the answer needs)."""
    newest_first = iter(rows)
    turn: list[dict] = []
    for row in newest_first:
        if _is_ask_to_close(row):
            return True
        turn.append(row)
        if is_turn_end(row):
            break
    prompts = turn_prompts(turn)
    if prompts and prompts[0][2] and operator_words_in(prompts[0][1]) and not any(
            _NOTICE in rollover_phases_in(text) for _, text, _ in prompts[1:]):
        return True
    return any(_is_ask_to_close(row) for row in newest_first)


def _is_ask_to_close(row: dict) -> bool:
    text = entered_text(row)
    return bool(text) and _ASK_TO_CLOSE in rollover_phases_in(text)


def wait_asked(session_id: str, conversation: str | None) -> bool | None:
    """Whether tab `session_id`, whose conversation `conversation` asks to start again with `wait`, was asked to close
    or allowed by the operator. None when it cannot be told (the record is not this conversation's or cannot be read).
    Blocking (reads the record back from its end, as far as the answer needs)."""
    # Imported here: the watch reads `routes/rollover.py`, which reads this module.
    from backend.rollover.rollover import is_ask_typed  # noqa: PLC0415
    record = jsonl_path_for_session(session_id)
    if record is None or not conversation or record.stem != conversation:
        return None
    if is_ask_typed(record):
        return True
    try:
        return is_wait_asked(rows_from_the_end(record))
    except OSError:
        return None

