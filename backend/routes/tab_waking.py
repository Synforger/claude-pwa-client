"""Which tabs are being woken now, so that the screen can say so in the conversation it was sent to. The operator's "to the conversation" of
Deck answers with the tab it moves to as soon as that tab is decided; starting its claude (a sleeping tab, a tab with no claude, a fork just made)
takes a minute or two and goes on here, in the background. While it does, the tab is `waking`; when it fails, `failed` (the reason is in the
log, and the next press tries again); when it ends well the tab has no state. The state is read by the overview (`routes/overview.py`, key `wake`),
which is woken at each change. Used by `deck/doors/tab_opener.py`, `deck/doors/fork_door.py` and `routes/overview.py`.
"""
from __future__ import annotations

import asyncio
import logging
from collections.abc import Awaitable, Callable

from backend._common.state import sessions_overview
from backend._internal.stop_signal import BackendStopping

logger = logging.getLogger(__name__)

WAKING = "waking"
FAILED = "failed"

_states: dict[str, str] = {}
_tasks: set[asyncio.Task] = set()


def state_of(tab_id: str) -> str | None:
    """`waking`, `failed`, or None for a tab that is neither being woken nor left unwoken by a failed try."""
    return _states.get(tab_id)


def begin(tab_id: str, work: Callable[[], Awaitable[object]]) -> None:
    """Run `work` (the wake of the tab) in the background and keep the tab `waking` until it ends. A tab already being woken is left to the
    wake that runs. Called from the event loop; it returns at once."""
    if _states.get(tab_id) == WAKING:
        return
    _states[tab_id] = WAKING
    sessions_overview.notify()
    task = asyncio.get_running_loop().create_task(_run(tab_id, work))
    _tasks.add(task)
    task.add_done_callback(_tasks.discard)


async def _run(tab_id: str, work: Callable[[], Awaitable[object]]) -> None:
    try:
        await work()
    except BackendStopping:
        _states.pop(tab_id, None)
    except Exception:  # noqa: BLE001 (a wake that failed is shown as failed, whatever it was)
        logger.exception("tab not woken tab=%s", tab_id)
        _states[tab_id] = FAILED
    else:
        _states.pop(tab_id, None)
    finally:
        sessions_overview.notify()


def forget_all() -> None:
    """Forget every state and stop the wakes that run (for the tests, which share this module's state)."""
    for task in list(_tasks):
        try:
            task.cancel()
        except RuntimeError:  # benign: the loop of the task is closed already, so there is nothing left to stop
            pass
    _tasks.clear()
    _states.clear()
