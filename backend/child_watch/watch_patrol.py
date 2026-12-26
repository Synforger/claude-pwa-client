"""The child watch patrol: looks over the child tabs on the rollover's interval and, for a child that stopped without
reporting, sends its parent one message. See `docs/reference/child-sessions.md`.

A child that waits at a permission window for `window_state.PERMISSION_WAIT_SEC` is told the same way, once per window
(its mark is the time the window opened), with the reason `permission`: its turn is open, so no look at a break finds it.

After the look at the stops, every child that is counted (`usage_sensors.is_counted`) is looked at for its consumption
(`usage_look`): a parent is told once for each doubling of the line `child_usage_line_pct` that its child passes. The step
told is kept in the child's definition before the message is sent, as a stop is.

The judgement is `watch_judgement.py`. A stop is told once: the time of the child's last row is kept in the child's
definition before the message is sent, so neither a later look nor a restart of the backend sends it again. A child
that works on and stops again has a new last row, and so is a new stop.
"""
from __future__ import annotations

import asyncio
import logging
import time

from backend._common import config
from backend._common.state import SessionDef, save_sessions_meta, sessions_meta
from backend.accounts.tab_claim import claimed
from backend.child_watch import usage_sensors
from backend.child_watch.usage_judgement import step_to_tell
from backend.child_watch.watch_envelope import child_stopped_envelope, child_usage_envelope
from backend.child_watch.watch_judgement import PERMISSION, permission_overdue, should_tell
from backend.child_watch.watch_sensors import is_watching, look_at_child
from backend.permission_window import window_state
from backend.rollover.rollover import TICK_SEC

logger = logging.getLogger(__name__)

# The last row time of each child seen at a break on its previous look. Memory only: after a restart of the backend a
# stopped child needs two looks again.
_seen_at_break: dict[str, float] = {}


async def _look(session_id: str) -> bool:
    """Look at one tab and tell its parent if it stopped without reporting. True when the message was sent."""
    meta = sessions_meta.get(session_id)
    look = None
    if meta is not None and await asyncio.to_thread(is_watching, meta):
        opened_at = window_state.permission_opened_at(session_id)
        if opened_at is not None and permission_overdue(opened_at=opened_at, now=time.time(),
                                                        wait_sec=window_state.PERMISSION_WAIT_SEC):
            # Its turn is open, so it is not at a break and is looked at no further: the window is what it waits at.
            _seen_at_break.pop(session_id, None)
            return meta.parent_id is not None and await tell_parent(meta, opened_at, PERMISSION)
        look = await asyncio.to_thread(look_at_child, meta)
    previous = _seen_at_break.pop(session_id, None)
    if look is None or meta is None or meta.parent_id is None:
        return False
    _seen_at_break[session_id] = look.mark
    if not should_tell(mark=look.mark, previous=previous, told=meta.stop_told_at):
        return False
    return await tell_parent(meta, look.mark, look.reason)


async def tell_parent(meta: SessionDef, mark: float, reason: str) -> bool:
    """Tell the parent of the child `meta` that it stopped at the stop whose last row is at `mark`, for `reason`, unless
    that stop was told already. True when the message was sent or kept for the parent. The error resume tells a parent
    through this too, so that the watch does not tell the same stop again."""
    if meta.parent_id is None or meta.stop_told_at == mark:
        return False
    # Imported here: the account hold imports the account fallback, which sends its messages through the message
    # route, which imports this package.
    from backend.account_hold.hold_mail import keep_and_deliver  # noqa: PLC0415
    with claimed(meta.parent_id) as mine:
        if not mine:
            return False
        before, meta.stop_told_at = meta.stop_told_at, mark     # before sending: a restart must not send it twice
        save_sessions_meta()
        sent = bool((await keep_and_deliver(meta.parent_id, child_stopped_envelope(meta.id, meta.title, reason),
                                            None))["ok"])
        if not sent:
            meta.stop_told_at = before                          # nothing arrived; the next look tries again
            save_sessions_meta()
        logger.info("child watch: session=%s parent=%s reason=%s sent=%s", meta.id, meta.parent_id, reason, sent)
        return sent


async def usage_look(meta: SessionDef, line_pct: float, tick: usage_sensors.UsageTick) -> bool:
    """Look at one tab's consumption and tell its parent if the child passed a step it was not told about. True when the
    message was sent."""
    if not usage_sensors.is_counted(meta):
        return False
    look = await asyncio.to_thread(usage_sensors.look_at_usage, meta, tick)
    if look is None:
        return False
    step = step_to_tell(look.pct, line_pct, meta.usage_told_step)
    return step is not None and await tell_parent_usage(meta, look, line_pct, step)


async def tell_parent_usage(meta: SessionDef, look: usage_sensors.UsageLook, line_pct: float, step: int) -> bool:
    """Tell the parent of the child `meta` that it has used `look.pct`%, past `step` of the line `line_pct`, unless that
    step was told already. True when the message was sent or kept for the parent."""
    if meta.parent_id is None or meta.usage_told_step >= step:
        return False
    from backend.account_hold.hold_mail import keep_and_deliver  # noqa: PLC0415 (see `tell_parent`)
    with claimed(meta.parent_id) as mine:
        if not mine:
            return False
        before, meta.usage_told_step = meta.usage_told_step, step   # before sending: a restart must not send it twice
        save_sessions_meta()
        sent = bool((await keep_and_deliver(meta.parent_id, child_usage_envelope(meta.id, meta.title, look.pct, line_pct,
                                                                                 step, look.substituted), None))["ok"])
        if not sent:
            meta.usage_told_step = before                           # nothing arrived; the next look tries again
            save_sessions_meta()
        logger.info("child usage: session=%s parent=%s used_pct=%.4f line_pct=%g step=%d unpriced=%d sent=%s", meta.id,
                    meta.parent_id, look.pct, line_pct, step, look.unpriced, sent)
        return sent


async def _usage_round() -> list[str]:
    """Look at the consumption of every child once, one child's failure leaving the others' looks and the stop watch alone.
    → the children whose parent was told."""
    line_pct = config.CHILD_USAGE_LINE_PCT
    if line_pct <= 0:
        return []
    await asyncio.to_thread(usage_sensors.forget_gone)
    tick = await asyncio.to_thread(usage_sensors.begin_tick)
    told: list[str] = []
    for session_id in list(sessions_meta):
        meta = sessions_meta.get(session_id)
        try:
            if meta is not None and await usage_look(meta, line_pct, tick):
                told.append(session_id)
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("child usage: look at %s failed", session_id)
    return told


async def tick() -> list[str]:
    """Look over every tab once, at its stop and then at its consumption. → the children whose parent was told, those of a
    stop first."""
    for gone in set(_seen_at_break) - set(sessions_meta):
        del _seen_at_break[gone]
    stopped = [session_id for session_id in list(sessions_meta) if await _look(session_id)]
    try:
        return [*stopped, *await _usage_round()]
    except asyncio.CancelledError:
        raise
    except Exception:
        logger.exception("child usage: the round failed")
        return stopped


async def watch_loop(interval_sec: float = TICK_SEC) -> None:
    """Look over the tabs every `interval_sec` (= the rollover's interval)."""
    logger.info("watch_loop started (interval=%ds)", interval_sec)
    try:
        while True:
            await asyncio.sleep(interval_sec)
            try:
                await tick()
            except asyncio.CancelledError:
                raise
            except Exception:
                logger.exception("watch_loop iteration failed")
    except asyncio.CancelledError:
        logger.info("watch_loop cancelled")
        raise
