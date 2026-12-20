"""What a conversation record says about work that a sleeping claude would lose: a wake-up it scheduled, a cron
job it created, a tool call that has no result yet; and when the conversation last did anything. Pure: it folds the
rows of a record one by one and touches no file; `sleep_sensors.py` reads the record and feeds the rows.

It also keeps what the warm of a quiet tab reads (`backend/cache_warm/`): when the conversation last called the API,
whether its last turn ended cleanly, and the warms since the last row that was not one. A usage limit or an API error
that ends a warm's turn books nothing to carry on (no `continuation_owed`, no `error_stop`): the turn was the client's,
and carrying it on would start the work it waits on. Such a turn does not keep the tab awake either: the rows of a warm
that went as asked leave `last_real_row_at` alone, which is what the sleep's quiet time counts from.

Used by the sleep judgement (`sleep_judgement.py`) and the warm (`cache_warm/warm_sensors.py`).
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from backend.cache_warm.warm_envelope import is_warm_prompt, is_warm_reply
from backend.fork.fork import is_limit_stop_row
from backend.jsonl.jsonl_predicates import (
    blocks_text,
    is_api_error_resume,
    is_continuable_error_row,
    is_meta,
    is_sidechain,
    is_user_prompt,
    queued_prompt_text,
)

SCHEDULE_WAKEUP = "ScheduleWakeup"
# The notices Claude Code writes as `system` rows (subtype `informational`) when a usage limit stops it and when the
# limit is over. The first books a continuation that Claude Code sends itself once the limit resets ("Usage limit
# reached · continuing automatically at 2am", or "... reached again ..."); the second says it is sending it now.
LIMIT_REACHED_NOTICE = "Usage limit reached"
LIMIT_RESET_NOTICE = "Usage limit reset"
# The kinds of `origin` of a prompt that settle the continuation a limit stop left owed: a person's words (or a message typed into the terminal)
# and the continuation Claude Code sends itself. A background task's notification does not.
SETTLING_ORIGINS = frozenset({"human", "auto-continuation"})
CRON_CREATE = "CronCreate"
CRON_DELETE = "CronDelete"
# How much of a broken warm's words the log carries (= enough to tell what the claude started on).
BROKE_REPLY_HEAD = 40


@dataclass(frozen=True)
class LimitStop:
    """A turn that a usage limit ended: the uuid of the row Claude Code wrote for it, and its time (unix seconds)."""
    uuid: str
    at: float


@dataclass(frozen=True)
class ErrorStop:
    """A turn that a passing API error ended (`jsonl_predicates.is_continuable_error_row`): the uuid and time (unix
    seconds) of the error row, its `error`, its cause (`apiError`, else `streamCutCause`, else empty) and the first line
    of its words."""
    uuid: str
    at: float
    error: str
    cause: str
    words: str


@dataclass
class RecordFacts:
    """The state the rows read so far leave behind.

    cron_open:            CronCreate calls not yet matched by a CronDelete (= session-only jobs, gone when claude exits)
    wakeup_pending:       a ScheduleWakeup was called after the last user prompt (= nothing delivered it yet)
    awaiting_tool_result: the last row of the conversation is a tool call that has no result yet (= claude waits for
                          an answer, a permission, or a tool that is still running)
    limit_stop:           the usage-limit stop the conversation ends in, None when it does not (= a limit row, the
                          API-error row or Claude Code's notice, is forgotten by any prompt or answer after it)
    continuation_owed:    the usage-limit stop whose continuation is still owed, None when there is none. Claude Code
                          books a continuation at a limit and sends it itself when the limit resets, but only the
                          claude that booked it does: a claude started again (moved to another account, put to sleep)
                          has lost it. It is settled by Claude Code's notice that the limit is over, a person's
                          prompt, or a message typed into the terminal; answers to background notifications in
                          between leave it owed
    error_stop:           the passing API error the conversation ends in, None when it does not (= any row of the
                          conversation after it, a prompt, an answer, a tool result, a hidden row or the mark of an
                          interruption, forgets it)
    error_streak:         how many turns in a row, counted back from the end, the client's message to carry on after
                          an API error (`backend/error_resume/`) started and a passing API error ended. A turn that
                          anything else started sets it back to 0. The answer a turn wrote before its error does not:
                          a reply cut off mid-way always writes its first part before the error, so a fault that keeps
                          cutting replies would otherwise never be counted
    error_turn_open:      the turn going on was started by that message and has not ended in an error yet
    last_row_at:          the time (unix seconds) of the newest row that carries one, None when no row does. This is
                          when the conversation last did anything, a warm's rows included: a running claude also
                          rewrites its record without adding a row, so the file's modification time says nothing
                          about the conversation
    last_real_row_at:     the same, without the rows of a warm's turn that went as asked (= the warm's envelope, its
                          `warm-ok` and what Claude Code writes between them). Only the sleep's quiet time reads it, so
                          a warm does not keep a tab awake; a row of a sub-agent, and a row of a warm's turn once the
                          warm broke, count. `last_row_at` stays as it is for the readers that want a warm's rows
    last_answer_at:       the time (unix seconds) of the newest answer that carries usage (= the conversation last
                          called the API then, which is when its prompt cache was last written or read), None when none
    last_turn_clean:      the last turn ended in an answer that stopped at its end (`end_turn`): not cut by an
                          interruption, an API error, a usage limit or the length of the answer
    warm_count:           the warms (`cache_warm.warm_envelope`) since the last row that was not part of one
    warm_turn_open:       the turn going on was started by a warm. A warm's turn ends at the next prompt (any origin)
                          or prompt queued while claude worked
    warm_broken:          a warm's turn called a tool or answered other words than the one asked for (= kept for the
                          whole conversation)
    warm_broke_by:        what broke it first: `tool=<name>`, or `reply=<the head of the words>` ("" while unbroken)
    warm_stopped:         the last warm's turn was ended by a usage limit or an API error (= set back by a row that
                          is not part of a warm)
    """
    cron_open: int = 0
    wakeup_pending: bool = False
    awaiting_tool_result: bool = False
    last_row_at: float | None = None
    last_real_row_at: float | None = None
    limit_stop: LimitStop | None = None
    continuation_owed: LimitStop | None = None
    error_stop: ErrorStop | None = None
    error_streak: int = 0
    error_turn_open: bool = False
    last_answer_at: float | None = None
    last_turn_clean: bool = False
    warm_count: int = 0
    warm_turn_open: bool = False
    warm_broken: bool = False
    warm_broke_by: str = ""
    warm_stopped: bool = False

    @property
    def stopped_by_limit(self) -> bool:
        """Whether the conversation ends in a turn that a usage limit stopped."""
        return self.limit_stop is not None


def _tool_names(row: dict) -> list[str]:
    content = (row.get("message") or {}).get("content")
    if not isinstance(content, list):
        return []
    return [block.get("name") or "" for block in content if isinstance(block, dict) and block.get("type") == "tool_use"]


def row_time(row: dict) -> float | None:
    """The time a row carries (= its ISO `timestamp`), in unix seconds; None when it has none or it does not parse."""
    stamp = row.get("timestamp")
    if not isinstance(stamp, str):
        return None
    try:
        return datetime.fromisoformat(stamp).timestamp()
    except ValueError:
        return None


def limit_notice_of(row: dict) -> str | None:
    """Which of Claude Code's limit notices `row` is (`LIMIT_REACHED_NOTICE` / `LIMIT_RESET_NOTICE`), None for any
    other row."""
    if row.get("type") != "system" or row.get("subtype") != "informational":
        return None
    content = row.get("content")
    if not isinstance(content, str):
        return None
    for notice in (LIMIT_REACHED_NOTICE, LIMIT_RESET_NOTICE):
        if content.startswith(notice):
            return notice
    return None


def settles_a_limit_stop(row: dict) -> bool:
    """Whether a user row settles the continuation a limit stop left owed: a prompt whose origin is a person, a message
    typed into the terminal or Claude Code's own continuation. A row with no origin counts when it is a prompt (= records written before Claude
    Code marked origins)."""
    origin = row.get("origin")
    if isinstance(origin, dict):
        return origin.get("kind") in SETTLING_ORIGINS
    return is_user_prompt(row)


def _open_limit_stop(facts: RecordFacts, row: dict, stamp: float | None) -> None:
    """Note the stop `row` opens. A stop already open is kept: Claude Code writes the API-error row and its notice for
    the same stop, and the first of them is when it began. The continuation owed is likewise the first stop's until it
    is settled (= "Usage limit reached again" is the same booking). A stop of a warm's turn owes no continuation."""
    stop = LimitStop(uuid=str(row.get("uuid") or ""), at=stamp if stamp is not None else 0.0)
    if facts.limit_stop is None:
        facts.limit_stop = stop
    facts.last_turn_clean = False
    if facts.warm_turn_open:
        facts.warm_stopped = True
        return
    if facts.continuation_owed is None:
        facts.continuation_owed = stop


