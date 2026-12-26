"""Whether the operator waits on a tab that asks to start again: the operator's prompts its conversation has not
answered, and the operator's sends still on their way to it. The door that starts a tab again (`routes/rollover.py`)
refuses while either is there, so that a tab spoken to while it closes answers in this conversation and does not hand
the answer to the next one.

- A prompt is answered once a turn ended after it: an assistant row whose `stop_reason` is not `tool_use`, the end
  `jsonl/session_status.py` reads, or the operator's interrupt (`[Request interrupted by user]`, also
  `… for tool use]`). A voice and the stop button end the turn in hand before their words are typed, and Claude Code
  begins a new turn with those words, which the tab reads first. The row of an API error, a sub-agent's row and a row
  Claude Code writes by itself (model `<synthetic>`) end nothing. The words an agent writes before a tool are a row
  of their own with `stop_reason` `tool_use`, so they answer nothing either.
- The prompt that began the turn in hand is not counted when it holds the operator's words alone, or one answer to a
  ticket with nothing after it: the operator's "close now" (said or answered) is what the turn does. One with another
  client's envelope at its head (an ask to close put back into the input, with a voice's words typed after it) is
  counted, since the tab may read it as the ask it answers.
- The operator's words are read with `jsonl_predicates.operator_words_in`, as the envelope of a rollover and the watch
  read them.
- On their way: the operator's messages kept for the tab's launch or at a permission window
  (`terminal/first_message.py`, `permission_window/window_hold.py`), and words the operator typed into a turn
  (`terminal/routes.py`), which Claude Code writes to the record only at the next end of a tool, until a row of the
  operator or of an interrupt (which drops the queue) is newer than them.

The prompts are read only from the record of the conversation that asks (the id `tabs rollover` sends): right after a
launch or `/clear` the tab's record may still be an older one, whose prompts this conversation never saw.

The judgement on rows (`turn_prompts`, `unanswered_in`, `is_send_on_its_way`) and the reading of the record and the
holds (`operator_waiting`) share this file: the reading is a short pass over them, and the judgement is tested by
itself. Used by `routes/rollover.py`.
"""
from __future__ import annotations

import json
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from backend.jsonl.jsonl_predicates import (
    TICKET_ANSWER_TAG, client_blocks_in, is_client_message, is_sidechain, is_terminal_command, operator_words_in,
    queued_prompt_text,
)
from backend.jsonl.session_status import LineKind, classify_jsonl_line
from backend.permission_window import window_hold
from backend.routes.agent_messages import entered_text, lines_from_the_end
from backend.terminal.first_message import operator_held_count
from backend.terminal.routes import person_queued_at
from backend.terminal.runner import jsonl_path_for_session

#: The model Claude Code writes on an assistant row it made by itself (not an answer of the model)
SYNTHETIC_MODEL = "<synthetic>"
#: The error code of the refusal
REFUSED = "rollover_operator_waiting"
_ANSWER_FIRST = "締めを止めて、この会話で答えて turn を返してください。打ち直しでは直りません。"
#: What comes after the answer: past the line of the close the watch asks once more (`rollover.py`), below it nothing comes
_ASKED_AGAIN = ("この turn を終えると、client が締めの頼みをもう一度送ります。届いたら、操作者がはっきり締めるなと言っていない限り、"
                "操作者の次の言葉を待たずに締めの続きへ戻ってください。")
_NOT_ASKED_AGAIN = ("client から締めの頼みがもう一度届くことはありません。締め直すかは、答えた後に、今締めたら次の session が"
                    "引き継ぎの文だけで続けられるかで決めてください。")
_BEFORE_THE_NEXT_TRY = ("締め直す時は、引き継ぎ (言われた事と次の 1 手) を今に合わせて書き直し、commit する物は commit してから"
                        "打ってください。")


@dataclass(frozen=True)
class OperatorWaiting:
    """What the door reads of a tab: the operator's prompts not answered, oldest first (`(time as the record wrote it,
    words)`), how many of the operator's sends are on their way, and whether the prompts were counted (False = the
    record was not this conversation's or could not be read)."""
    unanswered: list[tuple[str, str]]
    on_the_way: int
    is_counted: bool


def is_turn_end(row: dict) -> bool:
    """Whether a row of the record ends a turn: an end of the model (not an API error, a sub-agent's or a synthetic
    one), or the operator's interrupt."""
    kind = classify_jsonl_line(row)
    if kind is LineKind.INTERRUPT:
        return True
    return (kind is LineKind.END and row.get("isApiErrorMessage") is not True
            and not is_sidechain(row) and (row.get("message") or {}).get("model") != SYNTHETIC_MODEL)


