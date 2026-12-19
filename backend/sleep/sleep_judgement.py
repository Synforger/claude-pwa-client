"""Whether a tab's claude may be put to sleep. Pure: it takes the facts the sensors read and answers with the
conditions that are not met; it reads no file, no process and no state.

A tab may sleep only when every condition holds. Each condition that fails is returned, so the log can say why a
quiet tab was left awake. The sensors read the cheap facts first and stop at the first condition that fails, so a
fact that was not read is `None` here and its condition is skipped; an answer with no failing condition is always
about facts that were all read.

A child that has reported its work done is put to sleep by the patrol without waiting for the quiet minutes
(`reported`): once it has answered something since it last started, and has then been quiet for
`REPORTED_QUIET_MINUTES` (= the end of its answer and the rows of a sub-agent it left running in the background).

While the machine is short of memory, the memory loop (`memory_watch.py`) puts to sleep the tab that has been quiet the
longest of those that may sleep after the shorter `pressure_minutes` (`quietest_first`), one per choice. Short of
memory means the operating system's pressure level was at warning or above on two readings `MEMORY_TICK_SEC` or more
apart (`is_short_of_memory`): it stays up for a while after a tab was put to sleep, and one high reading would put one
more to sleep than needed.

A tab the account fallback or hold asked for a break, or owes a "carry on", is theirs, and the patrol leaves it awake
(`ACCOUNT_PENDING`): those features do not look at a sleeping tab, and the tab would be left with the request.

A parent tab can also put one of its children to sleep at once (`tabs sleep`). That sleep does not wait for the
quiet minutes: the parent knows the child is waiting. Every other condition holds as it does for the patrol.

A tab that waits at a permission window is left awake (`PERMISSION_OPEN`) however the judgement is asked (by hand, for a
limit stop, for a reported child): only a person's answer ends it, and a sleep, a move to another account, a stop by the
hold or a close for the rollover would take the window away from the person it waits for.

The sleep does not look at the share of the context. A tab asked to close for a rollover is left awake while it
closes (`ROLLING_OVER`); a tab past the rollover's working line that waits for its ask (one close at a time) may
sleep after the quiet minutes, and is asked once a message wakes it. An ask that lapsed (`close_lapsed`: asked twice
and quiet for `STALL_MINUTES`, or stopped by a usage limit) no longer counts as a close in progress. The rollover
watch reads the same judgement, ignoring the close itself (`LEFT_BY_A_STALLED_CLOSE`), to see that the close of a tab
stalled and ask it once more.

Used by `sleep_patrol.py`, once more just before the claude is ended by `sleeper.py`, and by `rollover/rollover.py`.
"""
from __future__ import annotations

from dataclasses import dataclass

from backend.sleep.record_facts import RecordFacts

# The reasons a tab is left awake (= logged as they are).
CLAUDE_NOT_RUNNING = "claude_not_running"
STARTING = "starting"
TURN_OPEN = "turn_open"
NO_RECORD = "no_record"
NOT_QUIET = "not_quiet"
PROCESSES_RUNNING = "processes_running"
WAKEUP_SCHEDULED = "wakeup_scheduled"
CRON_SCHEDULED = "cron_scheduled"
AWAITING_TOOL_RESULT = "awaiting_tool_result"
VOICE_CALL = "voice_call"
ROLLING_OVER = "rolling_over"
NOT_ANSWERED_SINCE_START = "not_answered_since_start"
ACCOUNT_PENDING = "account_pending"
PERMISSION_OPEN = "permission_open"

# How long a child that reported its work done must be quiet before the patrol puts it to sleep (= 5 looks).
REPORTED_QUIET_MINUTES = 5
# The operating system's memory pressure level from which the machine is short of memory (macOS: 1 normal, 2 warning,
# 4 critical).
PRESSURE_WARNING_LEVEL = 2
# How often the memory loop reads the pressure level, and so how far apart two readings must be to count as two. A
# reading older than twice this is not counted with the next (= the event loop was stopped in between).
MEMORY_TICK_SEC = 15.0

# How long a tab asked to close may be quiet, with nothing else keeping it from a break, before its close counts as
# stalled (= about 4 times the longest close measured, 8 minutes; under the sleep's 60).
STALL_MINUTES = 30
# The condition the check for a stalled close does not look at: the close itself.
LEFT_BY_A_STALLED_CLOSE = frozenset({ROLLING_OVER})
# How many asks to close make an ask lapse once the tab is quiet (= `rollover.ASKS_MAX`, the first ask and one more).
LAPSING_ASKS = 2

