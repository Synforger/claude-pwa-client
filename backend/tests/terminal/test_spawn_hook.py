"""What runs before a tab's terminal is created (`session_resolver.register_spawn_hook`): it is asked under the tab's spawn
lock, once the look for an existing terminal found none and before the terminal's environment is read, and a hook that
breaks does not stop the terminal from being made.

No tmux and no claude run: the look, the environment and the spawn are replaced.
"""
from __future__ import annotations

import asyncio
from types import SimpleNamespace

import pytest

import backend.terminal.session_resolver as resolver
from backend._common.state import SessionDef
from backend.tests.async_run import run
from backend.terminal.runner import pty_sessions

SID = "ses_spawning"


@pytest.fixture
def started(monkeypatch, isolated_state) -> SimpleNamespace:
    """`started.events` lists what happened in order; `started.tmux` says whether the tab has a terminal already."""
    seen = SimpleNamespace(events=[], tmux=False, lock_held=[])
    isolated_state.sessions_meta[SID] = SessionDef(id=SID, agent_id="agent_a", title="spawning", created_at=0)

    def _has_tmux(_sid):
        seen.events.append("look")
        return seen.tmux

    def _extra_env(*_args):
        seen.events.append("environment")
        return {}

    async def _spawn(session_id, **_options):
        seen.events.append("spawn")
        return SimpleNamespace(exit_event=asyncio.Event())

    monkeypatch.setattr(resolver, "has_tmux_session", _has_tmux)
    monkeypatch.setattr(resolver, "spawn_pty_session", _spawn)
    monkeypatch.setattr(resolver, "resolve_extra_env", _extra_env)
    monkeypatch.setattr(resolver, "resolve_agent_cfg", lambda _sid: {})
    monkeypatch.setattr(resolver, "resolve_launch_alias", lambda *_a, **_o: None)
    monkeypatch.setattr(resolver, "resolve_autoresume_fallback", lambda *_a, **_o: None)
    monkeypatch.setattr(resolver, "_wake_hook", None)
    monkeypatch.setattr(resolver, "_spawn_locks", {})

    async def hook(session_id):
        seen.events.append("hook")
        seen.lock_held.append(resolver.spawn_lock(session_id).locked())
    monkeypatch.setattr(resolver, "_spawn_hook", hook)
    yield seen
    pty_sessions.pop(SID, None)


def test_the_hook_is_asked_under_the_spawn_lock_after_the_look_and_before_the_environment_is_read(started):
    run(resolver.ensure_pty_session_for(SID))
    assert started.events == ["look", "hook", "environment", "spawn"]
    assert started.lock_held == [True]


def test_a_tab_that_has_a_terminal_already_does_not_ask_the_hook(started):
    started.tmux = True
    run(resolver.ensure_pty_session_for(SID))
    assert started.events == ["look"]


def test_a_hook_that_breaks_does_not_stop_the_terminal_from_being_made(started, monkeypatch):
    async def broken(_sid):
        started.events.append("hook")
        raise RuntimeError("the hook broke")
    monkeypatch.setattr(resolver, "_spawn_hook", broken)
    run(resolver.ensure_pty_session_for(SID))
    assert started.events == ["look", "hook", "environment", "spawn"]


def test_without_a_hook_the_terminal_is_made_as_before(started, monkeypatch):
    monkeypatch.setattr(resolver, "_spawn_hook", None)
    run(resolver.ensure_pty_session_for(SID))
    assert started.events == ["look", "environment", "spawn"]
