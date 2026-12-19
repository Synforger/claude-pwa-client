"""The load watch writes the state file every look, tells the tabs that own long heavy bundles above the line at most
once every `notify_minutes` without waking a sleeping tab, and wakes the stopped tabs one at a time under the line
(`machine_load/load_watch.py`). The machine is a sample file (`CPC_LOAD_SAMPLE_FILE`), the settings, state and record
files are real files under a platform root of the test, and the messages sent are kept instead of typed. The guard is
a fake one (`guard_world.py`) with no boundary until a test makes one, and every tab has a conversation."""
from __future__ import annotations

import asyncio
import json
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

import backend.machine_load.load_watch as watch
import backend.machine_load.reader_masks as reader_masks
import backend.machine_load.watch_sensors as sensors
from backend._common import paths
from backend._common.state import SleepMark, register_session, sessions_meta
from backend.machine_load.blocked_store import BLOCKED_FILE
from backend.machine_load.line_state import STATE_FILE
from backend.terminal.receipt import Stage
from backend.tests.async_run import run
from backend.tests.machine_load.guard_world import GuardWorld
from backend.tests.machine_load.load_samples import BUSY_OUTSIDE, SPOTLIGHT, TODAY, process, write_sample

SETTINGS = """
[line]
tab_ratio = 0.75
tab_exit_ratio = 0.6
pressure_stop = 4
[bundles]
cpu_percent = 50
age_minutes = {age}
notify_minutes = 15
{notify}"""
#: The settings' last tab to tell: the tab of this tier
NOTIFY = """[notify]
platform_tier = "tiers/platform"
"""


#: How many busy loops the child runs by default: 7 at 99% CPU are 6.93 cores, over the 6.0 the tabs may use of 8
LOOP_COUNT = 7


def _machine(child: str, parent: str, *, load1: float = 14.0, loop_age: float = 1200.0, loops: int = LOOP_COUNT,
             outside_percent: float = 100.0) -> dict:
    """8 cores; the child's busy loops (group 299, its shell gone, `loops` processes at 99% CPU) and a virtual machine
    at `outside_percent` CPU outside the tabs."""
    return {
        "load": [load1, 8.0, 6.0], "cores": 8, "pressure": 1,
        "processes": [
            *(process(300 + index, 299, 1, 99.0, "python3", "python3 -c while True: pass", tab=child,
                      parent_tab=parent, elapsed_seconds=loop_age) for index in range(loops)),
            process(400, 400, 1, outside_percent, "QEMULauncher", "/Applications/UTM.app/QEMULauncher",
                    elapsed_seconds=7200.0),
        ],
        "cwds": {"300": "/work/repo"},
    }


@pytest.fixture(autouse=True)
def guard(tmp_path, monkeypatch):
    """The fake guard, and a conversation `conv-<tab id>` for every tab."""
    monkeypatch.setattr(reader_masks, "jsonl_path_for_session", lambda tab: Path(f"/records/conv-{tab}.jsonl"))
    return GuardWorld(tmp_path / "guard", monkeypatch)


@pytest.fixture
def env(tmp_path, monkeypatch, isolated_state):
    """A parent tab, its child (which owns the busy loop) and the platform's tab, all awake, on a machine above the
    line (the tabs' own 6.93 cores of the 6.0 that stops)."""
    root = tmp_path / "root"
    (root / "manifest").mkdir(parents=True)
    monkeypatch.setenv("AGENT_PLATFORM_ROOT", str(root))
    monkeypatch.setattr(paths, "DATA_DIR", tmp_path / "data")
    monkeypatch.setattr(paths, "SESSION_META_PATH", tmp_path / "data" / "session_meta.json")
    parent = register_session("agent_a", title="Head", tier="tiers/work/tiers/S")
    child = register_session("agent_a", title="Busy child", child=True, parent_id=parent.id,
                             tier="tiers/work/tiers/S")
    platform = register_session("agent_a", title="Platform", tier="tiers/platform")
    env = SimpleNamespace(root=root, tmp=tmp_path, parent=parent, child=child, platform=platform, sent=[],
                          awake={parent.id, child.id, platform.id}, deliver=True)

    def machine(**kwargs) -> None:
        monkeypatch.setenv("CPC_LOAD_SAMPLE_FILE",
                           str(write_sample(tmp_path, _machine(child.id, parent.id, **kwargs))))

    def settings(age: float = 10, notify: str = NOTIFY) -> None:
        (root / "manifest" / "load-line.toml").write_text(SETTINGS.format(age=age, notify=notify), encoding="utf-8")

    env.machine, env.settings = machine, settings
    machine()
    settings()
    monkeypatch.setattr(sensors, "claude_in_pane", lambda sid: sid in env.awake)

    async def _send(session_id, text):
        env.sent.append((session_id, text))
        return Stage.DELIVERED if env.deliver is True else Stage.GATED if env.deliver == "gated" else (
            Stage.MAYBE_TYPED if env.deliver == "maybe" else Stage.NOT_TYPED)
    monkeypatch.setattr(watch, "send_to_tab", _send)
    watch.forget_state()
    yield env
    watch.forget_state()


