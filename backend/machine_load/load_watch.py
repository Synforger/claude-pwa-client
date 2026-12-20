"""The load watch: the one place that decides the machine's state against the load line. Started by `backend/main.py`
(`watch_loop`). See `docs/reference/load-watch.md`.

Every `interval_minutes` of the settings (`line_config.py`, read again each time) it measures the machine
(`machine_now.read_machine_with_bundles`), decides the state (`line_judge.next_state`) and writes the state file B
(`line_state_writer.save_line_state`) that the agents' hooks, entry points and startup read. Every tab reads that file,
so its bundles are written as a reader that has read no boundary may read them (`reader_masks.top_for_nobody`): the
bundles of the tabs inside a boundary are hidden. A machine without a settings file is written as `under`, so its
readers do not list it as `unknown`. Then:

- above the line (`narrow` or `stop`), it tells the tabs that own heavy bundles that have run `age_minutes` or more,
  one message per bundle at most every `notify_minutes` (`notice_routing.py` decides which tabs; `notice_record.py`
  keeps what was told across a restart). A bundle's own tab reads it as it is; its parent and the platform's tab read it
  as `tabs list` shows its tab to them (`reader_masks.top_for_tab`)
- under the line, it wakes one tab a hook stopped while the machine was above the line (the record C,
  `blocked_store.py`), with all its stopped calls in one message, and takes its rows out of C. A wake that did not
  reach the tab puts its rows back. Above the line it wakes nobody

A machine that cannot be measured is left as it was: nothing is written, and the state file grows stale, which its
readers take as `unknown`.
"""
from __future__ import annotations

import asyncio
import logging
import time
from dataclasses import dataclass, field
from typing import NamedTuple

from backend.accounts.client_message import send_to_tab
from backend.machine_load.blocked_store import put_back_blocked, take_blocked
from backend.machine_load.bundles import Bundle
from backend.machine_load.line_config import LineConfig, read_line_config
from backend.machine_load.line_judge import UNDER, is_above, next_state, reading_of
from backend.machine_load.line_state import read_line_state
from backend.machine_load.line_state_writer import save_line_state
from backend.machine_load.load_notice import (OWNER_ASLEEP, OWNER_GONE, STILL_RUNNING, heavy_bundle_notice,
                                              wake_notice)
from backend.machine_load.machine_now import read_machine_with_bundles
from backend.machine_load.machine_sample import SampleError
from backend.machine_load.notice_record import bundle_key, load_notices, save_notices
from backend.machine_load.notice_routing import (OWNER, Recipient, TabPresence, is_told_about, notice_due,
                                                 notice_recipients)
from backend.machine_load.reader_masks import top_for_nobody, top_for_tab
from backend.machine_load.watch_sensors import is_tab, parent_id_of, platform_tab, presence
from backend.terminal.receipt import Stage

logger = logging.getLogger(__name__)

#: How long after the backend starts the first look is made (not while it is still starting)
STARTUP_DELAY_SEC = 5.0
#: The shortest time between two looks, whatever the settings say
MIN_INTERVAL_SEC = 1.0
SECONDS_PER_MINUTE = 60.0

#: The state of the last look; None until the first look, which takes the state file's (a restart keeps the state)
_previous: str | None = None


@dataclass
class WatchLook:
    """What one look did: the state it wrote, the tabs it told about heavy bundles and the tab it woke."""
    state: str
    told: list[str] = field(default_factory=list)
    woken: str | None = None


def forget_state() -> None:
    """Forget the state of the last look (for the tests)."""
    global _previous
    _previous = None


async def look_once(now: float | None = None) -> WatchLook | None:
    """Measure, decide, write and tell once (see the module docstring). → what it did; None when the machine could
    not be measured."""
    global _previous
    now = time.time() if now is None else now
    config, is_config_found = read_line_config()
    try:
        machine, bundles = await asyncio.to_thread(read_machine_with_bundles, config)
    except SampleError as error:
        logger.warning("load watch: the machine could not be measured: %s", error)
        return None
    previous = _previous if _previous is not None else read_line_state(config, now=now)
    state = next_state(previous, reading_of(machine), config, is_config_found=is_config_found)
    try:
        await asyncio.to_thread(_save_for_every_tab, machine, state)
    except OSError:
        logger.exception("load watch: the state file could not be written")
    if state != _previous:
        logger.info("load watch: state=%s (was %s) load1=%.2f tab_load=%.2f outside_load=%.2f cores=%d pressure=%s "
                    "settings=%s", state, previous, machine["load1"], machine["tab_load"], machine["outside_load"],
                    machine["cores"], machine["pressure"], "found" if is_config_found else "defaults")
    _previous = state
    look = WatchLook(state=state)
    if is_above(state):
        look.told = await _tell_owners(machine, bundles, state, config, now)
    elif state == UNDER:
        look.woken = await _wake_one()
    return look


async def watch_loop() -> None:
    """Look every `interval_minutes` of the settings, the first time shortly after the start."""
    logger.info("load watch started")
    try:
        await asyncio.sleep(STARTUP_DELAY_SEC)
        while True:
            try:
                await look_once()
            except asyncio.CancelledError:
                raise
            except Exception:
                logger.exception("load watch: a look failed")
            config, _ = read_line_config()
            await asyncio.sleep(max(MIN_INTERVAL_SEC, config.interval_minutes * SECONDS_PER_MINUTE))
    except asyncio.CancelledError:
        logger.info("load watch cancelled")
        raise


