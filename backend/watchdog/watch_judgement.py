"""Decides, from one look at the backend and what was remembered, what the watchdog does now. Pure: no clock, file or command.

Called by watch_run. The times come in as arguments so a test does not wait for them.
"""
from __future__ import annotations

import enum
from dataclasses import dataclass, replace

from backend.watchdog.watch_state import WatchState


class Transition(enum.Enum):
    """What happened in this run that is worth a line: nothing, the first silence, a wake, or the first answer after one."""

    NONE = "none"
    STOPPED = "stopped"
    KICK = "kick"
    RECOVERED = "recovered"
    RECOVERED_AFTER_KICK = "recovered_after_kick"


@dataclass(frozen=True)
class WatchStep:
    """The state to keep, the transition, and the seconds it covers (the silence before a wake, a recovery or a stop)."""

    state: WatchState
    transition: Transition
    seconds: float = 0.0


def judge(state: WatchState, *, answered: bool, now: float, stall_sec: float) -> WatchStep:
    """One step. An answer ends any silence; no answer starts one, and one that lasts `stall_sec` is a wake.

    While a woken backend is still starting (less than `stall_sec` after the wake) no answer is no silence at all."""
    if answered:
        return _answered(state, now=now)
    if _is_starting(state, now=now, stall_sec=stall_sec):
        return WatchStep(state, Transition.NONE)
    if state.stalled_since is None or state.stalled_since > now:
        return WatchStep(replace(state, stalled_since=now), _first_silence(state))
    silent_sec = now - state.stalled_since
    if silent_sec >= stall_sec:
        return WatchStep(WatchState(stalled_since=None, kicked_at=now), Transition.KICK, silent_sec)
    return WatchStep(state, Transition.NONE, silent_sec)


def _answered(state: WatchState, *, now: float) -> WatchStep:
    if state.stalled_since is not None:
        return WatchStep(WatchState(), Transition.RECOVERED, max(now - state.stalled_since, 0.0))
    if state.kicked_at is not None:
        return WatchStep(WatchState(), Transition.RECOVERED_AFTER_KICK, max(now - state.kicked_at, 0.0))
    return WatchStep(state, Transition.NONE)


def _first_silence(state: WatchState) -> Transition:
    """A silence remembered from a clock that ran ahead is begun again without a line; a new one is announced."""
    return Transition.NONE if state.stalled_since is not None else Transition.STOPPED


def _is_starting(state: WatchState, *, now: float, stall_sec: float) -> bool:
    return state.kicked_at is not None and 0 <= now - state.kicked_at < stall_sec
