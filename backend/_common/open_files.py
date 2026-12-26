"""The most files this process may hold open at once. Called by `main.py` when the backend starts.

launchd starts a service with a soft limit of 256 on macOS. The tabs' terminals, records and streams hold more than half of
that in normal use, and a page that asks for a hundred small files takes two each (its connection and the file), so without
a higher limit the backend cannot open the rest and cuts those answers off halfway.
"""
from __future__ import annotations

import logging
import resource

logger = logging.getLogger(__name__)

# About 7 times the need measured: 137 files held in normal use, and 2 windows that each load a page of 114 files at once
# (a connection and a file for each: 456).
OPEN_FILES_WANTED = 4096


def raise_open_file_limit(wanted: int = OPEN_FILES_WANTED) -> int:
    """Raise the soft limit on open files to `wanted`, or to the hard limit when that is lower. A limit that is already
    higher is left as it is, and a refusal of the system is logged, not raised. → the soft limit now in force."""
    soft, hard = resource.getrlimit(resource.RLIMIT_NOFILE)
    target = wanted if hard == resource.RLIM_INFINITY else min(wanted, hard)
    if soft == resource.RLIM_INFINITY or soft >= target:
        return soft
    try:
        resource.setrlimit(resource.RLIMIT_NOFILE, (target, hard))
    except (OSError, ValueError):
        logger.exception("open files: the limit stays at %d (wanted %d)", soft, target)
        return soft
    logger.info("open files: limit raised from %d to %d", soft, target)
    return target