class _Due(NamedTuple):
    """A bundle whose notice is due: the notice's count, the tabs still owed it (empty at the first notice), the recipients
    and the message each is sent."""
    key: str
    count: int
    owed: list[str]
    recipients: tuple[Recipient, ...]
    messages: list[tuple[Recipient, str]]
    entry: dict
    bundle: Bundle


async def _tell_owners(machine: dict, bundles: tuple[Bundle, ...], state: str, config: LineConfig,
                       now: float) -> list[str]:
    """Tell the tabs about the heavy bundles that are due a notice. A notice the client's gate refused (no account is
    clear for a sleeping recipient: `Stage.GATED`) is not counted as told: the recipient stays in the bundle's `owed`
    list and is told the same notice at the next look, while the recipients that were told are not told twice. The
    messages of all the bundles are sent at once (a send may check its arrival for a minute: one look must not wait for
    each of them in turn, or the state file it wrote first would go stale). → the tabs the notices reached."""
    record = await asyncio.to_thread(load_notices, now)
    dues = [due for entry, bundle in zip(machine["top"], bundles)
            if (due := await _due_notice(entry, bundle, record, machine, state, config, now)) is not None]
    stages = iter(await asyncio.gather(*(send_to_tab(recipient.tab, text) for due in dues for recipient, text in due.messages)))
    reached: list[str] = []
    for due in dues:
        gated: list[str] = []
        for recipient, _text in due.messages:
            stage = next(stages)
            logger.info("load watch: heavy bundle group=%d pid=%d tab=%s notice=%d to=%s role=%s sent=%s",
                        due.bundle.group_id, due.bundle.first.pid, due.entry["tab"], due.count, recipient.tab,
                        recipient.role, stage.value)
            if stage is Stage.GATED:
                gated.append(recipient.tab)
            elif stage:
                reached.append(recipient.tab)
        if not due.recipients:
            logger.warning("load watch: nobody to tell about heavy bundle group=%d tab=%s (no tab of platform_tier=%s)",
                           due.bundle.group_id, due.entry["tab"], config.platform_tier)
        if gated and not due.owed and len(gated) == len(due.recipients):
            continue                                       # nobody was told: the next look tells the first notice
        last_at = record[due.key]["last_at"] if due.owed else now
        record[due.key] = {"count": due.count, "last_at": last_at, **({"owed": gated} if gated else {})}
    try:
        await asyncio.to_thread(save_notices, record)
    except OSError:
        logger.exception("load watch: the record of notices could not be written")
    return reached


async def _due_notice(entry: dict, bundle: Bundle, record: dict, machine: dict, state: str, config: LineConfig,
                      now: float) -> _Due | None:
    """The notice a bundle is due, with its messages written; None when it is not due (or not told about at all)."""
    if not is_told_about(entry, config):
        return None
    key = bundle_key(bundle)
    told = record.get(key)
    owed = _owed_tabs(told)
    count = told["count"] if owed else notice_due(told, now, config)
    if count is None:
        return None
    owner, recipients = await asyncio.to_thread(_recipients_of, entry, count, config)
    messages: list[tuple[Recipient, str]] = []
    for recipient in (r for r in recipients if not owed or r.tab in owed):
        why = None if recipient.role == OWNER else (
            OWNER_GONE if owner is None else OWNER_ASLEEP if not owner.is_awake else STILL_RUNNING)
        seen = entry if recipient.role == OWNER else (await asyncio.to_thread(top_for_tab, [entry], recipient.tab))[0]
        messages.append((recipient, heavy_bundle_notice(seen, bundle, machine, state, config, role=recipient.role,
                                                            why=why, count=count)))
    return _Due(key, count, owed, recipients, messages, entry, bundle)


def _owed_tabs(told: dict | None) -> list[str]:
    """The tabs a bundle's last notice was not told to because the client's gate refused it, in its record."""
    owed = told.get("owed") if told is not None else None
    return [tab for tab in owed if isinstance(tab, str)] if isinstance(owed, list) else []


def _save_for_every_tab(machine: dict, state: str) -> None:
    """Write the state file with the bundles a reader that has read no boundary may read. Blocking."""
    save_line_state({**machine, "top": top_for_nobody(machine["top"])}, state)


def _recipients_of(entry: dict, count: int,
                   config: LineConfig) -> tuple[TabPresence | None, tuple[Recipient, ...]]:
    """The bundle's own tab (None = gone) and the tabs to tell about it. Blocking."""
    owner = presence(entry["tab"])
    parent = presence(parent_id_of(entry["tab"], entry["parent"]))
    return owner, notice_recipients(owner, parent, platform_tab(config), is_repeat=count > 1)


async def _wake_one() -> str | None:
    """Wake the next tab a hook stopped (see the module docstring). → the tab woken; None when there was none."""
    try:
        split = await asyncio.to_thread(take_blocked, is_tab)
    except OSError:
        logger.exception("load watch: the record of stopped calls could not be read")
        return None
    if split is None:
        return None
    if split.dropped_count:
        logger.info("load watch: dropped %d stopped calls with no tab to wake", split.dropped_count)
    if split.tab is None:
        return None
    stage = await send_to_tab(split.tab, wake_notice(split.taken))
    logger.info("load watch: woke tab=%s calls=%d sent=%s", split.tab, len(split.taken), stage.value)
    if stage.counts_as_sent:                                  # a wake that may have been typed is not sent again
        return split.tab
    try:
        await asyncio.to_thread(put_back_blocked, split.taken)
    except OSError:
        logger.exception("load watch: the stopped calls of tab=%s could not be put back", split.tab)
    return None
