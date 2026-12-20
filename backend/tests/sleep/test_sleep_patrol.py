"""The sleep patrol (`sleep/sleep_patrol.py`): a tab seen awake again starts its quiet time over, and each look puts to
sleep the quiet tabs and the children that reported their work done, hands the tabs past the shorter minutes to the
memory loop, and writes how long it took. It reads no memory level (that is `sleep/memory_watch.py`)."""
from __future__ import annotations

import asyncio
import dataclasses
import time

import backend.sleep.memory_watch as memory_watch
import backend.sleep.sleep_mark as sleep_mark
import backend.sleep.sleep_patrol as patrol
import backend.sleep.sleep_sensors as sensors
from backend._common.state import SleepMark, register_session
from backend.sleep import sleep_judgement as j
from backend.sleep.memory_sensor import MemoryFacts
from backend.sleep.record_facts import RecordFacts
from backend.tests.async_run import run


def _asleep(isolated_state):
    tab = register_session("agent_a", title="T")
    tab.sleep = SleepMark(claude_sid="abc", record="/nonexistent/abc.jsonl", slept_at=int(time.time()) - 3600)
    return tab


def test_a_tab_whose_claude_runs_again_loses_its_mark_and_its_quiet_time_starts_over(isolated_state, monkeypatch):
    tab = _asleep(isolated_state)
    monkeypatch.setattr(patrol.input_ready, "is_ready", lambda _sid: True)
    monkeypatch.setattr(sleep_mark, "claude_pid_in_pane", lambda _sid: 4242)
    monkeypatch.setattr(sleep_mark.jsonl_watcher, "get_jsonl_for", lambda _sid: None)
    sensors._woken_at.pop(tab.id, None)
    before = time.time()
    run(patrol._clear_when_awake(tab))
    try:
        assert tab.sleep is None
        assert before <= sensors._woken_at[tab.id] <= time.time()
    finally:
        sensors._woken_at.pop(tab.id, None)


def test_a_tab_whose_claude_has_not_come_up_keeps_its_mark_and_has_no_wake_time(isolated_state, monkeypatch):
    tab = _asleep(isolated_state)
    monkeypatch.setattr(patrol.input_ready, "is_ready", lambda _sid: True)
    monkeypatch.setattr(sleep_mark, "claude_pid_in_pane", lambda _sid: None)
    sensors._woken_at.pop(tab.id, None)
    run(patrol._clear_when_awake(tab))
    assert tab.sleep is not None and tab.id not in sensors._woken_at


def test_a_claude_that_has_not_told_its_start_yet_keeps_the_tab_s_mark(isolated_state, monkeypatch):
    tab = _asleep(isolated_state)
    monkeypatch.setattr(patrol.input_ready, "is_ready", lambda _sid: False)
    monkeypatch.setattr(sleep_mark, "claude_pid_in_pane", lambda _sid: 4242)
    run(patrol._clear_when_awake(tab))
    assert tab.sleep is not None


def test_a_mark_the_hook_took_off_first_is_not_taken_off_again_and_the_quiet_time_is_not_started_over(
        isolated_state, monkeypatch):
    tab = _asleep(isolated_state)
    tab.sleep = None
    monkeypatch.setattr(patrol.input_ready, "is_ready", lambda _sid: True)
    monkeypatch.setattr(sleep_mark, "claude_pid_in_pane", lambda _sid: 4242)
    sensors._woken_at.pop(tab.id, None)
    run(patrol._clear_when_awake(tab))
    assert tab.id not in sensors._woken_at


# --- the look over every tab: ordinary sleeps, reported children and the pressure of memory -------------------------

AWAKE = j.SleepFacts(
    claude_running=True, starting=False, turn_open=False, record_found=True, quiet_minutes=0.0, context_pct=20,
    foreign_processes=(), record=RecordFacts(), on_voice_call=False, rollover_asks=0,
    answered_since_start=True, account_pending=False,
)