def _error_stop_of(row: dict, stamp: float | None) -> ErrorStop:
    """The stop a passing API error row opens."""
    cause = row.get("apiError") or row.get("streamCutCause") or ""
    words = blocks_text((row.get("message") or {}).get("content")).strip().splitlines()
    return ErrorStop(uuid=str(row.get("uuid") or ""), at=stamp if stamp is not None else 0.0,
                     error=str(row.get("error") or ""), cause=str(cause), words=words[0] if words else "")


def _start_turn(facts: RecordFacts, text: str | None) -> None:
    """Note a prompt that starts a turn: the client's message to carry on after an API error keeps the streak and opens
    its turn, any other prompt sets the streak back."""
    facts.error_stop = None
    if is_api_error_resume(text):
        facts.error_turn_open = True
    else:
        facts.error_streak = 0
        facts.error_turn_open = False


def _start_any_turn(facts: RecordFacts, text: str | None) -> None:
    """Note a prompt of any origin, as the warm counts it: a warm opens a warm's turn, anything else ends the warms."""
    facts.last_turn_clean = False
    if is_warm_prompt(text):
        facts.warm_count += 1
        facts.warm_turn_open = True
        return
    facts.warm_count = 0
    facts.warm_turn_open = False
    facts.warm_stopped = False


