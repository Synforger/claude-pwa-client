"""What the sleep sensors read (`sleep/sleep_sensors.py`): the record, its sub-agents' records, the process tree, and the
order in which the facts of a tab are read."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

from datetime import datetime, timezone

import pytest

from backend.cache_warm.warm_envelope import warm_envelope
from backend.sleep import sleep_judgement as j
from backend.sleep import sleep_sensors as sensors
from backend.sleep.record_facts import RecordFacts


def _line(row: dict) -> bytes:
    return json.dumps(row).encode() + b"\n"


PROMPT = {"type": "user", "message": {"content": "go"}}
WAKEUP = {"type": "assistant", "message": {"content": [{"type": "tool_use", "id": "t", "name": "ScheduleWakeup"}]}}
RESULT = {"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": "t", "content": "ok"}]}}
DONE = {"type": "assistant", "message": {"content": [{"type": "text", "text": "done"}]}}


@pytest.fixture(autouse=True)
def _fresh_scans():
    sensors._scans.clear()
    yield
    sensors._scans.clear()


def test_a_record_is_read_and_a_later_write_reads_only_the_new_rows(tmp_path):
    record = tmp_path / "c.jsonl"
    record.write_bytes(_line(PROMPT) + _line(WAKEUP) + _line(RESULT) + _line(DONE))
    assert sensors.record_facts_of(record).wakeup_pending is True
    offset = sensors._scans[str(record)][0]
    assert offset == record.stat().st_size
    with record.open("ab") as fh:
        fh.write(_line(PROMPT))
    assert sensors.record_facts_of(record).wakeup_pending is False
    assert sensors._scans[str(record)][0] == record.stat().st_size


def test_a_line_still_being_written_is_left_for_the_next_look(tmp_path):
    record = tmp_path / "c.jsonl"
    whole = _line(WAKEUP)
    record.write_bytes(_line(PROMPT) + whole[: len(whole) // 2])
    assert sensors.record_facts_of(record).wakeup_pending is False
    record.write_bytes(_line(PROMPT) + whole)
    assert sensors.record_facts_of(record).wakeup_pending is True


def test_a_record_is_read_in_pieces_without_losing_a_line_on_the_seams(tmp_path, monkeypatch):
    monkeypatch.setattr(sensors, "READ_CHUNK_BYTES", 7)
    record = tmp_path / "c.jsonl"
    rows = [PROMPT, WAKEUP, RESULT, DONE, PROMPT, WAKEUP]
    record.write_bytes(b"".join(_line(row) for row in rows))
    facts = sensors.record_facts_of(record)
    assert facts == RecordFacts(cron_open=0, wakeup_pending=True, awaiting_tool_result=True)
    assert sensors._scans[str(record)][0] == record.stat().st_size


def test_a_record_that_shrank_is_read_again_from_its_start(tmp_path):
    record = tmp_path / "c.jsonl"
    record.write_bytes(_line(PROMPT) + _line(WAKEUP) + _line(RESULT) + _line(DONE))
    assert sensors.record_facts_of(record).wakeup_pending is True
    record.write_bytes(_line(PROMPT))
    assert sensors.record_facts_of(record) == RecordFacts()


def test_a_line_that_is_not_json_is_skipped(tmp_path):
    record = tmp_path / "c.jsonl"
    record.write_bytes(b"{not json\n" + _line(WAKEUP))
    assert sensors.record_facts_of(record).wakeup_pending is True


def test_the_returned_facts_are_a_copy(tmp_path):
    record = tmp_path / "c.jsonl"
    record.write_bytes(_line(WAKEUP))
    sensors.record_facts_of(record).wakeup_pending = False
    assert sensors.record_facts_of(record).wakeup_pending is True


# --- when the conversation last did anything ---


def _stamped(row: dict, at: float) -> dict:
    """`row` with the ISO time Claude Code writes on it."""
    return {**row, "timestamp": datetime.fromtimestamp(at, tz=timezone.utc).isoformat().replace("+00:00", "Z")}


def _activity(record: Path) -> float:
    return sensors.last_activity(record, sensors.record_facts_of(record))


def test_activity_is_the_newest_row_time_not_the_file_s_modification_time(tmp_path):
    # a running claude rewrites its record without adding a row: the file is new, the conversation is not
    record = tmp_path / "c.jsonl"
    record.write_bytes(_line(_stamped(PROMPT, 1000)) + _line(_stamped(DONE, 2000)))
    os.utime(record, (9000, 9000))
    assert _activity(record) == 2000


def test_activity_counts_the_rows_of_the_sub_agents(tmp_path):
    record = tmp_path / "c.jsonl"
    record.write_bytes(_line(_stamped(PROMPT, 1000)))
    sub = tmp_path / "c" / "subagents"
    sub.mkdir(parents=True)
    (sub / "agent-1.jsonl").write_bytes(_line({**_stamped(DONE, 5000), "isSidechain": True}))
    os.utime(sub / "agent-1.jsonl", (100, 100))
    assert _activity(record) == 5000


def test_an_old_sub_agent_record_does_not_make_the_record_look_newer(tmp_path):
    record = tmp_path / "c.jsonl"
    record.write_bytes(_line(_stamped(DONE, 9000)))
    (tmp_path / "c" / "subagents").mkdir(parents=True)
    (tmp_path / "c" / "subagents" / "agent-1.jsonl").write_bytes(_line(_stamped(DONE, 100)))
    assert _activity(record) == 9000


def test_a_record_without_row_times_counts_by_its_modification_time(tmp_path):
    record = tmp_path / "c.jsonl"
    record.write_bytes(_line(PROMPT))
    os.utime(record, (1234, 1234))
    assert _activity(record) == 1234


def _warmed_record(path: Path, now: float, *, real: float = 3600, warm: float = 300) -> None:
    """A record whose last real row is `real` seconds old and whose warm (envelope, `warm-ok`, a system row) is
    `warm` seconds old."""
    envelope = {"type": "user", "origin": {"kind": "human"}, "message": {"content": warm_envelope(1, 4)}}
    ok = {"type": "assistant", "message": {"content": [{"type": "text", "text": "warm-ok"}], "usage": {"input_tokens": 1}}}
    path.write_bytes(_line(_stamped(PROMPT, now - real - 60)) + _line(_stamped(DONE, now - real))
                     + _line(_stamped(envelope, now - warm - 2)) + _line(_stamped(ok, now - warm - 1))
                     + _line(_stamped({"type": "system", "subtype": "informational", "content": "x"}, now - warm)))


def test_the_rows_of_a_warm_that_went_as_asked_do_not_move_the_activity(tmp_path):
    record = tmp_path / "c.jsonl"
    now = time.time()
    _warmed_record(record, now)
    assert _activity(record) == pytest.approx(now - 3600, abs=1)
    assert sensors.last_activities(record, sensors.record_facts_of(record)) == (
        pytest.approx(now - 3600, abs=1), pytest.approx(now - 300, abs=1))


def test_a_sub_agent_s_rows_count_in_both_times_as_they_are(tmp_path):
    record = tmp_path / "c.jsonl"
    now = time.time()
    _warmed_record(record, now)
    sub = tmp_path / "c" / "subagents"
    sub.mkdir(parents=True)
    (sub / "agent-1.jsonl").write_bytes(_line({**_stamped(DONE, now - 1200), "isSidechain": True}))
    assert sensors.last_activities(record, sensors.record_facts_of(record)) == (
        pytest.approx(now - 1200, abs=1), pytest.approx(now - 300, abs=1))


def test_a_record_of_a_warm_only_has_no_activity_that_keeps_a_tab_awake(tmp_path):
    # no real row to count from: not the file's modification time, which the warm's own write moved
    record = tmp_path / "c.jsonl"
    now = time.time()
    envelope = {"type": "user", "origin": {"kind": "human"}, "message": {"content": warm_envelope(1, 4)}}
    record.write_bytes(_line(_stamped(envelope, now - 100)))
    assert sensors.last_activity(record, sensors.record_facts_of(record)) is None
    assert sensors.last_activities(record, sensors.record_facts_of(record))[1] == pytest.approx(now - 100, abs=1)


def test_a_record_read_in_pieces_gives_the_same_activity_as_one_read_whole(tmp_path, monkeypatch):
    record = tmp_path / "c.jsonl"
    now = time.time()
    _warmed_record(record, now)
    whole = sensors.last_activities(record, sensors.record_facts_of(record))
    sensors._scans.clear()
    monkeypatch.setattr(sensors, "READ_CHUNK_BYTES", 50)
    assert sensors.last_activities(record, sensors.record_facts_of(record)) == whole
    sensors._scans.clear()
    raw = record.read_bytes()
    record.write_bytes(raw[:len(raw) // 2])                    # a first look at part of the record, then the rest
    sensors.record_facts_of(record)
    record.write_bytes(raw)
    assert sensors.last_activities(record, sensors.record_facts_of(record)) == whole


def test_a_tab_whose_record_was_only_rewritten_is_quiet(monkeypatch, tmp_path):
    _stand_in(monkeypatch, tmp_path)
    record = tmp_path / "c.jsonl"                         # the record the stand-in answers with
    two_hours_ago = time.time() - 7200
    record.write_bytes(_line(_stamped(PROMPT, two_hours_ago)) + _line(_stamped(DONE, two_hours_ago)))
    os.utime(record, None)                                # rewritten just now, two hours after its last row
    facts = sensors.gather("ses_x", 60)
    assert facts.quiet_minutes > 100 and j.judge(facts, 60) == ()


# --- the processes under a claude ---


def test_the_process_tree_lists_what_runs_under_a_claude():
    child = subprocess.Popen(["sh", "-c", "sleep 30 & wait"])
    try:
        deadline = time.time() + 5
        names: tuple[str, ...] = ()
        while time.time() < deadline and "sleep" not in names:
            tree = sensors.process_tree(os.getpid())
            names = j.foreign_processes(tree)
            time.sleep(0.05)
        assert "sleep" in names
    finally:
        child.kill()
        child.wait()


def test_a_process_that_is_gone_has_no_tree():
    assert sensors.process_tree(2 ** 22 + 12345) == ()


def _tree_with(name: str, child: str | None = None) -> tuple:
    """The nodes right under this process whose names hold `name`, waiting until the process shows, and, with `child`,
    until it has started the process of that name (a shell shows before the command it runs does)."""
    deadline = time.time() + 5
    while time.time() < deadline:
        tree = tuple(node for node in sensors.process_tree(os.getpid()) if name in node.names
                     and (child is None or any(child in under.names for under in node.children)))
        if tree:
            return tree
        time.sleep(0.05)
    return ()


def test_a_server_kept_under_the_claude_is_not_work(tmp_path):
    script = tmp_path / "reaper-mcp"
    script.write_text("import time; time.sleep(30)\n")
    child = subprocess.Popen([sys.executable, str(script)])
    try:
        tree = _tree_with("reaper-mcp")
        assert tree and j.foreign_processes(tree) == ()
    finally:
        child.kill()
        child.wait()


def test_a_command_run_in_a_shell_is_work():
    child = subprocess.Popen(["/bin/sh", "-c", "sleep 30 && true"])     # a list, as Claude's Bash tool runs: the shell stays
    try:
        tree = _tree_with("sh", child="sleep")
        work = j.foreign_processes(tree)                    # /bin/sh is bash on macOS and dash on Linux
        assert tree and work[0] in j.SHELLS and work[1:] == ("sleep",)
    finally:
        child.kill()
        child.wait()


# --- the order of reading ---


def _stand_in(monkeypatch, tmp_path: Path, **over):
    """Everything `gather` reads, replaced; `over` changes single answers."""
    record = tmp_path / "c.jsonl"
    record.write_bytes(_line(PROMPT) + _line(DONE))
    os.utime(record, (time.time() - 7200, time.time() - 7200))
    calls: list[str] = []
    answers = {
        "pid": 4242, "ready": True, "busy": False, "queued": 0, "call": False, "pct": 10, "asked": 0,
        "tree": (), "record": record, "started": 0.0, **over,
    }

    def note(name, value):
        def read(*_args):
            calls.append(name)
            return value
        return read

    monkeypatch.setattr(sensors, "claude_pid_in_pane", note("pid", answers["pid"]))
    monkeypatch.setattr(sensors.input_ready, "is_ready", note("ready", answers["ready"]))
    monkeypatch.setattr(sensors, "is_busy", note("busy", answers["busy"]))
    monkeypatch.setattr(sensors, "is_session_on_call", note("call", answers["call"]))
    monkeypatch.setattr(sensors.jsonl_watcher, "get_jsonl_for", note("record", answers["record"]))
    monkeypatch.setattr(sensors, "context_pct_of", note("pct", answers["pct"]))
    monkeypatch.setattr(sensors.rollover, "close_requests", note("asked", answers["asked"]))
    monkeypatch.setattr(sensors, "process_tree", note("tree", answers["tree"]))
    monkeypatch.setattr(sensors, "claude_started_at", lambda _pid: answers["started"])
    sensors.stream_states.pop("ses_x", None)
    return calls


def test_a_tab_that_may_sleep_has_all_its_facts_read(monkeypatch, tmp_path):
    calls = _stand_in(monkeypatch, tmp_path)
    facts = sensors.gather("ses_x", 60)
    assert j.judge(facts, 60) == ()
    assert facts.foreign_processes == () and facts.record == RecordFacts() and facts.quiet_minutes > 100
    assert calls[-1] == "tree"


def test_a_tab_whose_claude_keeps_only_servers_is_at_a_break_for_the_watch(monkeypatch, tmp_path):
    # the break the child watch and the account fallback read (= a sleep by hand): MCP servers do not hold it off
    servers = (j.ProcessNode(names=("Python", "reaper-mcp")), j.ProcessNode(names=("node", "index.js")))
    _stand_in(monkeypatch, tmp_path, tree=servers)
    assert j.judge(sensors.gather("ses_x", 0, by_hand=True), 0, by_hand=True) == ()


def test_a_command_under_the_claude_holds_off_the_break(monkeypatch, tmp_path):
    command = (j.ProcessNode(names=("zsh", "source"), children=(j.ProcessNode(names=("sleep",)),)),)
    _stand_in(monkeypatch, tmp_path, tree=command)
    assert j.judge(sensors.gather("ses_x", 0, by_hand=True), 0, by_hand=True) == (j.PROCESSES_RUNNING,)


def test_a_tab_without_a_claude_costs_one_process_lookup(monkeypatch, tmp_path):
    calls = _stand_in(monkeypatch, tmp_path, pid=None)
    assert sensors.gather("ses_x", 60) == j.SleepFacts(claude_running=False)
    assert calls == ["pid"]


def test_a_tab_that_is_answering_is_not_read_further(monkeypatch, tmp_path):
    calls = _stand_in(monkeypatch, tmp_path, busy=True)
    facts = sensors.gather("ses_x", 60)
    assert j.judge(facts, 60) == (j.TURN_OPEN,)
    assert "record" not in calls and "tree" not in calls


def test_a_tab_with_a_message_queued_behind_its_turn_is_open(monkeypatch, tmp_path):
    from backend._common.state import StreamState  # noqa: PLC0415
    _stand_in(monkeypatch, tmp_path)
    sensors.stream_states["ses_x"] = StreamState(queued_sends=1)
    try:
        assert j.judge(sensors.gather("ses_x", 60), 60) == (j.TURN_OPEN,)
    finally:
        sensors.stream_states.pop("ses_x", None)


def test_a_tab_that_is_not_quiet_is_not_read_for_processes(monkeypatch, tmp_path):
    calls = _stand_in(monkeypatch, tmp_path)
    facts = sensors.gather("ses_x", 60 * 24)
    assert j.judge(facts, 60 * 24) == (j.NOT_QUIET,)
    assert "tree" not in calls and "pct" not in calls


def test_a_tab_with_a_command_running_is_left_awake(monkeypatch, tmp_path):
    _stand_in(monkeypatch, tmp_path, tree=(j.ProcessNode(names=("zsh",), children=(j.ProcessNode(names=("python3",)),)),))
    assert j.judge(sensors.gather("ses_x", 60), 60) == (j.PROCESSES_RUNNING,)


def test_a_tab_without_a_record_is_left_awake(monkeypatch, tmp_path):
    _stand_in(monkeypatch, tmp_path, record=None)
    assert j.judge(sensors.gather("ses_x", 60), 60) == (j.NO_RECORD,)


def test_a_tab_whose_rollover_was_asked_is_left_awake(monkeypatch, tmp_path):
    _stand_in(monkeypatch, tmp_path, asked=1)
    assert j.judge(sensors.gather("ses_x", 60), 60) == (j.ROLLING_OVER,)


def test_a_tab_still_starting_is_left_awake(monkeypatch, tmp_path):
    _stand_in(monkeypatch, tmp_path, ready=False)
    assert j.judge(sensors.gather("ses_x", 60), 60) == (j.STARTING,)


def test_a_tab_a_limit_stopped_is_read_past_its_open_turn_to_the_processes_under_it(monkeypatch, tmp_path):
    calls = _stand_in(monkeypatch, tmp_path, busy=True, ready=False, tree=(j.ProcessNode(names=("zsh",), children=(j.ProcessNode(names=("sleep",)),)),))
    facts = sensors.gather("ses_x", 0, by_hand=True, stopped_by_limit=True)
    assert "record" in calls and calls[-1] == "tree"
    assert j.judge(facts, 0, by_hand=True, stopped_by_limit=True) == (j.PROCESSES_RUNNING,)
    # asked without the stop, the same tab is not read further than its open turn
    calls.clear()
    assert j.judge(sensors.gather("ses_x", 0, by_hand=True), 0, by_hand=True) == (j.STARTING, j.TURN_OPEN)
    assert "tree" not in calls


def test_a_warmed_tab_is_quiet_from_its_last_real_row_and_may_sleep_after_the_minutes(monkeypatch, tmp_path):
    _stand_in(monkeypatch, tmp_path)
    _warmed_record(tmp_path / "c.jsonl", time.time(), real=61 * 60)          # a warm five minutes ago, a row 61 ago
    sensors._woken_at.pop("ses_x", None)
    facts = sensors.gather("ses_x", 60)
    assert 60 < facts.quiet_minutes < 62 and j.judge(facts, 60) == ()
    assert 4 < facts.last_row_quiet_minutes < 6                              # the cache is five minutes old


def test_a_warmed_tab_whose_last_real_row_is_newer_than_the_minutes_stays_awake(monkeypatch, tmp_path):
    _stand_in(monkeypatch, tmp_path)
    _warmed_record(tmp_path / "c.jsonl", time.time(), real=56 * 60)
    facts = sensors.gather("ses_x", 60)
    assert j.judge(facts, 60) == (j.NOT_QUIET,)


def test_the_quiet_time_after_a_request_to_close_counts_from_the_request_s_row_not_the_warm(monkeypatch, tmp_path):
    # the rollover's request is a prompt: it ends the warm's turn, so a stalled close is timed from it
    _stand_in(monkeypatch, tmp_path)
    now = time.time()
    _warmed_record(tmp_path / "c.jsonl", now)
    with (tmp_path / "c.jsonl").open("ab") as fh:
        fh.write(_line(_stamped(PROMPT, now - 600)))
    assert 9 < sensors.gather("ses_x", 60).quiet_minutes < 11


def test_the_rows_of_a_warm_do_not_count_as_the_tab_having_answered_since_it_started(monkeypatch, tmp_path):
    started = time.time() - 1800                       # started 30 minutes ago; the real rows are an hour old
    _stand_in(monkeypatch, tmp_path, started=started)
    _warmed_record(tmp_path / "c.jsonl", time.time())
    assert sensors.gather("ses_x", 0, by_hand=True).answered_since_start is False
    _stand_in(monkeypatch, tmp_path, started=started)
    with (tmp_path / "c.jsonl").open("ab") as fh:
        fh.write(_line(_stamped(PROMPT, time.time() - 60)))
    sensors._scans.clear()
    assert sensors.gather("ses_x", 0, by_hand=True).answered_since_start is True


def test_a_tab_that_just_woke_is_quiet_from_zero_though_its_rows_are_old(monkeypatch, tmp_path):
    _stand_in(monkeypatch, tmp_path)
    sensors._woken_at.pop("ses_x", None)
    assert sensors.gather("ses_x", 60).quiet_minutes > 100                  # the record is two hours old
    sensors.note_woken("ses_x")
    try:
        assert sensors.gather("ses_x", 60).quiet_minutes < 1
        sensors.note_woken("ses_x", time.time() - 600)
        assert 9 < sensors.gather("ses_x", 60).quiet_minutes < 11          # measured from the time it woke
    finally:
        sensors._woken_at.pop("ses_x", None)


def test_a_row_newer_than_the_wake_is_what_the_quiet_time_is_measured_from(monkeypatch, tmp_path):
    _stand_in(monkeypatch, tmp_path)
    sensors.note_woken("ses_x", time.time() - 7 * 3600)                     # woke long ago: the rows are newer
    try:
        assert 100 < sensors.gather("ses_x", 60).quiet_minutes < 130
    finally:
        sensors._woken_at.pop("ses_x", None)


def test_a_claude_started_after_the_newest_row_is_quiet_from_its_start(monkeypatch, tmp_path):
    # a tab woken before a restart of the backend (= the wake noted in memory is gone), or whose claude was started
    # again: the rows are two hours old, the claude five minutes
    _stand_in(monkeypatch, tmp_path, started=time.time() - 300)
    sensors._woken_at.pop("ses_x", None)
    assert 4 < sensors.gather("ses_x", 60).quiet_minutes < 6


def test_the_start_of_a_running_process_is_read_and_a_missing_one_is_none():
    assert time.time() - 86400 * 365 < sensors.claude_started_at(os.getpid()) <= time.time()
    assert sensors.claude_started_at(2 ** 22 + 12345) == 0.0


def test_a_tab_whose_conversation_has_a_row_since_its_claude_started_has_answered(monkeypatch, tmp_path):
    _stand_in(monkeypatch, tmp_path, started=time.time() - 3 * 86400)
    assert sensors.gather("ses_x", 60).answered_since_start is True


def test_a_tab_started_after_its_last_row_has_not_answered_yet(monkeypatch, tmp_path):
    _stand_in(monkeypatch, tmp_path, started=time.time())
    assert sensors.gather("ses_x", 0, by_hand=True).answered_since_start is False


CRON = {"type": "assistant", "message": {"content": [{"type": "tool_use", "id": "c", "name": "CronCreate"}]}}


def test_a_record_read_from_several_threads_at_once_counts_each_row_once(tmp_path, monkeypatch):
    """The sleep, the account patrols and the rollover watch read the same record from their threads."""
    import threading

    monkeypatch.setattr(sensors, "READ_CHUNK_BYTES", 64)     # many pieces, so the readers overlap
    record = tmp_path / "c.jsonl"
    record.write_bytes(_line(PROMPT) + b"".join(_line(CRON) for _ in range(200)))
    start = threading.Barrier(8)
    counts: list[int] = []

    def read() -> None:
        start.wait()
        counts.append(sensors.record_facts_of(record).cron_open)

    readers = [threading.Thread(target=read) for _ in range(8)]
    for reader in readers:
        reader.start()
    for reader in readers:
        reader.join()
    assert counts == [200] * 8


def test_a_tab_whose_ask_to_close_lapsed_is_read_past_its_close(monkeypatch, tmp_path):
    """Asked twice and quiet: the close no longer keeps the tab awake, and every fact is read."""
    calls = _stand_in(monkeypatch, tmp_path, asked=2, pct=70)
    facts = sensors.gather("ses_x", 60)
    assert facts.rollover_asks == 2 and facts.ends_in_limit_stop is False
    assert j.judge(facts, 60) == ()
    assert calls[-1] == "tree"


def test_a_tab_at_a_permission_window_is_read_as_open_and_is_left_awake_at_the_first_look(monkeypatch, tmp_path):
    """The window is the cheapest fact: the reading stops there, before the record is opened."""
    calls = _stand_in(monkeypatch, tmp_path)
    monkeypatch.setattr(sensors.window_state, "is_open", lambda _sid: True)
    facts = sensors.gather("ses_x", 60)
    assert facts.permission_open is True
    assert j.PERMISSION_OPEN in j.judge(facts, 60, by_hand=True)
    assert "record" not in calls


def test_read_all_reads_past_a_condition_that_fails(monkeypatch, tmp_path):
    """The warm names every reason: a tab that is answering still has its record and processes read."""
    calls = _stand_in(monkeypatch, tmp_path, busy=True)
    assert sensors.gather("ses_x", 60).record is None
    facts = sensors.gather("ses_x", 0, read_all=True)
    assert facts.turn_open and facts.record is not None and calls[-1] == "tree"