# The condition a sleep asked for by hand does not look at (= the parent decides the child is done).
NOT_ASKED_BY_HAND = frozenset({NOT_QUIET})
# The conditions a tab whose turn a usage limit stopped does not look at: what such a stop leaves looking like work in
# progress (the turn that never closed, the call that will never get its result, the start that got no answer). What
# is really running under it (commands, wake-ups, cron jobs, a call) is still looked at.
LEFT_BY_A_LIMIT_STOP = frozenset({TURN_OPEN, AWAITING_TOOL_RESULT, STARTING})
# The conditions that pass by themselves within moments of a report: the child finishing its last answer and the
# commands of that answer. A sleep asked for by hand waits for these, and answers with the others at once.
PASSING = frozenset({STARTING, TURN_OPEN, PROCESSES_RUNNING, AWAITING_TOOL_RESULT})

# The shells Claude runs its commands in (= its Bash tool and Monitor run `<shell> -c source <snapshot> && eval …`),
# and its hooks. Matched against a process's own name only, whole: an argument named `sh` or a server named
# `bash-language-server` is not a shell.
SHELLS = frozenset({"zsh", "bash", "sh", "dash", "ksh", "fish"})
# What Claude runs while it answers (and for up to five minutes after).
ANSWERING = "caffeinate"
# The name of a process that could not be read.
UNREADABLE = "?"


@dataclass(frozen=True)
class ProcessNode:
    """One process under a claude: the names it goes by (its own first, then those of its first arguments), and its
    children."""
    names: tuple[str, ...]
    children: tuple["ProcessNode", ...] = ()


def foreign_processes(nodes: tuple[ProcessNode, ...]) -> tuple[str, ...]:
    """The names of the processes right under a claude that show it at work: a shell (= a command it runs, or a hook)
    with everything under it, `caffeinate` (= it answers), and a process whose name could not be read. Any other
    process right under a claude is a server it keeps whether or not it works (= an MCP server, a language tool), and
    neither it nor anything under it is looked at."""
    found: list[str] = []
    for node in nodes:
        own = node.names[0] if node.names else UNREADABLE
        if own in SHELLS:
            found.append(own)
            found.extend(_all_names(node.children))
        elif own in (ANSWERING, UNREADABLE):
            found.append(own)
    return tuple(found)


def _all_names(nodes: tuple[ProcessNode, ...]) -> list[str]:
    names: list[str] = []
    for node in nodes:
        names.append(node.names[0] if node.names else UNREADABLE)
        names.extend(_all_names(node.children))
    return names


@dataclass(frozen=True)
class SleepFacts:
    """What was read about one tab. `None` = not read.

    turn_open:         claude is answering, or a message of the operator waits in its queue (= the last hook is not
                       a `Stop`, or a `UserPromptSubmit` came after it)
    quiet_minutes:     minutes since the newest row time of the conversation record or of a record of its sub-agents,
                       leaving out the rows of a warm's turn that went as asked (= a warm does not keep a tab awake)
    last_row_quiet_minutes: the same counted from the newest row of any kind, a warm's included (= when the prompt cache
                       was last written or read; the account fallback judges a cold cache from it)
    answered_since_start: the conversation (or a sub-agent's) has a row newer than both the start of the claude now
                       running and the tab's last waking (= it took something in since it was started)
    account_pending:   the account fallback or hold asked the tab for a break, or owes it a "carry on"
    permission_open:   the tab waits at a permission window (= `permission_window/window_state.py`): it needs a person's
                       answer, and the tab must not be slept, moved, stopped or closed over it
    rollover_asks:     how many times the rollover asked the conversation to close since the operator last typed (0..2)
    ends_in_limit_stop: the conversation ends in a usage-limit stop
    """
    claude_running: bool | None = None
    starting: bool | None = None
    turn_open: bool | None = None
    record_found: bool | None = None
    quiet_minutes: float | None = None
    last_row_quiet_minutes: float | None = None
    context_pct: float | None = None
    foreign_processes: tuple[str, ...] | None = None
    record: RecordFacts | None = None
    on_voice_call: bool | None = None
    rollover_asks: int | None = None
    ends_in_limit_stop: bool | None = None
    answered_since_start: bool | None = None
    account_pending: bool | None = None
    permission_open: bool | None = None


@dataclass(frozen=True)
class LevelReading:
    """One reading of the memory pressure level: the level (None = it could not be read) and when it was read, in
    seconds of a clock that does not go back (`time.monotonic`)."""
    level: int | None
    at: float


