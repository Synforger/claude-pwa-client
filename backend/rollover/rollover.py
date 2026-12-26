"""自動の入れ替えの見張り: 条件の立ったタブへ、 締めを頼む発話を打つ。

入れ替えの流れと発話の形は `backend/routes/rollover.py`。 ここが持つのは「いつ、 どのタブへ頼むか」 だけ。

条件は agent の設定 (= `agents.<id>.rollover`) が決める。 書いていない agent のタブは見張らない。

    "rollover": { "working": { "context_pct": 40 } }

    working: タブの context がこの割合に届いたら、 推論中でも手が空いていても頼む (= 手が空いたタブを
             待たせると、 次に人が打つまで古い会話が残り、 その発話を古い会話が受ける)

`working.notice_pct` (optional, below `context_pct`) is a line ahead of the close: a conversation that reaches it is
told once that the ask comes at `context_pct` (`ahead_notice.py`). It asks nothing.

黙ったタブを締める線は無い。 設定に `idle` が残っていても読まず、 起動の検査が 1 行ずつ名指す
(= `config.retired_idle_places`)。

見張りは一定の間隔でタブを見回り、 どれかのタブが推論を始めた時 (= `UserPromptSubmit` の hook) にも
すぐ見回る。 推論を始めたタブは、 その見回りでは推論中と数える (= 画面の実況が追いつく前でも)。 見回りの
間に始まって終わった推論で working の割合を越えたタブも、 手が空いた次の見回りで頼まれる。 判定の材料は毎回、 実物から取る
(= 割合は画面が出している値、 静かな時間は会話の記録 file の最終更新、 頼んだかどうかは記録の中の発話)。
backend の記憶には持たないので、 backend を再起動しても同じ答えになる。

頼むのは 1 度に 1 つのタブだけで、 頼まれて締めへ向かっているタブが在る間は次を頼まない (= 締めは
作業 tree への commit と push を伴うことが多く、 同じ作業 tree を使う会話の締めが重なると互いの
書きかけを巻き込む)。 同じ会話へは、 人がそのタブで最後に打ってから 1 度だけ頼む (= 人が打てば未依頼に戻る)。
ただし戻っても、 前回頼んでから `REASK_AFTER_SECS` 秒が空くまでは頼み直さない。

A tab in a turn counts as closing for `sleep_judgement.STALL_MINUTES` from the ask that began its hold (= kept in
memory only; an ask again within the hold does not move it), whatever its count of asks: the operator typing to it
after the ask brings the count back to 0, but the ask waits in its queue and is read with what they typed. While it is
the one tab held for, it may itself be asked again after `REASK_AFTER_SECS`. The notice of background commands goes out
however many tabs are held for. A tab at a permission window is left out before this. Past that time, a
tab still in a turn whose record has not moved for `STALL_MINUTES` (waiting for a permission, a tool that hangs) is not
counted as closing, so it does not hold up the asks to other tabs. A tab that was asked and
whose close stalled (= judged as the sleep judges a tab, nothing but the close itself and the rollover's line keeps it
from a break after `STALL_MINUTES` of quiet) is asked once more. An ask lapses when the tab was asked twice and is
quiet, or when a usage limit stopped it: the watch asks no more, and the sleep, the stop line and the fallback no
longer count the tab as closing (`sleep_judgement.close_lapsed`). The count of asks stops at `ASKS_MAX`; at that
count a message from another tab starts it over (= new work arrived).

A tab waiting at a permission window is not asked and does not count as closing (`permission_window/window_state.py`):
a person answers the window first, and the next look takes the tab as it is then.

A tab whose claude runs a command in the background (= a tool's shell its Bash or Monitor tool left running) is not
asked, whatever the reason, and the next tab in line is looked at instead: the conversation's end would stop those
commands (`tool_shells`). The shell of a Bash call the conversation is waiting for in the foreground
(`foreground_calls.py`) does not count: an ask typed meanwhile is read once the call has returned. The tab is looked at
again on the next look, and its quiet time includes the records of its sub-agents, which a sub-agent running in the
background keeps writing. A conversation held back that way past its working line is told once why (`held_notice.py`),
whether or not another tab is closing; while one of its records cannot be read, a shell counted may be a foreground
call's, so the tab is held back but not told.

A conversation the door refused to start again because the operator talked to it (`stop_holding`) ends its turn with
the answer, and nothing of its own brings it back to the close. Past its working line it is asked once more as soon as
that turn is over and no word of the operator waits, whatever the gap and the count of asks (an ask typed while it
answered was read in the turn that had to end). An ask typed during the turn leaves the mark of the refusal in place.
"""
from __future__ import annotations

