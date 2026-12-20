"""Reads the operating system's memory pressure level, with one system call and no process: the level Activity Monitor's
memory pressure shows (macOS `kern.memorystatus_vm_pressure_level`: 1 normal, 2 warning, 4 critical).

A `sysctl` run forks, and under a heavy load a fork takes seconds, so the readers that must answer while the machine is
short of memory (the sleep patrol's memory loop, the load watch, `tabs capacity`) call this instead. It imports nothing
outside the standard library: the Python that runs `tabs` has no psutil, and `machine_sample.py` imports this.

The handle of the C library is made once, at the first read, and kept. Reads no state, so any thread may call it.

Used by `sleep/memory_watch.py`, `machine_sample.py` and `capacity/capacity_sensors.py`.
"""
from __future__ import annotations

import ctypes
import ctypes.util
import logging
import sys

logger = logging.getLogger(__name__)

#: The levels the system answers; any other value is not taken
LEVELS = (1, 2, 4)
_NAME = b"kern.memorystatus_vm_pressure_level"

#: The handle of the C library, made at the first read (`_libc`)
_handle: ctypes.CDLL | None = None


def read_level() -> int | None:
    """The memory pressure level (1, 2 or 4); None when the system answers anything else or cannot be read (any system
    but macOS included)."""
    raw = read_raw()
    return raw if raw in LEVELS else None


def read_raw() -> int | None:
    """The number the system answers for the memory pressure level, whatever it is; None when it cannot be read (not
    macOS, the call fails). `machine_sample.py` tells a level that cannot be read from one that is not 1, 2 or 4."""
    if sys.platform != "darwin":
        return None
    try:
        libc = _libc()
        value = ctypes.c_int(0)
        size = ctypes.c_size_t(ctypes.sizeof(value))
        if libc.sysctlbyname(_NAME, ctypes.byref(value), ctypes.byref(size), None, 0) != 0:
            return None
    except (OSError, AttributeError):
        logger.debug("the memory pressure level could not be read")
        return None
    return value.value


def _libc() -> ctypes.CDLL:
    """The C library's handle, made once."""
    global _handle
    if _handle is None:
        _handle = ctypes.CDLL(ctypes.util.find_library("c"))
    return _handle