def _state_file(env) -> dict:
    return json.loads((env.root / STATE_FILE).read_text(encoding="utf-8"))


def _to(env) -> list[str]:
    return [tab for tab, _ in env.sent]


def _block(env, *rows: tuple[str | None, str]) -> None:
    path = env.root / BLOCKED_FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        for tab, command in rows:
            handle.write(json.dumps({"at": "t", "session_id": "c", "tab": tab, "cwd": "/w", "command": command}) + "\n")


def _wait(env, tab: str, sentence: str) -> None:
    """A row `tabs load-wait` adds."""
    path = env.root / BLOCKED_FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps({"at": "t", "session_id": None, "tab": tab, "cwd": "/w", "command": sentence,
                                 "kind": "wait"}) + "\n")


# --- the state file ---

def test_each_look_writes_the_machine_and_its_state(env):
    look = run(watch.look_once())
    written = _state_file(env)
    assert look.state == written["state"] == "stop"
    assert written["load1"] == 14.0 and written["tab_load"] == 6.93 and written["cores"] == 8
    loop = next(entry for entry in written["top"] if entry["tab"] == env.child.id)
    assert written["at"] and loop["orphaned"] is True and loop["parent"] == env.parent.id
    assert not list((env.root / STATE_FILE).parent.glob("*.tmp"))     # no temporary file is left beside it


def test_the_state_goes_down_by_the_line_out(env):
    assert run(watch.look_once()).state == "stop"
    env.machine(loops=5)                                              # tabs' own 4.95: not under the line out of 4.8
    assert run(watch.look_once()).state == "stop"
    env.machine(loops=4)                                              # tabs' own 3.96: under the line out of 4.8
    assert run(watch.look_once()).state == "narrow"                   # the machine's 4.96 is still over 4.8
    env.machine(loops=3)                                              # the machine's 3.97: under the line out
    assert run(watch.look_once()).state == "under" and _state_file(env)["state"] == "under"


def test_a_machine_busy_outside_the_tabs_is_narrow_and_not_stop(env):
    env.machine(loops=1, outside_percent=600.0)                       # the tabs' own 0.99, the machine's 6.99 of 6.0
    look = run(watch.look_once())
    assert look.state == "narrow" and _state_file(env)["tab_load"] == 0.99


def test_a_machine_with_one_outside_bundle_over_the_line_in_is_narrow_whatever_its_1_minute_load(env, monkeypatch):
    monkeypatch.setenv("CPC_LOAD_SAMPLE_FILE", str(write_sample(env.tmp, BUSY_OUTSIDE)))
    assert run(watch.look_once()).state == "narrow"
    written = _state_file(env)
    assert written["load1"] == 3.0 and written["tab_load"] < 1 and written["outside_load"] == 6.5


@pytest.mark.parametrize(("sample", "load1", "outside_load"), [(SPOTLIGHT, 15.4, 3.02), (TODAY, 9.38, 2.62)])
def test_spotlight_busy_beside_idle_tabs_is_under_whatever_its_1_minute_load(env, monkeypatch, sample, load1,
                                                                         outside_load):
    monkeypatch.setenv("CPC_LOAD_SAMPLE_FILE", str(write_sample(env.tmp, sample)))
    assert run(watch.look_once()).state == "under"
    written = _state_file(env)
    assert written["load1"] == load1 and written["tab_load"] < 1 and written["outside_load"] == outside_load
    assert env.sent == []