import asyncio
import json
import logging
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

import psutil

import backend.jsonl.jsonl_watcher as jsonl_watcher
from backend.jsonl.jsonl_predicates import AGENT_MESSAGE_OPENINGS, ROLLOVER_OPENING, operator_words_in, unwrap_pasted
from backend.routes.agent_messages import entered_text, lines_from_the_end
from backend.routes.overview import context_pct_of, is_busy
from backend.permission_window import window_state
from backend.routes.rollover import TAG, close_envelope
from backend._common.state import sessions_meta
from backend.rollover import ahead_notice, compact_first, held_notice
from backend.rollover.foreground_calls import foreground_calls
from backend.rollover.operator_waiting import is_waiting, operator_waiting
from backend.rollover.tool_shells import ProcessRow, ToolShell, tool_shells
from backend.terminal.pty_discover import claude_in_pane, claude_pid_in_pane
from backend.terminal.routes import pty_send
from backend.terminal.session_resolver import agent_setting

if TYPE_CHECKING:
    from backend.sleep.sleep_judgement import SleepFacts

logger = logging.getLogger(__name__)

# 見回りの間隔。 頼むのがこの秒数まで遅れる。
TICK_SEC = 60.0

# Minimum gap before the same conversation is asked to close again. A tab that is spoken to by voice
# resets the "already asked" answer with every utterance, so without a gap each look would ask again.
REASK_AFTER_SECS = 300.0

# How many times one conversation is asked to close before the ask lapses (= the first ask and one more).
ASKS_MAX = 2

# Per record: how far it was read and the count of asks up to there. Only a shortcut: without it the record is read
# back from its end to the same value.
_seen: dict[str, tuple[int, int]] = {}
# Asks typed that have not reached the record yet. What is typed into a claude in a turn is queued and written only
# when the turn takes it, so the next look must not type it again; an ask that never reaches the record (typed into a
# menu) still counts, so it is not typed forever.
_pending: dict[str, int] = {}
# One reader of the counts at a time: the watch and the sleep, stop line and fallback patrols read them from their
# threads, and two reading the same rows would take an ask that reached the record off `_pending` twice.
_count_lock = threading.Lock()
# The conversations whose lapse was logged (= once each; a restart of the backend forgets and logs once more).
_lapse_logged: set[str] = set()
# When each conversation was last asked to close (= wall-clock seconds). Kept in memory only: a restart
# forgets it and may ask once more.
_asked_at: dict[str, float] = {}
# When each conversation's hold on the other tabs' asks began (= the ask that started it; an ask again within the hold
# does not move it, so a tab asked again and again holds the others for `STALL_MINUTES` at most). In memory only.
_held_from: dict[str, float] = {}
# The conversations the door refused to start again while the operator talked to them, until they are asked after the
# turn that answered. In memory only.
_refused: set[str] = set()
# Conversations (= record keys) already logged as queued behind a close, so the line comes once per conversation.
_queued_logged: set[str] = set()
# Per record: the pids of the tools' shells the last ask held back for (= the log says so when they change).
_held: dict[str, tuple[int, ...]] = {}
# 推論を始めて、 まだ見回りが見ていないタブ。 hook が入れ、 推論が終われば (= `Stop` の hook) 抜く。
_started: set[str] = set()
# 推論を始めたタブが在る時に、 間隔を待たずに見回りを起こす合図 (= 見回りの loop が作る)。
_wake: asyncio.Event | None = None


