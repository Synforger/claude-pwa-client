"""Decides which bundles the load watch tells about and when, which tabs it tells, and which tab hears of the bundles a
child left when it was closed or put to sleep. Touches no file: the caller reads which tabs exist and are awake
(`watch_sensors.py`) and what was told before (`notice_record.py`).

While the machine is above its line (`narrow` or `stop`), a bundle of a tab whose CPU% sum is at `cpu_percent` or more
and whose oldest process has run `age_minutes` or more is told about, at most once every `notify_minutes`.

Above the line no sleeping tab is woken: waking one starts a claude, which adds to the load the notice is about.

A heavy bundle's notice goes to:

    its tab, awake                     the tab; from the second notice on (the bundle still runs `notify_minutes`
                                       after the first), its parent too when the tab is a child
    its tab, asleep                    the parent when it is awake, else the platform's tab
    no tab any more (closed)           the platform's tab

A parent that is asleep is replaced by the platform's tab the same way. The platform's tab is the tab of the tier the
settings name (`platform_tier`, see `watch_sensors.platform_tab`); it is told even when it sleeps, as the last one who
can act. Without that setting or such a tab, a notice that would go to it goes nowhere.
"""
from __future__ import annotations

from dataclasses import dataclass

from backend.machine_load.line_config import LineConfig

OWNER, PARENT, PLATFORM = "owner", "parent", "platform"


@dataclass(frozen=True)
class TabPresence:
    """A tab that exists, and whether its claude runs (False = asleep, or no claude)."""
    id: str
    is_awake: bool


@dataclass(frozen=True)
class Recipient:
    """A tab to tell, and as what: the bundle's own tab (`OWNER`), its parent (`PARENT`) or the platform's tab
    (`PLATFORM`)."""
    tab: str
    role: str


def is_told_about(entry: dict, config: LineConfig) -> bool:
    """Whether the bundle `entry` (of `top`) is one to tell its tab about above the line."""
    return (not entry["outside"] and entry["cpu_percent"] >= config.cpu_percent
            and entry["age_seconds"] is not None and entry["age_seconds"] >= config.age_minutes * 60)


def notice_due(told: dict | None, now: float, config: LineConfig) -> int | None:
    """The number of the notice due now about a bundle whose record is `told` (`{"count", "last_at"}`, None = never
    told): 1 for the first, None while the last one is younger than `notify_minutes`."""
    if told is None:
        return 1
    if now - told["last_at"] < config.notify_minutes * 60:
        return None
    return told["count"] + 1


def notice_recipients(owner: TabPresence | None, parent: TabPresence | None, platform_tab: str | None, *,
                      is_repeat: bool) -> tuple[Recipient, ...]:
    """Who hears about a heavy bundle whose tab is `owner` (None = gone) with the parent `parent` (None = none, or
    gone); `is_repeat` for a notice after the first (see the module docstring)."""
    found: list[Recipient] = []
    if owner is not None and owner.is_awake:
        found.append(Recipient(owner.id, OWNER))
        if is_repeat and parent is not None:
            found.append(_awake_or_platform(parent, platform_tab))
    elif owner is not None and parent is not None:
        found.append(_awake_or_platform(parent, platform_tab))
    elif platform_tab is not None:
        found.append(Recipient(platform_tab, PLATFORM))
    return _unique(found)


def left_bundles_recipient(parent: TabPresence | None, platform_tab: str | None, *,
                           is_above: bool) -> Recipient | None:
    """Who hears of the bundles a child left behind: its parent (`parent`, None = gone), unless the parent sleeps
    while the machine is above the line (`is_above`) or is gone, when the platform's tab hears instead."""
    if parent is not None and (parent.is_awake or not is_above):
        return Recipient(parent.id, PARENT)
    return None if platform_tab is None else Recipient(platform_tab, PLATFORM)


def _awake_or_platform(parent: TabPresence, platform_tab: str | None) -> Recipient | None:
    """The parent when it is awake, else the platform's tab (None without one)."""
    if parent.is_awake:
        return Recipient(parent.id, PARENT)
    return None if platform_tab is None else Recipient(platform_tab, PLATFORM)


def _unique(found: list[Recipient | None]) -> tuple[Recipient, ...]:
    """`found` without None and without a second entry for one tab (the first one's role stays)."""
    seen: set[str] = set()
    result = []
    for recipient in found:
        if recipient is not None and recipient.tab not in seen:
            seen.add(recipient.tab)
            result.append(recipient)
    return tuple(result)