@dataclass(frozen=True)
class PressureCandidate:
    """A tab the look found may sleep now: how long it has been quiet, and the `pressure_minutes` of its agent it was
    judged with."""
    session_id: str
    quiet_minutes: float
    pressure_minutes: int


def close_lapsed(facts: SleepFacts) -> bool:
    """Whether the rollover's ask to close lapsed: asked, and the conversation ends in a usage-limit stop (= it cannot
    go on until the limit is over), or asked `LAPSING_ASKS` times and quiet for `STALL_MINUTES`."""
    if not facts.rollover_asks:
        return False
    if facts.ends_in_limit_stop:
        return True
    return (facts.rollover_asks >= LAPSING_ASKS and facts.quiet_minutes is not None
            and facts.quiet_minutes >= STALL_MINUTES)


def judge(facts: SleepFacts, minutes: float, by_hand: bool = False, stopped_by_limit: bool = False,
          reported: bool = False, ignoring: frozenset[str] = frozenset()) -> tuple[str, ...]:
    """The conditions of `facts` that are not met for a tab that sleeps after `minutes` of quiet, or, `by_hand`, for a
    tab its parent puts to sleep now (= without `NOT_ASKED_BY_HAND`), or, `reported`, for a child that reported its
    work done (= only once it answered since it started).
    `stopped_by_limit` is for a tab whose turn a usage limit stopped, which is interrupted at that stop (= without
    `LEFT_BY_A_LIMIT_STOP`). The conditions in `ignoring` are not looked at either (= `LEFT_BY_A_STALLED_CLOSE`).
    Empty = it may sleep."""
    left = ((NOT_ASKED_BY_HAND if by_hand else frozenset()) | (LEFT_BY_A_LIMIT_STOP if stopped_by_limit else frozenset())
            | ignoring)
    reasons = [reason for reason in _unmet(facts, minutes) if reason not in left]
    if reported and facts.answered_since_start is False:
        reasons.append(NOT_ANSWERED_SINCE_START)
    if not by_hand and facts.account_pending:
        reasons.append(ACCOUNT_PENDING)
    return tuple(reasons)


def is_short_of_memory(previous: LevelReading | None, reading: LevelReading) -> bool:
    """Whether the machine is short of memory: the pressure level read now and the one read before are both at warning
    or above, the two `MEMORY_TICK_SEC` or more apart and not more than twice that. A level that could not be read, no
    reading before, and a reading before that is older than that are not short."""
    if previous is None or previous.level is None or reading.level is None:
        return False
    return (MEMORY_TICK_SEC <= reading.at - previous.at <= 2 * MEMORY_TICK_SEC
            and previous.level >= PRESSURE_WARNING_LEVEL and reading.level >= PRESSURE_WARNING_LEVEL)


def quietest_first(candidates: tuple[PressureCandidate, ...], excluding: frozenset[str] = frozenset()
                   ) -> list[PressureCandidate]:
    """The tabs that may sleep while the machine is short of memory, the one quiet the longest first, without those in
    `excluding`."""
    return sorted((candidate for candidate in candidates if candidate.session_id not in excluding),
                  key=lambda candidate: candidate.quiet_minutes, reverse=True)


def _unmet(facts: SleepFacts, minutes: float) -> tuple[str, ...]:
    """Every condition of `facts` that is not met for a sleep after `minutes` of quiet."""
    reasons: list[str] = []
    if facts.claude_running is False:
        reasons.append(CLAUDE_NOT_RUNNING)
    if facts.starting:
        reasons.append(STARTING)
    if facts.turn_open:
        reasons.append(TURN_OPEN)
    if facts.permission_open:
        reasons.append(PERMISSION_OPEN)
    if facts.record_found is False:
        reasons.append(NO_RECORD)
    elif facts.quiet_minutes is not None and facts.quiet_minutes < minutes:
        reasons.append(NOT_QUIET)
    if facts.foreign_processes:
        reasons.append(PROCESSES_RUNNING)
    if facts.record is not None:
        if facts.record.wakeup_pending:
            reasons.append(WAKEUP_SCHEDULED)
        if facts.record.cron_open > 0:
            reasons.append(CRON_SCHEDULED)
        if facts.record.awaiting_tool_result:
            reasons.append(AWAITING_TOOL_RESULT)
    if facts.on_voice_call:
        reasons.append(VOICE_CALL)
    if facts.rollover_asks and not close_lapsed(facts):
        reasons.append(ROLLING_OVER)
    return tuple(reasons)