def turn_started(session_id: str) -> None:
    """そのタブが推論を始めた (= `UserPromptSubmit` の hook)。 次の見回りをすぐ起こす。"""
    _started.add(session_id)
    if _wake is not None:
        _wake.set()


def turn_ended(session_id: str) -> None:
    """そのタブの推論が終わった (= `Stop` の hook)。 見回りが見る前に終わった推論は、 推論中と数えない。"""
    _started.discard(session_id)


def settings_for(session_id: str) -> dict | None:
    """そのタブの入れ替えの条件 (= agent の値を、 タブの階層の `tiers` が置き換えた物)。 書いていなければ None。"""
    rollover = agent_setting(session_id, "rollover")
    return rollover if isinstance(rollover, dict) else None


def _number(section, key: str) -> float | None:
    value = section.get(key) if isinstance(section, dict) else None
    return value if isinstance(value, (int, float)) and not isinstance(value, bool) else None


def due(cfg: dict, pct: int | None) -> str | None:
    """頼む理由 (= working の割合に届いた `context`)。 頼まないなら None。 推論中でも手が空いていても見る。"""
    if pct is None:
        return None
    at = _number(cfg.get("working"), "context_pct")
    return "context" if at is not None and pct >= at else None


def is_past_the_line(session_id: str) -> bool:
    """Whether the tab's context has reached the line it is asked to close at."""
    cfg = settings_for(session_id)
    return cfg is not None and due(cfg, context_pct_of(session_id)) is not None


def ahead_line(cfg: dict, pct: int | None) -> float | None:
    """The line of the close (`working.context_pct`) a conversation at `pct` is told of ahead: when `pct` has reached
    `working.notice_pct` and not that line. None = no notice (also without either value, or with `notice_pct` at or
    above the line)."""
    notice, line = (_number(cfg.get("working"), key) for key in ("notice_pct", "context_pct"))
    if pct is None or notice is None or line is None:
        return None
    return line if notice <= pct < line else None


def _decisive(raw: bytes) -> str | None:
    """What one row of the record is to the count of asks: `operator` for the operator's words (read as
    `operator_words_in` reads them, so an ask to close with the operator's words typed after it is theirs), `close` for
    an ask to close, `message` for a message from another tab, and None for anything else (= the opening of a
    conversation that rolled over or of a tier tab, the client's notices and the commands run with `!` leave the count
    as it is)."""
    if b'"user"' not in raw and b"queued_command" not in raw:
        return None
    try:
        row = json.loads(raw)
    except ValueError:
        return None
    text = entered_text(row) if isinstance(row, dict) else None
    if text is None or not text.strip():
        return None
    if operator_words_in(text):
        return "operator"
    text = unwrap_pasted(text).lstrip()
    if text.startswith(ROLLOVER_OPENING):
        return "close" if f'<{TAG} phase="close"' in text else None
    return "message" if text.startswith(AGENT_MESSAGE_OPENINGS) else None


def stop_holding(record: Path) -> None:
    """The conversation of `record` is no longer on its way to a close (= the door refused its rollover while the
    operator talks to it): it stops holding up the asks to the other tabs, and is asked again once it has answered."""
    _refused.add(str(record))
    if _held_from.pop(str(record), None) is not None:
        logger.info("rollover: no longer held for record=%s reason=operator_waiting", record.name)


def fold_asks(asks: int, kind: str | None) -> int:
    """The count of asks to close after one more row of the record (`kind` from `_decisive`): the operator's words
    start it over, an ask adds one up to `ASKS_MAX`, and a message from another tab starts it over only once the ask
    lapsed by count (= new work arrived, so the tab may be asked afresh; while the first ask is open a message is part
    of the close)."""
    if kind == "operator":
        return 0
    if kind == "close":
        return min(asks + 1, ASKS_MAX)
    if kind == "message" and asks >= ASKS_MAX:
        return 0
    return asks