def _note_answer(facts: RecordFacts, row: dict, stamp: float | None, names: list[str]) -> None:
    """Note what an answer row says to the warm: its usage, how its turn stopped, and a warm's turn that broke."""
    message = row.get("message") or {}
    if isinstance(message.get("usage"), dict) and message["usage"] and stamp is not None:
        facts.last_answer_at = stamp if facts.last_answer_at is None else max(facts.last_answer_at, stamp)
    stop_reason = message.get("stop_reason")
    if stop_reason == "end_turn":
        facts.last_turn_clean = True
    elif stop_reason is not None:
        facts.last_turn_clean = False
    words = blocks_text(message.get("content"))
    if facts.warm_turn_open and (names or not is_warm_reply(words)):
        if not facts.warm_broken:
            facts.warm_broke_by = f"tool={names[0]}" if names else f"reply={_head(words)}"
        facts.warm_broken = True


def _head(words: str) -> str:
    """The head of an answer's words on one line, for the log."""
    return " ".join(words.split())[:BROKE_REPLY_HEAD]


def _is_prompt(row: dict) -> bool:
    """Whether a user row starts a turn, whoever gave it (= not a tool's result and not a hidden row)."""
    if is_meta(row):
        return False
    content = (row.get("message") or {}).get("content")
    return not (isinstance(content, list) and any(isinstance(b, dict) and b.get("type") == "tool_result"
                                                  for b in content))