def turn_prompts(rows: Iterable[dict]) -> list[tuple[dict, str, bool]]:
    """The prompts that came in at the terminal after the last end of a turn, oldest first, as `(row, text, whether it
    began the turn in hand)`: the first one that is not queued began it, and what came in during the turn is queued.
    The rows of a command run with `!` are left out. `rows`: the record's rows from its end (read only back to that
    end)."""
    since: list[dict] = []
    for row in rows:
        if is_turn_end(row):
            break
        since.append(row)
    prompts: list[tuple[dict, str, bool]] = []
    is_begun = False
    for row in reversed(since):
        text = entered_text(row)
        if not text or not text.strip() or is_terminal_command(text):
            continue
        begins = not is_begun and queued_prompt_text(row) is None
        is_begun = is_begun or begins
        prompts.append((row, text, begins))
    return prompts


def unanswered_in(rows: Iterable[dict]) -> list[tuple[str, str]]:
    """The operator's prompts after the last end of a turn, oldest first, without the one that began the turn in hand
    when it holds the operator's words alone or one answer to a ticket alone. `rows`: the record's rows from its end
    (read only back to that end)."""
    return [(str(row.get("timestamp") or ""), words) for row, text, begins in turn_prompts(rows)
            if not (begins and _is_the_operator_s_alone(text)) and (words := operator_words_in(text))]


def _is_the_operator_s_alone(text: str) -> bool:
    """Whether a prompt holds nothing but the operator: their words with no envelope, or one answer to a ticket with
    nothing after it."""
    if not is_client_message(text):
        return True
    blocks, rest = client_blocks_in(text)
    return not rest and [tag for _, tag, _ in blocks] == [TICKET_ANSWER_TAG]


def is_send_on_its_way(rows: Iterable[dict], sent_at: float) -> bool:
    """Whether words sent at `sent_at` (unix seconds) have not reached the record: no row of the operator's words or of
    an interrupt is newer, and the record holds a row older than the send (= a record wholly newer is a conversation
    begun after it, which the words never went to). `rows`: the record's rows from its end."""
    for row in rows:
        written_at = _seconds(row.get("timestamp"))
        if written_at is None:
            continue
        if written_at < sent_at:
            return True
        text = entered_text(row)
        if classify_jsonl_line(row) is LineKind.INTERRUPT or (text and operator_words_in(text)):
            return False
    return False


def operator_waiting(session_id: str, conversation: str | None) -> OperatorWaiting:
    """What the operator has left for tab `session_id`, whose conversation `conversation` asks to start again. Blocking
    (reads the record)."""
    kept = operator_held_count(session_id) + window_hold.operator_kept_count(session_id)
    record = jsonl_path_for_session(session_id)
    if record is None or not conversation or record.stem != conversation:
        return OperatorWaiting([], kept, False)
    sent_at = person_queued_at(session_id)
    try:
        unanswered = unanswered_in(rows_from_the_end(record))
        is_queued = sent_at is not None and is_send_on_its_way(rows_from_the_end(record), sent_at)
    except OSError:
        return OperatorWaiting([], kept, False)
    return OperatorWaiting(unanswered, kept + is_queued, True)


def is_waiting(waiting: OperatorWaiting) -> bool:
    """Whether the door refuses: a prompt not answered, or a send on its way."""
    return bool(waiting.unanswered) or waiting.on_the_way > 0


def refusal(waiting: OperatorWaiting, is_asked_again: bool) -> str:
    """The words of the refusal, for the tab that asked (the time in this machine's time zone). `is_asked_again`: the
    conversation is past its line of the close, so the watch asks it once more after the answer."""
    after = f"{_ANSWER_FIRST}{_ASKED_AGAIN if is_asked_again else _NOT_ASKED_AGAIN}{_BEFORE_THE_NEXT_TRY}"
    if not waiting.unanswered:
        return f"操作者の発話が届く途中です。{after}"
    last = _clock(waiting.unanswered[-1][0])
    return f"操作者の発話にまだ答えていません ({len(waiting.unanswered)} 件、最後は {last})。{after}"


def rows_from_the_end(record: Path) -> Iterator[dict]:
    """The rows of a record, newest first (a line that is not a JSON object is skipped)."""
    for raw in lines_from_the_end(record):
        try:
            row = json.loads(raw)
        except ValueError:
            continue
        if isinstance(row, dict):
            yield row


def _when(time: object) -> datetime | None:
    if not isinstance(time, str) or not time:
        return None
    try:
        return datetime.fromisoformat(time.replace("Z", "+00:00"))
    except ValueError:
        return None


def _seconds(time: object) -> float | None:
    when = _when(time)
    return None if when is None or when.tzinfo is None else when.timestamp()


def _clock(time: str) -> str:
    when = _when(time)
    return "?" if when is None or when.tzinfo is None else when.astimezone().strftime("%H:%M")
