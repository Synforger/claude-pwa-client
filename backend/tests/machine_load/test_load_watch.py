"""The load watch writes the state file every look, tells the tabs that own long heavy bundles above the line at most
once every `notify_minutes` without waking a sleeping tab, and wakes the stopped tabs one at a time under the line
(`machine_load/load_watch.py`). The machine is a sample file (`CPC_LOAD_SAMPLE_FILE`), the settings, state and record
files are real files under a platform root of the test, and the messages sent are kept instead of typed."""
from __future__ import annotations

import json
import time
from types import SimpleNamespace

import pytest

import backend.machine_load.load_watch as watch
import backend.machine_load.watch_sensors as sensors
from backend._common import paths
from backend._common.state import SleepMark, register_session, sessions_meta
from backend.machine_load.blocked_store import BLOCKED_FILE
from backend.machine_load.line_state import STATE_FILE
from backend.tests.async_run import run
from backend.tests.machine_load.load_samples import process, write_sample

SETTINGS = """
[line]
ratio = 1.5
exit_ratio = 1.2
pressure_stop = 4
[bundles]
cpu_percent = 50
age_minutes = {age}
notify_minutes = 15
{notify}"""
#: The settings' last tab to tell: the tab of this tier
NOTIFY = """[notify]
platform_tier = "projects/platform"
"""


def _machine(load1: float, child: str, parent: str, *, loop_age: float = 1200.0) -> dict:
    """8 cores; the child's busy loop (group 299, its shell gone, 99% CPU) and a virtual machine outside the tabs."""
    return {
        "load": [load1, 8.0, 6.0], "cores": 8, "pressure": 1,
        "processes": [
            process(300, 299, 1, 99.0, "python3", "python3 -c while True: pass", tab=child, parent_tab=parent,
                    elapsed_seconds=loop_age),
            process(400, 400, 1, 100.0, "QEMULauncher", "/Applications/UTM.app/QEMULauncher",
                    elapsed_seconds=7200.0),
        ],
        "cwds": {"300": "/work/repo"},
    }


@pytest.fixture
def env(tmp_path, monkeypatch, isolated_state):
    """A parent tab, its child (which owns the busy loop) and the platform's tab, all awake, on a machine above the
    line (1-minute load 14, the tabs' own 13)."""
    root = tmp_path / "root"
    (root / "manifest").mkdir(parents=True)
    monkeypatch.setenv("AGENT_PLATFORM_ROOT", str(root))
    monkeypatch.setattr(paths, "DATA_DIR", tmp_path / "data")
    monkeypatch.setattr(paths, "SESSION_META_PATH", tmp_path / "data" / "session_meta.json")
    parent = register_session("agent_a", title="Head", tier="projects/work/subprojects/S")
    child = register_session("agent_a", title="Busy child", child=True, parent_id=parent.id,
                             tier="projects/work/subprojects/S")
    platform = register_session("agent_a", title="Platform", tier="projects/platform")
    env = SimpleNamespace(root=root, tmp=tmp_path, parent=parent, child=child, platform=platform, sent=[],
                          awake={parent.id, child.id, platform.id}, deliver=True)

    def machine(load1: float, **kwargs) -> None:
        monkeypatch.setenv("CPC_LOAD_SAMPLE_FILE",
                           str(write_sample(tmp_path, _machine(load1, child.id, parent.id, **kwargs))))

    def settings(age: float = 10, notify: str = NOTIFY) -> None:
        (root / "manifest" / "load-line.toml").write_text(SETTINGS.format(age=age, notify=notify), encoding="utf-8")

    env.machine, env.settings = machine, settings
    machine(14.0)
    settings()
    monkeypatch.setattr(sensors, "claude_in_pane", lambda sid: sid in env.awake)

    async def _send(session_id, text):
        env.sent.append((session_id, text))
        return env.deliver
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


# --- the state file ---