def _asks_from_the_end(record: Path) -> int:
    """The count of asks, read back from the end of the record to the operator's last words."""
    kinds: list[str] = []
    for raw in lines_from_the_end(record):
        kind = _decisive(raw)
        if kind == "operator":
            break
        if kind is not None:
            kinds.append(kind)
    asks = 0
    for kind in reversed(kinds):
        asks = fold_asks(asks, kind)
    return asks


def close_requests(record: Path) -> int:
    """How many times the conversation was asked to close since the operator last typed: the asks in its record and
    the ones typed that have not reached it, up to `ASKS_MAX`. 0 = not asked."""
    with _count_lock:
        return _close_requests(record)


def _close_requests(record: Path) -> int:
    key = str(record)
    try:
        size = record.stat().st_size
    except OSError:
        return min(_pending.get(key, 0), ASKS_MAX)
    offset, asks = _seen.get(key, (None, 0))
    if offset is None or size < offset:
        try:
            asks = _asks_from_the_end(record)
        except OSError:
            return min(_pending.get(key, 0), ASKS_MAX)
        if asks:
            _pending.pop(key, None)       # the record answers: a typed ask cannot be told from one it shows
        _seen[key] = (size, asks)
    elif size > offset:
        try:
            with record.open("rb") as fh:
                fh.seek(offset)
                data = fh.read(size - offset)
        except OSError:
            return min(asks + _pending.get(key, 0), ASKS_MAX)
        cut = data.rfind(b"\n") + 1      # 改行で終わっていない最後の行は書き込み途中
        for raw in data[:cut].split(b"\n"):
            kind = _decisive(raw)
            if kind == "close" and _pending.get(key):
                _pending[key] -= 1        # a typed ask reached the record, which counts it from here
            elif kind == "operator":
                _pending.pop(key, None)
            asks = fold_asks(asks, kind)
        _seen[key] = (offset + cut, asks)
    return min(asks + _pending.get(key, 0), ASKS_MAX)


def reask_allowed(last_asked_at: float | None, now: float) -> bool:
    """Whether a conversation may be asked to close now, given when it was last asked (None = never)."""
    return last_asked_at is None or now - last_asked_at >= REASK_AFTER_SECS


def asked(record: Path) -> bool:
    """Whether the conversation was asked to close (= its count of asks is 1 or more)."""
    return close_requests(record) > 0


def _close_check(session_id: str) -> tuple[bool, bool, SleepFacts]:
    """Whether the tab's close stalled (= asked, and nothing but the close itself keeps it from a break after
    `STALL_MINUTES` of quiet) and whether its ask lapsed, read the way the sleep judgement reads a tab. Blocking.
    → (stalled, lapsed, the facts read)."""
    # Imported here: the sleep package reads this module.
    from backend.sleep import sleep_judgement as judgement  # noqa: PLC0415
    from backend.sleep import sleep_sensors  # noqa: PLC0415
    left = judgement.LEFT_BY_A_STALLED_CLOSE
    facts = sleep_sensors.gather(session_id, judgement.STALL_MINUTES, ignoring=left)
    stalled = bool(facts.rollover_asks) and not judgement.judge(facts, judgement.STALL_MINUTES, ignoring=left)
    return stalled, judgement.close_lapsed(facts), facts


def last_written(record: Path) -> float:
    """When the conversation last wrote (unix seconds): the newest modification time of its record and of the records
    of its sub-agents (= the `subagents/` folder named like the record, next to it)."""
    newest = record.stat().st_mtime
    for path in record.with_suffix("").joinpath("subagents").rglob("*.jsonl"):
        try:
            newest = max(newest, path.stat().st_mtime)
        except OSError:
            continue
    return newest