class Patrol:
    """The patrol with every read replaced: the quiet minutes of each tab, whether it is a reported child, the agent's
    sleep settings and the swap. The tabs put to sleep and the tabs handed to the memory loop are recorded."""

    def __init__(self, monkeypatch, quiet: dict[str, float], *, reported=(), pressure=10, swap=MemoryFacts()):
        self.quiet, self.slept, self.handed = quiet, [], ()
        self.reported = set(reported)
        monkeypatch.setattr(patrol, "sessions_meta", {sid: _Meta(sid) for sid in quiet})
        monkeypatch.setattr(patrol, "sleep_minutes", lambda _sid: 60)
        monkeypatch.setattr(patrol, "pressure_minutes", lambda _sid: pressure)
        monkeypatch.setattr(patrol, "_has_reported", lambda meta: meta.id in self.reported)
        monkeypatch.setattr(patrol, "_record_of", lambda _sid: RecordFacts())
        monkeypatch.setattr(patrol, "gather", lambda sid, *_args: dataclasses.replace(AWAKE, quiet_minutes=quiet[sid]))
        monkeypatch.setattr(patrol, "read_memory", lambda: swap)
        monkeypatch.setattr(memory_watch, "set_candidates", lambda candidates: setattr(self, "handed", candidates))
        monkeypatch.setattr(memory_watch, "note_swap", lambda _facts: None)

        async def put_to_sleep(sid, minutes, **flags):
            self.slept.append((sid, minutes, tuple(sorted(name for name, on in flags.items() if on))))
            return True
        monkeypatch.setattr(patrol, "put_to_sleep", put_to_sleep)

    def look(self) -> list[tuple]:
        self.slept = []
        run(patrol.tick())
        return self.slept


@dataclasses.dataclass
class _Meta:
    id: str
    sleep: object = None


def test_a_tab_quiet_for_the_agent_s_minutes_sleeps_and_a_shorter_one_does_not(monkeypatch):
    look = Patrol(monkeypatch, {"a": 61.0, "b": 30.0})
    assert look.look() == [("a", 60, ())]


def test_a_reported_child_sleeps_after_a_few_quiet_minutes(monkeypatch):
    look = Patrol(monkeypatch, {"child": float(j.REPORTED_QUIET_MINUTES), "other": 6.0}, reported={"child"})
    assert look.look() == [("child", j.REPORTED_QUIET_MINUTES, ("reported",))]


def test_the_tabs_past_the_shorter_minutes_are_handed_to_the_memory_loop_and_the_look_sleeps_none_of_them(monkeypatch):
    look = Patrol(monkeypatch, {"a": 12.0, "b": 45.0, "c": 5.0})
    assert look.look() == []
    assert look.handed == (j.PressureCandidate("a", 12.0, 10), j.PressureCandidate("b", 45.0, 10))


def test_without_pressure_minutes_no_tab_is_handed_over_and_none_sleeps_sooner(monkeypatch):
    look = Patrol(monkeypatch, {"a": 45.0}, pressure=None)
    assert look.look() == [] and look.handed == ()


def test_a_tab_that_sleeps_in_the_look_is_not_handed_over(monkeypatch):
    look = Patrol(monkeypatch, {"a": 61.0, "b": 30.0})
    assert look.look() == [("a", 60, ())] and [c.session_id for c in look.handed] == ["b"]


def test_the_look_writes_no_level_line_and_the_swap_read_back_when_there_was_some(monkeypatch, caplog):
    caplog.set_level("INFO", logger="backend.sleep.sleep_patrol")
    Patrol(monkeypatch, {"a": 1.0}, swap=MemoryFacts(swapins_mb=0.2, swap_used_mb=9000.0)).look()
    assert not [r for r in caplog.records if r.getMessage().startswith("sleep: memory")]
    Patrol(monkeypatch, {"a": 1.0}, swap=MemoryFacts(swapins_mb=340.4, swap_used_mb=9866.6)).look()
    lines = [r.getMessage() for r in caplog.records if r.getMessage().startswith("sleep: memory")]
    assert lines == ["sleep: memory swapins_mb=340 swap_used_mb=9867"]


def test_the_warm_reads_the_mark_the_memory_loop_set(monkeypatch):
    monkeypatch.setattr(memory_watch, "_short", False)
    assert not patrol.machine_is_short_of_memory()
    monkeypatch.setattr(memory_watch, "_short", True)
    assert patrol.machine_is_short_of_memory()


def test_every_look_writes_how_long_it_took_and_a_look_over_the_interval_is_a_warning(caplog):
    caplog.set_level("INFO", logger="backend.sleep.sleep_patrol")
    patrol._write_look_seconds(2.0, 60.0)
    patrol._write_look_seconds(61.0, 60.0)
    assert [(r.levelname, r.getMessage().split(",")[0]) for r in caplog.records] == [
        ("INFO", "sleep: look took 2.0s"), ("WARNING", "sleep: look took 61.0s")]


def test_the_first_look_is_made_at_once_and_the_next_after_the_interval(monkeypatch):
    looks: list[str] = []

    async def tick():
        looks.append("look")
        return []
    monkeypatch.setattr(patrol, "tick", tick)

    async def drive():
        task = asyncio.create_task(patrol.sleep_loop(interval_sec=3600))
        await asyncio.sleep(0.05)
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
    run(drive())
    assert looks == ["look"]