def test_each_look_writes_the_machine_and_its_state(env):
    look = run(watch.look_once())
    written = _state_file(env)
    assert look.state == written["state"] == "stop"
    assert written["load1"] == 14.0 and written["tab_load"] == 13.0 and written["cores"] == 8
    loop = next(entry for entry in written["top"] if entry["tab"] == env.child.id)
    assert written["at"] and loop["orphaned"] is True and loop["parent"] == env.parent.id
    assert not list((env.root / STATE_FILE).parent.glob("*.tmp"))     # no temporary file is left beside it


def test_the_state_goes_down_by_the_line_out(env):
    assert run(watch.look_once()).state == "stop"
    env.machine(10.0)                                                 # tabs' own 9.0: under the line out of 9.6
    assert run(watch.look_once()).state == "narrow"                   # the whole machine is still over 9.6
    env.machine(9.0)
    assert run(watch.look_once()).state == "under" and _state_file(env)["state"] == "under"


def test_a_machine_without_a_settings_file_is_written_under_and_nobody_is_told(env):
    (env.root / "manifest" / "load-line.toml").unlink()
    env.machine(40.0)
    assert run(watch.look_once()).state == "under" and _state_file(env)["state"] == "under"
    assert env.sent == []


def test_a_restart_starts_from_the_state_it_wrote(env):
    run(watch.look_once())
    watch.forget_state()
    env.machine(10.0)                                                 # under the line in, over the line out
    assert run(watch.look_once()).state == "narrow"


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
    assert "line 12.0 (8 cores x 1.5)" in text
    assert "Choose one: stop it, run it again with fewer processes in parallel, or answer with the reason" in text


def test_no_second_notice_within_notify_minutes_then_the_parent_too(env):
    now = time.time()
    run(watch.look_once(now))
    run(watch.look_once(now + 14 * 60))
    assert _to(env) == [env.child.id]
    run(watch.look_once(now + 15 * 60))
    assert _to(env) == [env.child.id, env.child.id, env.parent.id]
    assert 'notice="2"' in env.sent[2][1] and "it still runs, so you are told too" in env.sent[2][1]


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
    env.settings(notify='[notify]\nplatform_tier = "projects/elsewhere"\n')
    del sessions_meta[env.child.id]
    run(watch.look_once())
    assert env.sent == []


def test_under_the_line_nobody_is_told(env):
    env.machine(4.0)
    run(watch.look_once())
    assert env.sent == []


# --- waking the stopped tabs ---

def test_under_the_line_one_tab_is_woken_a_look_with_its_calls_at_once(env):
    _block(env, (env.child.id, "pytest -n 8"), (env.parent.id, "make build"), (env.child.id, "pytest -k x"),
           (None, "no tab"))
    env.machine(4.0)
    assert run(watch.look_once()).woken == env.child.id
    assert _to(env) == [env.child.id]
    text = env.sent[0][1]
    assert "<load-line-under>" in text and "pytest -n 8 (in /w)" in text and "pytest -k x (in /w)" in text
    assert run(watch.look_once()).woken == env.parent.id
    assert run(watch.look_once()).woken is None
    assert _to(env) == [env.child.id, env.parent.id]
    assert (env.root / BLOCKED_FILE).read_text(encoding="utf-8") == ""


def test_above_the_line_nobody_is_woken_and_the_rows_stay(env):
    env.settings(age=30)                                              # no heavy notice either
    _block(env, (env.child.id, "pytest"))
    assert run(watch.look_once()).woken is None and env.sent == []
    assert len((env.root / BLOCKED_FILE).read_text(encoding="utf-8").splitlines()) == 1


def test_a_wake_that_did_not_arrive_is_tried_again_at_the_next_look(env):
    _block(env, (env.child.id, "pytest"))
    env.machine(4.0)
    env.deliver = False
    assert run(watch.look_once()).woken is None
    env.deliver = True
    assert run(watch.look_once()).woken == env.child.id