def test_a_machine_without_a_settings_file_is_written_under_and_nobody_is_told(env):
    (env.root / "manifest" / "load-line.toml").unlink()
    env.machine(load1=40.0)
    assert run(watch.look_once()).state == "under" and _state_file(env)["state"] == "under"
    assert env.sent == []


def test_a_restart_starts_from_the_state_it_wrote(env):
    run(watch.look_once())
    watch.forget_state()
    env.machine(loops=4)                                              # under the line in, over the line out
    assert run(watch.look_once()).state == "narrow"


def test_the_state_file_hides_the_bundles_of_a_tab_inside_a_boundary_and_an_unknown_folder_outside(env, guard):
    guard.read(f"conv-{env.child.id}", "client-x")
    run(watch.look_once())
    top = {entry["group_id"] if "group_id" in entry else entry["tab"]: entry for entry in _state_file(env)["top"]}
    loop, machine = top[env.child.id], top[None]
    assert {key: loop[key] for key in ("tier", "name", "cwd", "command")} == {
        "tier": "別の境界", "name": "(別の境界のタブ)", "cwd": None, "command": None}
    assert loop["tab"] == env.child.id and loop["parent"] == env.parent.id and loop["cpu_percent"] == 693.0
    assert loop["orphaned"] is True and loop["processes"] == LOOP_COUNT
    # the virtual machine outside the tabs: its folder could not be read, so its command is not written either
    assert machine["name"] == "QEMULauncher" and machine["cwd"] is None and machine["command"] is None


def test_the_state_file_shows_a_tab_that_has_read_no_boundary_and_works_in_none(env):
    run(watch.look_once())
    loop = next(entry for entry in _state_file(env)["top"] if entry["tab"] == env.child.id)
    assert loop["tier"] != "別の境界" and loop["name"] != "(別の境界のタブ)"
    assert loop["cwd"] == "/work/repo" and loop["command"].startswith("python3 -c")


def test_a_machine_that_cannot_be_measured_writes_nothing(env, monkeypatch):
    monkeypatch.setenv("CPC_LOAD_SAMPLE_FILE", str(env.tmp / "missing.json"))
    assert run(watch.look_once()) is None and not (env.root / STATE_FILE).exists()


# --- telling the owners ---

def test_a_bundle_younger_than_age_minutes_is_not_told_about(env):
    env.settings(age=30)                                              # the loop has run 20 minutes
    run(watch.look_once())
    assert env.sent == []


def test_a_long_heavy_bundle_is_told_to_its_tab_alone_first(env):
    look = run(watch.look_once())
    assert look.told == _to(env) == [env.child.id]
    text = env.sent[0][1]
    assert text.startswith("Sent by the client (the operator did not type this):\n<heavy-bundle ")
    assert f'tab="{env.child.id}"' in text and 'state="stop"' in text and 'notice="1"' in text
    assert "process group 299" in text and "python3 -c while True: pass" in text and "orphaned (no parent)" in text
    assert "CPU 7.93 of 8 cores" in text and "line 6.0 (8 cores x 0.75)" in text
    assert "Choose one: stop it, run it again with fewer processes in parallel, or answer with the reason" in text
    assert 'run `tabs load-wait "<what to do then>"` and end your turn' in text


def test_no_second_notice_within_notify_minutes_then_the_parent_too(env):
    now = time.time()
    run(watch.look_once(now))
    run(watch.look_once(now + 14 * 60))
    assert _to(env) == [env.child.id]
    run(watch.look_once(now + 15 * 60))
    assert _to(env) == [env.child.id, env.child.id, env.parent.id]
    assert 'notice="2"' in env.sent[2][1] and "it still runs, so you are told too" in env.sent[2][1]


def test_the_owner_hears_its_bundle_as_it_is_and_a_parent_that_does_not_know_its_boundary_hears_it_hidden(env, guard):
    guard.read(f"conv-{env.child.id}", "client-x")
    now = time.time()
    run(watch.look_once(now))
    run(watch.look_once(now + 15 * 60))
    owner, _, parent = (text for _, text in env.sent)
    assert "Busy child" not in owner and "python3 -c while True: pass" in owner and "/work/repo" in owner
    assert 'name="(別の境界のタブ)"' in parent and f"tab (別の境界のタブ) ({env.child.id})" in parent
    assert "working folder and command hidden" in parent and "(別の境界, " in parent
    assert not any(word in parent for word in ("Busy child", "python3", "/work/repo"))


