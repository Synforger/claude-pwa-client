"""Reads how much swap the machine uses, for the sleep patrol's record: how much was read back from swap since the last
look, and how much swap is in use. Blocking (a `vm_stat` run); callers on the event loop run it in a thread.

The swap-ins are `vm_stat`'s `Swapins` page count; `psutil.swap_memory().sin` is not used, since on macOS it counts every
page-in (files included), not swap. On another system nothing is read. The memory pressure level is not read here: it
is `machine_load/memory_level.py`, read by the memory loop (`memory_watch.py`).

Used by `sleep_patrol.py`.
"""
from __future__ import annotations

import logging
import re
import subprocess
import sys
from dataclasses import dataclass

import psutil

logger = logging.getLogger(__name__)

VM_STAT_TIMEOUT_SEC = 5.0
_PAGE_SIZE = re.compile(r"page size of (\d+) bytes")
_SWAPINS = re.compile(r"^Swapins:\s+(\d+)\.?$", re.M)

# The swap-in page count seen on the previous look (= the look's amount is the difference).
_last_swapins: int | None = None


@dataclass(frozen=True)
class MemoryFacts:
    """What was read about the machine's memory. `None` = it could not be read.

    swapins_mb:   megabytes read back from swap since the previous look (None on the first look)
    swap_used_mb: megabytes of swap in use
    """
    swapins_mb: float | None = None
    swap_used_mb: float | None = None


def read_memory() -> MemoryFacts:
    """The swap read back since the previous call and the swap in use. Blocking."""
    global _last_swapins
    if sys.platform != "darwin":
        return MemoryFacts()
    swapins = _read_swapins()
    since = None
    if swapins is not None and _last_swapins is not None and swapins[0] >= _last_swapins:
        since = (swapins[0] - _last_swapins) * swapins[1] / (1024 * 1024)
    _last_swapins = swapins[0] if swapins is not None else None
    return MemoryFacts(swapins_mb=since, swap_used_mb=psutil.swap_memory().used / (1024 * 1024))


def _read_swapins() -> tuple[int, int] | None:
    """`vm_stat`'s swap-in page count and the page size."""
    try:
        out = subprocess.run(["vm_stat"], capture_output=True, text=True, timeout=VM_STAT_TIMEOUT_SEC,
                             check=True).stdout
    except (OSError, subprocess.SubprocessError):
        logger.debug("sleep: vm_stat could not be read")
        return None
    page, swapins = _PAGE_SIZE.search(out), _SWAPINS.search(out)
    if page is None or swapins is None:
        return None
    return int(swapins.group(1)), int(page.group(1))