@dataclass(frozen=True)
class BackgroundShells:
    """The tools' shells a tab's claude runs in the background, and whether the records the foreground calls are read
    from were all read (False = a shell listed may be that of a foreground call)."""
    shells: list[ToolShell]
    is_complete: bool = True


def background_shells(session_id: str, record: Path) -> BackgroundShells:
    """The tools' shells the tab's claude runs in the background (= what the end of its conversation would stop), the
    foreground calls of its `record` and of its sub-agents left out. Blocking."""
    pid = claude_pid_in_pane(session_id)
    if pid is None:
        return BackgroundShells(shells=[])
    now = time.time()
    rows: list[ProcessRow] = []
    try:
        children = psutil.Process(pid).children()
    except psutil.Error:
        return BackgroundShells(shells=[])
    for child in children:
        try:
            rows.append(ProcessRow(pid=child.pid, parent_pid=pid, command_line=" ".join(child.cmdline()),
                                   elapsed_seconds=now - child.create_time()))
        except psutil.Error:
            # benign: a child that ended while it was read runs nothing the end of the conversation could stop
            continue
    if not tool_shells(rows, pid):
        return BackgroundShells(shells=[])
    # The record is read after the processes: a call that returned in between has lost its shell, dropped at the end.
    found = foreground_calls(record, now)
    shells = [shell for shell in tool_shells(rows, pid, foreground=found.calls) if psutil.pid_exists(shell.pid)]
    return BackgroundShells(shells=shells, is_complete=found.is_complete)


def _log_queued(waiting: list, closing: set[str]) -> None:
    """Say once per conversation that a tab past its line waits because another tab is on its way to a close."""
    for _minus_idle, sid, _reason, pct, key in waiting:
        if key in _queued_logged:
            continue
        _queued_logged.add(key)
        logger.info("rollover: queued session=%s context_pct=%s behind=%s", sid, pct, ",".join(sorted(closing)))


def _log_held(session_id: str, key: str, reason: str, shells: list[ToolShell]) -> None:
    pids = tuple(sorted(shell.pid for shell in shells))
    if _held.get(key) == pids:
        return
    _held[key] = pids
    logger.info("rollover: held session=%s reason=%s background=%s", session_id, reason,
                ",".join(str(pid) for pid in pids))


def _log_lapse(session_id: str, key: str, facts: SleepFacts) -> None:
    if key in _lapse_logged:
        return
    _lapse_logged.add(key)
    logger.info("rollover: lapsed session=%s asks=%s limit_stop=%s quiet_minutes=%s", session_id,
                facts.rollover_asks, bool(facts.ends_in_limit_stop),
                None if facts.quiet_minutes is None else int(facts.quiet_minutes))


async def _ask(sid: str, key: str, reason: str, pct: int | None, idle_minutes: int, now: float, again: bool) -> bool:
    """Type the ask to close into the tab. → whether it was typed."""
    # Imported here: the sleep package reads this module.
    from backend.sleep.sleep_judgement import STALL_MINUTES  # noqa: PLC0415
    meta = sessions_meta.get(sid)
    text = close_envelope(sid, reason, pct, idle_minutes, child=meta is not None and meta.child)
    result = await pty_send(sid, {"text": text, "enter": True}, None)
    if result.get("ok"):
        with _count_lock:
            _pending[key] = _pending.get(key, 0) + 1
        _asked_at[key] = now
        if now - _held_from.get(key, 0) >= STALL_MINUTES * 60:
            _held_from[key] = now
    logger.info("rollover: asked session=%s reason=%s context_pct=%s idle_minutes=%d%s ok=%s",
                sid, reason, pct, idle_minutes, " again=1" if again else "", result.get("ok"))
    return bool(result.get("ok"))


def _has_answered(sid: str, record: Path) -> bool:
    """Whether no word of the operator waits on the tab: none unanswered, none on its way. Blocking."""
    return not is_waiting(operator_waiting(sid, record.stem))


