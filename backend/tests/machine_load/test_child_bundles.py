"""A child tab that is closed or put to sleep has its parent told once of the heavy bundles it left running, and
nothing when it left none (`machine_load/child_bundles.py`, called by `routes/sessions.py` and `sleep/sleeper.py`).
The machine is a sample file; the messages sent are kept instead of typed. The guard is a fake one
(`guard_world.py`) with no boundary until a test makes one, and every tab has a conversation."""
from __future__ import annotations

import asyncio
import dataclasses
import json
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

import pytest

import backend.accounts.client_message as client_message
import backend.machine_load.child_bundles as child_bundles
import backend.machine_load.reader_masks as reader_masks
import backend.machine_load.watch_sensors as sensors
import backend.routes.sessions as sessions_routes
from backend._common import paths
from backend._common.state import register_session, sessions_meta
from backend.machine_load.line_state import STATE_FILE
from backend.machine_load.load_notice import ASLEEP, CLOSED
from backend.sleep import sleeper
from backend.terminal.receipt import Stage
from backend.tests.async_run import run
from backend.tests.machine_load.guard_world import GuardWorld
from backend.tests.machine_load.load_samples import process, write_sample
from backend.tests.sleep.test_sleeper import READY, World, _claude


@pytest.fixture(autouse=True)
def guard(tmp_path, monkeypatch):
    """The fake guard, and a conversation `conv-<tab id>` for every tab."""
    monkeypatch.setattr(reader_masks, "jsonl_path_for_session", lambda tab: Path(f"/records/conv-{tab}.jsonl"))
    return GuardWorld(tmp_path / "guard", monkeypatch)


@pytest.fixture
def env(tmp_path, monkeypatch, isolated_state):
    """A parent tab and its child, both awake; the child's busy loop runs on after it."""
    root = tmp_path / "root"
    (root / "manifest").mkdir(parents=True)
    (root / "manifest" / "load-line.toml").write_text('[notify]\nplatform_tier = "tiers/platform"\n',
                                                      encoding="utf-8")
    monkeypatch.setenv("AGENT_PLATFORM_ROOT", str(root))
    monkeypatch.setattr(paths, "SESSION_META_PATH", tmp_path / "session_meta.json")
    parent = register_session("agent_a", title="Head", tier="tiers/work")
    child = register_session("agent_a", title="Busy child", child=True, parent_id=parent.id, tier="tiers/work")
    platform = register_session("agent_a", title="Platform", tier="tiers/platform")
    env = SimpleNamespace(root=root, tmp=tmp_path, parent=parent, child=child, platform=platform, sent=[],
                          awake={parent.id, platform.id})

    def machine(*processes: dict) -> None:
        sample = {"load": [3.0, 3.0, 3.0], "cores": 8, "pressure": 1, "processes": list(processes),
                  "cwds": {"300": "/work/repo"}}
        monkeypatch.setenv("CPC_LOAD_SAMPLE_FILE", str(write_sample(tmp_path, sample)))

    env.machine = machine
    env.loop = process(300, 299, 1, 99.0, "python3", "python3 -c while True: pass", tab=child.id,
                       parent_tab=parent.id, elapsed_seconds=1200.0)
    machine(env.loop)
    monkeypatch.setattr(sensors, "claude_in_pane", lambda sid: sid in env.awake)

    async def _send(session_id, text):
        env.sent.append((session_id, text))
        return Stage.DELIVERED
    monkeypatch.setattr(client_message, "send_to_tab", _send)
    return env


def _tell(env, event: str = CLOSED):
    return run(child_bundles.tell_left_bundles(env.child.id, env.parent.id, env.child.title, event, settle_sec=0))


def test_the_parent_hears_of_the_bundles_a_closed_child_left(env):
    assert _tell(env) == env.parent.id
    [(to, text)] = env.sent
    assert to == env.parent.id
    assert text.startswith("Sent by the client (the operator did not type this):\n<child-bundles-left ")
    assert f'child="{env.child.id}"' in text and 'event="closed"' in text
    assert f"Your child tab Busy child ({env.child.id}) was closed" in text
    assert "python3 -c while True: pass" in text and "process group 299" in text and "orphaned (no parent)" in text


def test_a_parent_that_does_not_know_the_child_s_boundary_hears_of_its_bundles_hidden(env, guard):
    guard.read(f"conv-{env.child.id}", "client-x")
    assert _tell(env) == env.parent.id
    text = env.sent[0][1]
    assert f"Your child tab (別の境界のタブ) ({env.child.id}) was closed" in text
    assert 'title="(別の境界のタブ)"' in text and "working folder and command hidden" in text
    assert "process group 299" in text and not any(word in text for word in ("Busy child", "python3", "/work/repo"))


def test_a_child_that_left_nothing_heavy_sends_nothing(env):
    env.machine(process(300, 299, 1, 10.0, "python3", "sleep loop", tab=env.child.id))   # under `cpu_percent`
    assert _tell(env) is None and env.sent == []


def test_a_bundle_of_another_tab_is_not_listed(env):
    env.machine(process(300, 299, 1, 99.0, "python3", "busy", tab=env.parent.id))
    assert _tell(env) is None and env.sent == []


def test_above_the_line_a_sleeping_parent_is_not_woken_and_the_platform_tab_hears(env):
    env.awake.discard(env.parent.id)
    state = env.root / STATE_FILE
    state.parent.mkdir(parents=True)
    at = datetime.now().astimezone().isoformat(timespec="seconds")
    state.write_text(json.dumps({"at": at, "state": "stop"}), encoding="utf-8")
    assert _tell(env, ASLEEP) == env.platform.id
    assert "The child tab Busy child" in env.sent[0][1] and "was put to sleep" in env.sent[0][1]


def test_without_platform_tier_a_gone_parent_leaves_nobody_to_tell(env):
    (env.root / "manifest" / "load-line.toml").unlink()
    del sessions_meta[env.parent.id]
    assert _tell(env) is None and env.sent == []


def test_closing_a_child_starts_the_telling_and_closing_another_tab_does_not(env, monkeypatch):
    started = []
    monkeypatch.setattr(sessions_routes, "start_telling", lambda *args: started.append(args))

    async def _close(session_id):
        from backend._common.state import unregister_session  # noqa: PLC0415
        unregister_session(session_id)
    monkeypatch.setattr(sessions_routes, "_close_tab", _close)
    run(sessions_routes.delete_session(env.child.id, "token"))
    run(sessions_routes.delete_session(env.platform.id, "token"))
    assert started == [(env.child.id, env.parent.id, "Busy child", CLOSED)]


def test_a_child_that_falls_asleep_starts_the_telling(monkeypatch, isolated_state, tmp_path):
    claude = _claude()
    world = World(monkeypatch, isolated_state, tmp_path, claude, facts=dataclasses.replace(READY, quiet_minutes=2.0))
    parent = register_session("agent_a", title="Head")
    world.meta.child, world.meta.parent_id = True, parent.id
    started = []
    monkeypatch.setattr(sleeper, "start_telling", lambda *args: started.append(args))
    assert asyncio.run(sleeper.sleep_now(world.meta.id)) == ()
    assert started == [(world.meta.id, parent.id, world.meta.title, ASLEEP)]
    claude.stdout.close()