def test_a_parent_that_has_read_the_child_s_boundary_hears_its_name_and_command(env, guard):
    guard.read(f"conv-{env.child.id}", "client-x")
    guard.read(f"conv-{env.parent.id}", "client-x")
    now = time.time()
    run(watch.look_once(now))
    run(watch.look_once(now + 15 * 60))
    parent = env.sent[2][1]
    assert "(別の境界" not in parent and "python3 -c while True: pass" in parent and "/work/repo" in parent


def test_the_platform_tab_hears_a_gone_tab_s_bundle_hidden(env):
    del sessions_meta[env.child.id]
    run(watch.look_once())
    [(to, text)] = env.sent
    assert to == env.platform.id and 'name="(別の境界のタブ)"' in text and "python3" not in text


def test_a_restart_of_the_backend_does_not_tell_again_within_notify_minutes(env):
    now = time.time()
    run(watch.look_once(now))
    watch.forget_state()
    run(watch.look_once(now + 60))
    assert _to(env) == [env.child.id]


def test_a_sleeping_owner_is_not_woken_and_its_awake_parent_hears(env):
    env.awake.discard(env.child.id)
    sessions_meta[env.child.id].sleep = SleepMark(claude_sid="c", record="/r.jsonl", slept_at=1)
    run(watch.look_once())
    assert _to(env) == [env.parent.id] and "Its tab is asleep" in env.sent[0][1]


def test_with_owner_and_parent_asleep_the_platform_tab_hears(env):
    env.awake -= {env.child.id, env.parent.id}
    run(watch.look_once())
    assert _to(env) == [env.platform.id]


def test_a_bundle_whose_tab_is_gone_goes_to_the_platform_tab(env):
    del sessions_meta[env.child.id]
    run(watch.look_once())
    assert _to(env) == [env.platform.id] and "Its tab no longer exists" in env.sent[0][1]


def test_without_platform_tier_a_bundle_nobody_awake_owns_is_told_to_nobody(env, caplog):
    env.settings(notify="")
    del sessions_meta[env.child.id]
    caplog.set_level("WARNING", logger="backend.machine_load.load_watch")
    assert run(watch.look_once()).told == [] and env.sent == []
    assert "nobody to tell about heavy bundle group=299" in caplog.text


def test_a_platform_tier_no_tab_works_in_tells_nobody(env):
    env.settings(notify='[notify]\nplatform_tier = "tiers/elsewhere"\n')
    del sessions_meta[env.child.id]
    run(watch.look_once())
    assert env.sent == []


def test_under_the_line_nobody_is_told(env):
    env.machine(loops=1)
    run(watch.look_once())
    assert env.sent == []


# --- waking the stopped tabs ---

def test_under_the_line_one_tab_is_woken_a_look_with_its_calls_at_once(env):
    _block(env, (env.child.id, "pytest -n 8"), (env.parent.id, "make build"), (env.child.id, "pytest -k x"),
           (None, "no tab"))
    env.machine(loops=1)
    assert run(watch.look_once()).woken == env.child.id
    assert _to(env) == [env.child.id]
    text = env.sent[0][1]
    assert "<load-line-under>" in text and "pytest -n 8 (in /w)" in text and "pytest -k x (in /w)" in text
    assert run(watch.look_once()).woken == env.parent.id
    assert run(watch.look_once()).woken is None
    assert _to(env) == [env.child.id, env.parent.id]
    assert (env.root / BLOCKED_FILE).read_text(encoding="utf-8") == ""


def test_a_tab_that_asked_to_be_woken_is_woken_under_the_line_with_its_sentence(env):
    _wait(env, env.child.id, "run the e2e suite")
    env.machine(loops=1)
    assert run(watch.look_once()).woken == env.child.id
    assert "you asked to be woken" in env.sent[0][1] and "  - run the e2e suite" in env.sent[0][1]
    assert (env.root / BLOCKED_FILE).read_text(encoding="utf-8") == ""


def test_a_tab_with_an_ask_and_a_stopped_call_is_woken_once_with_both(env):
    _block(env, (env.child.id, "pytest -n 8"))
    _wait(env, env.child.id, "then run the build")
    _wait(env, env.parent.id, "parent's ask")
    env.machine(loops=1)
    assert run(watch.look_once()).woken == env.child.id
    assert _to(env) == [env.child.id]
    text = env.sent[0][1]
    assert "then run the build" in text and "pytest -n 8 (in /w)" in text and "parent's ask" not in text
    assert run(watch.look_once()).woken == env.parent.id
    assert (env.root / BLOCKED_FILE).read_text(encoding="utf-8") == ""