def _prompt_text(row: dict) -> str | None:
    """The words of a user row that starts a turn someone gave (a prompt typed into the terminal, or the mark of an
    interruption); None for a tool result and a hidden row, which go on with the turn, and for a prompt Claude Code
    makes itself (a background task's notification), which gives no new work."""
    origin = row.get("origin")
    if is_meta(row) or isinstance(origin, dict) and origin.get("kind") != "human":
        return None
    content = (row.get("message") or {}).get("content")
    if isinstance(content, list) and any(isinstance(b, dict) and b.get("type") == "tool_result" for b in content):
        return None
    return blocks_text(content)


def fold_row(facts: RecordFacts, row: object) -> None:
    """Take one row of the record into `facts`. Every row with a time moves `last_row_at`, and every one that is not
    part of a warm's turn that went as asked moves `last_real_row_at`; past that, rows of a sub-agent and rows that
    are not messages change nothing. The warm's turn is read once the row is folded, since it is the row itself that
    opens it (the envelope) or breaks it (a tool call, other words), and a row that ends it (a prompt) is not part of
    it.

    A user prompt of any origin ends a pending wake-up (= it is what the wake-up delivers). A prompt that claude
    queued while it worked counts only when a person typed it: a background notification is not the wake-up."""
    if not isinstance(row, dict):
        return
    stamp = row_time(row)
    _fold_message(facts, row, stamp)
    if stamp is None:
        return
    if facts.last_row_at is None or stamp > facts.last_row_at:
        facts.last_row_at = stamp
    in_a_warm = facts.warm_turn_open and not facts.warm_broken and not is_sidechain(row)
    if not in_a_warm and (facts.last_real_row_at is None or stamp > facts.last_real_row_at):
        facts.last_real_row_at = stamp


def _fold_message(facts: RecordFacts, row: dict, stamp: float | None) -> None:
    """What `fold_row` does with a row beyond its time."""
    if is_sidechain(row):
        return
    kind = row.get("type")
    if kind == "system":
        notice = limit_notice_of(row)
        if notice == LIMIT_REACHED_NOTICE:
            _open_limit_stop(facts, row, stamp)
        elif notice == LIMIT_RESET_NOTICE:
            facts.continuation_owed = None
        return
    if kind == "attachment":
        queued = queued_prompt_text(row)
        if (row.get("attachment") or {}).get("type") == "queued_command":
            _start_any_turn(facts, queued)
        if queued is not None:
            _start_turn(facts, queued)
            facts.wakeup_pending = False
            facts.limit_stop = None
            facts.continuation_owed = None
        return
    if kind == "user":
        if _is_prompt(row):
            _start_any_turn(facts, blocks_text((row.get("message") or {}).get("content")))
        prompt = _prompt_text(row)
        if prompt is None:
            facts.error_stop = None
        else:
            _start_turn(facts, prompt)
        facts.awaiting_tool_result = False
        facts.limit_stop = None
        if settles_a_limit_stop(row):
            facts.continuation_owed = None
        if is_user_prompt(row):
            facts.wakeup_pending = False
        return
    if kind != "assistant":
        return
    if is_continuable_error_row(row):
        facts.awaiting_tool_result = False
        facts.limit_stop = None
        facts.last_turn_clean = False
        if facts.warm_turn_open:
            facts.warm_stopped = True
            facts.error_stop = None
            return
        facts.error_stop = _error_stop_of(row, stamp)
        if facts.error_turn_open:
            facts.error_streak += 1
            facts.error_turn_open = False
        return
    facts.error_stop = None
    if is_limit_stop_row(row):
        facts.error_turn_open = False
        facts.error_streak = 0
        facts.awaiting_tool_result = False
        _open_limit_stop(facts, row, stamp)
        return
    facts.limit_stop = None
    names = _tool_names(row)
    _note_answer(facts, row, stamp, names)
    facts.awaiting_tool_result = bool(names)
    for name in names:
        if name == SCHEDULE_WAKEUP:
            facts.wakeup_pending = True
        elif name == CRON_CREATE:
            facts.cron_open += 1
        elif name == CRON_DELETE:
            facts.cron_open = max(0, facts.cron_open - 1)
