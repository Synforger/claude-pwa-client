"""The load watch tells a heavy bundle's tab while it runs, its parent from the second notice on, and the platform's tab
when nobody awake owns it, never waking a sleeping tab but the platform's (`machine_load/notice_routing.py`)."""
from __future__ import annotations

import pytest

from backend.machine_load.line_config import LineConfig
from backend.machine_load.notice_routing import (OWNER, PARENT, PLATFORM, Recipient, TabPresence,
                                                 is_told_about, left_bundles_recipient, notice_due,
                                                 notice_recipients)

AWAKE_CHILD, ASLEEP_CHILD = TabPresence("child", True), TabPresence("child", False)
AWAKE_PARENT, ASLEEP_PARENT = TabPresence("parent", True), TabPresence("parent", False)
AP = "ap"
CONFIG = LineConfig()


@pytest.mark.parametrize(("owner", "parent", "platform", "is_repeat", "expected"), [
    # the owner is a child and awake: the child alone, then the parent too
    (AWAKE_CHILD, AWAKE_PARENT, AP, False, [("child", OWNER)]),
    (AWAKE_CHILD, AWAKE_PARENT, AP, True, [("child", OWNER), ("parent", PARENT)]),
    (AWAKE_CHILD, ASLEEP_PARENT, AP, True, [("child", OWNER), (AP, PLATFORM)]),   # the parent is not woken
    (AWAKE_CHILD, None, AP, True, [("child", OWNER)]),                            # not a child: no parent to add
    # the owner sleeps: it is not woken; the awake parent, else the platform's tab
    (ASLEEP_CHILD, AWAKE_PARENT, AP, False, [("parent", PARENT)]),
    (ASLEEP_CHILD, ASLEEP_PARENT, AP, False, [(AP, PLATFORM)]),
    (ASLEEP_CHILD, None, AP, False, [(AP, PLATFORM)]),
    # the owner is gone
    (None, None, AP, False, [(AP, PLATFORM)]),
    (None, None, None, False, []),                                                # no platform tab: nobody
    (ASLEEP_CHILD, ASLEEP_PARENT, None, True, []),
])
def test_the_recipients_of_a_heavy_bundle(owner, parent, platform, is_repeat, expected):
    found = notice_recipients(owner, parent, platform, is_repeat=is_repeat)
    assert found == tuple(Recipient(tab, role) for tab, role in expected)


def test_the_platform_tab_that_owns_the_bundle_is_told_once():
    owner = TabPresence(AP, True)
    assert notice_recipients(owner, TabPresence("x", False), AP, is_repeat=True) == (Recipient(AP, OWNER),)


@pytest.mark.parametrize(("parent", "is_above", "expected"), [
    (AWAKE_PARENT, True, Recipient("parent", PARENT)),
    (ASLEEP_PARENT, False, Recipient("parent", PARENT)),        # under the line a sleeping parent may be woken
    (ASLEEP_PARENT, True, Recipient(AP, PLATFORM)),
    (None, False, Recipient(AP, PLATFORM)),
])
def test_the_recipient_of_the_bundles_a_child_left(parent, is_above, expected):
    assert left_bundles_recipient(parent, AP, is_above=is_above) == expected


def _entry(cpu_percent: float = 90.0, age_seconds: int | None = 600, outside: bool = False) -> dict:
    return {"outside": outside, "cpu_percent": cpu_percent, "age_seconds": age_seconds}


@pytest.mark.parametrize(("entry", "expected"), [
    (_entry(), True),
    (_entry(age_seconds=599), False),       # younger than `age_minutes`
    (_entry(age_seconds=None), False),
    (_entry(cpu_percent=49.9), False),      # listed for its memory only
    (_entry(outside=True), False),          # outside the tabs: nobody to tell
])
def test_which_bundles_are_told_about(entry, expected):
    assert is_told_about(entry, CONFIG) is expected


def test_a_bundle_is_told_about_once_every_notify_minutes():
    assert notice_due(None, 1000.0, CONFIG) == 1
    told = {"count": 1, "last_at": 1000.0}
    assert notice_due(told, 1000.0 + 15 * 60 - 1, CONFIG) is None
    assert notice_due(told, 1000.0 + 15 * 60, CONFIG) == 2
