"""Tells a parent tab which heavy bundles its child left running when the child was closed (`routes/sessions.py`) or
put to sleep (`sleep/sleeper.py`), so that work a child started does not run on unseen after the child is gone.

The machine is measured `SETTLE_SEC` after the close or the sleep, when what the tab's terminal ended has gone. The
bundles listed are those of `top` (`machine_now.read_machine_with_bundles`) that the child owns; with none, nothing is
sent. The message goes to the parent; while the machine is above its line a sleeping parent is not woken, and the
platform's tab (the tab of the settings' `platform_tier`) hears instead, as it does when the parent is gone
(`notice_routing.left_bundles_recipient`). A parent that sleeps with no account clear to run on is told when one is: the
notice is kept for it (`account_hold/hold_mail.py`), since the bundles it names are as true then. The bundles and the child's title are told as `tabs list` shows the child to
that tab (`reader_masks.top_for_tab`).
"""
from __future__ import annotations

import asyncio
import logging
import time

from backend.machine_load.bundle_mask import is_hidden_tab_entry
from backend.machine_load.line_config import LineConfig, read_line_config
from backend.machine_load.line_judge import is_above
from backend.machine_load.line_state import read_line_state
from backend.machine_load.load_notice import left_bundles_notice
from backend.machine_load.machine_now import read_machine_with_bundles
from backend.machine_load.machine_sample import SampleError
from backend.machine_load.notice_routing import PARENT, Recipient, left_bundles_recipient
from backend.machine_load.reader_masks import top_for_tab
from backend.machine_load.watch_sensors import platform_tab, presence

logger = logging.getLogger(__name__)

#: How long after the close or the sleep the machine is measured
SETTLE_SEC = 2.0

#: The tellings under way (a task nobody holds may be dropped before it ends)
_tasks: set[asyncio.Task] = set()


def start_telling(child_id: str, parent_id: str, title: str, event: str) -> None:
    """Start telling the parent `parent_id` about the bundles the child `child_id` (named `title`) left when it was
    `event` (`load_notice.CLOSED` or `ASLEEP`), without waiting for it. Call it on the event loop."""
    task = asyncio.create_task(tell_left_bundles(child_id, parent_id, title, event))
    _tasks.add(task)
    task.add_done_callback(_tasks.discard)


async def tell_left_bundles(child_id: str, parent_id: str, title: str, event: str, *,
                            settle_sec: float = SETTLE_SEC) -> str | None:
    """Tell about the bundles the child left (see `start_telling`). → the tab the message reached; None when nothing
    was left, nobody could be told or the message did not arrive."""
    await asyncio.sleep(settle_sec)
    config, _ = read_line_config()
    try:
        machine, bundles = await asyncio.to_thread(read_machine_with_bundles, config)
    except SampleError as error:
        logger.warning("child bundles: the machine could not be measured: %s", error)
        return None
    left = [(entry, bundle) for entry, bundle in zip(machine["top"], bundles)
            if not entry["outside"] and entry["tab"] == child_id]
    if not left:
        return None
    is_above_now = is_above(read_line_state(config, now=time.time()))
    recipient = await asyncio.to_thread(_recipient_of, parent_id, is_above_now, config)
    if recipient is None:
        logger.warning("child bundles: nobody to tell about %d bundles of child=%s", len(left), child_id)
        return None
    seen = await asyncio.to_thread(top_for_tab, [entry for entry, _ in left], recipient.tab)
    shown_title = seen[0]["name"] if is_hidden_tab_entry(seen[0]) else title
    text = left_bundles_notice(child_id, shown_title, event, seen, [bundle for _, bundle in left],
                               is_parent=recipient.role == PARENT)
    # Imported here: the account hold imports the account fallback, which sends its messages through the message route.
    from backend.account_hold.hold_mail import keep_and_deliver  # noqa: PLC0415
    is_sent = bool((await keep_and_deliver(recipient.tab, text, None))["ok"])
    logger.info("child bundles: child=%s event=%s bundles=%d to=%s sent=%s", child_id, event, len(left),
                recipient.tab, is_sent)
    return recipient.tab if is_sent else None


def _recipient_of(parent_id: str, is_above_now: bool, config: LineConfig) -> Recipient | None:
    """Who hears of the left bundles. Blocking."""
    return left_bundles_recipient(presence(parent_id), platform_tab(config), is_above=is_above_now)