async def _tell_the_held(wanted: list[tuple[float, str, str, int, str]]) -> dict[str, BackgroundShells]:
    """Tell each conversation past its working line that its background commands hold back, once.
    → the shells read, by tab (= the asks that follow read them from here)."""
    shells_of: dict[str, BackgroundShells] = {}
    for _, sid, reason, pct, key in wanted:
        if reason != "context" or not await asyncio.to_thread(claude_in_pane, sid):
            continue
        record = Path(key)
        if await asyncio.to_thread(held_notice.was_told, key, record):
            continue
        held = shells_of[sid] = await asyncio.to_thread(background_shells, sid, record)
        if not held.shells:
            continue
        why_not = (await asyncio.to_thread(held_notice.blocker, sid, record) if held.is_complete
                   else held_notice.UNREAD)
        line = _number((settings_for(sid) or {}).get("working"), "context_pct")
        await held_notice.tell(sid, key, reason, pct, line, held.shells, why_not)
    return shells_of


async def _tell_the_ahead(ahead: list[tuple[str, int, float, str]]) -> None:
    """Tell each conversation between its notice line and its working line, once."""
    for sid, pct, line, key in ahead:
        if await asyncio.to_thread(claude_in_pane, sid):
            await ahead_notice.tell(sid, key, pct, line)


def _moved_since(sid: str, key: str, written: float) -> bool:
    """Whether the tab is at work now, or its record moved since `written` was read of it: what "quiet" rests on, read
    again just before a quiet tab is typed into. A record that cannot be read counts as moved."""
    if is_busy(sid) or sid in _started:
        return True
    try:
        return last_written(Path(key)) != written
    except OSError:
        return True