def test_an_ask_of_a_tab_that_is_gone_is_dropped_without_a_wake(env):
    _wait(env, "ses_gone", "never")
    env.machine(loops=1)
    assert run(watch.look_once()).woken is None and env.sent == []
    assert (env.root / BLOCKED_FILE).read_text(encoding="utf-8") == ""


def test_above_the_line_an_ask_stays_and_nobody_is_woken(env):
    env.settings(age=30)
    _wait(env, env.child.id, "later")
    assert run(watch.look_once()).woken is None and env.sent == []
    assert len((env.root / BLOCKED_FILE).read_text(encoding="utf-8").splitlines()) == 1


def test_above_the_line_nobody_is_woken_and_the_rows_stay(env):
    env.settings(age=30)                                              # no heavy notice either
    _block(env, (env.child.id, "pytest"))
    assert run(watch.look_once()).woken is None and env.sent == []
    assert len((env.root / BLOCKED_FILE).read_text(encoding="utf-8").splitlines()) == 1


def test_a_wake_that_did_not_arrive_is_tried_again_at_the_next_look(env):
    _block(env, (env.child.id, "pytest"))
    env.machine(loops=1)
    env.deliver = False
    assert run(watch.look_once()).woken is None
    env.deliver = True
    assert run(watch.look_once()).woken == env.child.id


def test_a_notice_the_gate_refused_is_not_counted_and_is_told_again_at_the_next_look(env):
    now = time.time()
    env.deliver = "gated"
    assert run(watch.look_once(now)).told == []
    assert not (paths.DATA_DIR / "load_notices.json").exists() or json.loads(
        (paths.DATA_DIR / "load_notices.json").read_text(encoding="utf-8")) == {}
    env.deliver = True
    assert run(watch.look_once(now + 60)).told == [env.child.id]
    assert 'notice="1"' in env.sent[-1][1]


def test_the_recipients_of_a_look_are_sent_at_once_so_that_a_slow_check_does_not_add_up(env, monkeypatch):
    # A send checks for its arrival for up to a minute (`receipt.CONFIRM_TOTAL_SEC`): one after the other would hold the
    # look, which wrote the state file first, for twice that.
    now = time.time()
    run(watch.look_once(now))
    in_flight = {"now": 0, "most": 0}

    async def _slow(session_id, text):
        in_flight["now"] += 1
        in_flight["most"] = max(in_flight["most"], in_flight["now"])
        await asyncio.sleep(0.05)
        in_flight["now"] -= 1
        return Stage.DELIVERED
    monkeypatch.setattr(watch, "send_to_tab", _slow)
    look = run(watch.look_once(now + 15 * 60))                       # the owner and the parent are due
    assert sorted(look.told) == sorted([env.child.id, env.parent.id]) and in_flight["most"] == 2


def test_of_two_recipients_only_the_one_the_gate_refused_is_told_again(env, monkeypatch):
    now = time.time()
    run(watch.look_once(now))
    gate = {env.parent.id}

    async def _send(session_id, text):
        env.sent.append((session_id, text))
        return Stage.GATED if session_id in gate else Stage.DELIVERED
    monkeypatch.setattr(watch, "send_to_tab", _send)
    run(watch.look_once(now + 15 * 60))                              # the owner and the parent are due
    assert _to(env)[-2:] == [env.child.id, env.parent.id]
    sent_before = len(env.sent)
    gate.clear()
    run(watch.look_once(now + 15 * 60 + 60))                         # only the parent, with the same notice
    assert [to for to, _ in env.sent[sent_before:]] == [env.parent.id]
    assert 'notice="2"' in env.sent[-1][1]
    run(watch.look_once(now + 15 * 60 + 120))
    assert len(env.sent) == sent_before + 1


def test_a_wake_that_may_have_been_typed_is_not_put_back_and_so_not_typed_again(env):
    _block(env, (env.child.id, "pytest"))
    env.machine(loops=1)
    env.deliver = "maybe"
    assert run(watch.look_once()).woken == env.child.id
    env.deliver = True
    assert run(watch.look_once()).woken is None
    assert len(env.sent) == 1