async def tick() -> str | None:
    """Look over every tab once and ask one tab at most: a new ask first, else once more a tab whose close stalled.
    → the id of the tab asked (None when none was)."""
    # Imported here: the sleep package reads this module.
    from backend.sleep.sleep_judgement import STALL_MINUTES  # noqa: PLC0415
    now = time.time()
    started = set(_started)
    _started.clear()
    records: set[str] = set()
    wanted: list[tuple[float, str, str, int, str]] = []   # (−静かな分数, タブ, 理由, 割合, 記録)
    stalled: list[tuple[float, str, int, str]] = []            # (- quiet minutes, tab, context %, record)
    ahead: list[tuple[str, int, float, str]] = []              # (tab, context %, line of the close, record)
    answered: set[str] = set()         # records the door refused, whose turn with the answer is over
    closing: set[str] = set()          # tabs on their way to a close: while one is, no other tab is asked
    written: dict[str, float] = {}      # each record's last write as this look read it
    for sid in list(sessions_meta):
        cfg = settings_for(sid)
        record = jsonl_watcher.get_jsonl_for(sid) if cfg is not None else None
        if record is None:
            continue
        key = str(record)
        records.add(key)
        if window_state.is_open(sid):
            # Waiting at a permission window: not asked to close, and not a close under way that holds up the others
            # (= the close would be answered at the window, taking its first choice).
            continue
        try:
            written[key] = last_written(record)
            idle_minutes = (now - written[key]) / 60
        except OSError:
            continue
        busy = is_busy(sid) or sid in started
        pct = context_pct_of(sid)
        reason = due(cfg, pct)
        # Read every tab, condition or not: a stalled close is looked at whatever the condition, and after a restart
        # of the backend the asks are only in the record. In a thread: a record seen first is read back from its end,
        # then only from where it stopped, and nothing else waits meanwhile.
        asks = await asyncio.to_thread(close_requests, record)
        await asyncio.to_thread(compact_first.watch, record, sid, _number(cfg.get("working"), "context_pct"), asks)
        # 頼まれて締めへ向かっている。 頼んだ時刻でも数えるのは、 頼んだ直後 (= 推論が始まっても記録がまだ古い) と、
        # 頼んだ後に人が打った時 (= 頼みの数は 0 に戻るが、 列に入った頼みを Claude は人の発話と一緒に読む)
        asked_lately = now - _held_from.get(key, 0) < STALL_MINUTES * 60
        if busy and (asked_lately or (asks and idle_minutes < STALL_MINUTES)):
            closing.add(sid)
        if not asks and (line := ahead_line(cfg, pct)) is not None:
            ahead.append((sid, pct, line, key))
        if (reason is not None and not busy and key in _refused
                and await asyncio.to_thread(_has_answered, sid, record)):
            answered.add(key)
        if reason is not None and (not asks or key in answered):
            wanted.append((-idle_minutes, sid, reason, pct, key))
        elif asks and not busy:
            stalled.append((-idle_minutes, sid, pct, key))
    for table in (_seen, _asked_at, _held_from, _held):
        for key in [k for k in table if k not in records]:
            del table[key]
    for key in [k for k in _pending if k not in records]:
        del _pending[key]
    _refused.intersection_update(records)
    _lapse_logged.intersection_update(records)
    _queued_logged.intersection_update(records)
    held_notice.forget(records)
    ahead_notice.forget(records)
    compact_first.forget(records)
    await _tell_the_ahead(ahead)
    shells_of = await _tell_the_held(wanted)
    if closing:
        # The one tab held for may still be asked again (= the operator typed to it after its ask); two hold up all.
        kept = [entry for entry in wanted if entry[1] in closing] if len(closing) == 1 else []
        _log_queued([entry for entry in wanted if entry not in kept], closing)
        wanted = kept
        stalled = []
    # 口に断られて答え終えたタブを先に。 次に静かなタブを、 静かな時間の長い順に。 推論中のタブはその後。
    for minus_idle, sid, reason, pct, key in sorted(wanted, key=lambda entry: (entry[4] not in answered, entry)):
        if not (key in answered or reask_allowed(_asked_at.get(key), now)):
            continue
        if not await asyncio.to_thread(claude_in_pane, sid):
            continue
        held = shells_of[sid] if sid in shells_of else await asyncio.to_thread(background_shells, sid, Path(key))
        if held.shells:
            _log_held(sid, key, reason, held.shells)
            continue
        _held.pop(key, None)
        if await _ask(sid, key, reason, pct, int(-minus_idle), now, again=False) and key in answered:
            _refused.discard(key)
        return sid
    for minus_idle, sid, pct, key in sorted(stalled):
        if not reask_allowed(_asked_at.get(key), now) or not await asyncio.to_thread(claude_in_pane, sid):
            continue
        is_stalled, lapsed, facts = await asyncio.to_thread(_close_check, sid)
        if lapsed:
            _log_lapse(sid, key, facts)
            continue
        if not is_stalled or facts.rollover_asks != 1 or _moved_since(sid, key, written[key]):
            continue
        # Asked again with its quiet minutes: the screen reads the reason as `idle` or `context` only
        await _ask(sid, key, "idle", pct, int(facts.quiet_minutes or -minus_idle), now, again=True)
        return sid
    return None


async def rollover_loop(interval_sec: float = TICK_SEC) -> None:
    """interval_sec ごとに見回る。 その間にどれかのタブが推論を始めたら、 待たずに見回る。"""
    global _wake
    _wake = asyncio.Event()
    logger.info("rollover_loop started (interval=%ds)", interval_sec)
    try:
        while True:
            try:
                try:
                    await asyncio.wait_for(_wake.wait(), interval_sec)
                except TimeoutError:
                    # benign: the interval elapsed without a turn starting; that is the regular look
                    pass
                _wake.clear()
                await tick()
            except asyncio.CancelledError:
                raise
            except Exception:
                logger.exception("rollover_loop iteration failed")
    except asyncio.CancelledError:
        logger.info("rollover_loop cancelled")
        raise
