"""Reads the command line of the watchdog into a WatchConfig. Called by `__main__`."""
from __future__ import annotations

import argparse
from collections.abc import Sequence
from pathlib import Path

from backend.watchdog.watch_config import (
    LAUNCHCTL_DEFAULT,
    STALL_SEC_DEFAULT,
    TIMEOUT_SEC_DEFAULT,
    WatchConfig,
)


def parse_args(argv: Sequence[str]) -> WatchConfig:
    """The WatchConfig `argv` asks for. Exits with a usage message when it is wrong."""
    parser = argparse.ArgumentParser(
        prog="python -m backend.watchdog",
        description="Look once at the backend's /healthz and wake its launchd job when it has not answered for a while.",
    )
    parser.add_argument("--port", type=int, required=True, help="the backend's port on 127.0.0.1")
    parser.add_argument("--label", required=True, help="the launchd label of the backend's job")
    parser.add_argument("--state-file", type=Path, help="where the watchdog keeps its state (default: the client's data folder, watchdog/<label>.json)")
    parser.add_argument("--launchctl", default=LAUNCHCTL_DEFAULT, help="the launchctl to run (for tests)")
    parser.add_argument("--url", help="the address to ask (default: http://127.0.0.1:<port>/healthz)")
    parser.add_argument("--stall-sec", type=float, default=STALL_SEC_DEFAULT, help="how long without an answer is a stall")
    parser.add_argument("--timeout-sec", type=float, default=TIMEOUT_SEC_DEFAULT, help="how long one answer is waited for")
    args = parser.parse_args(argv)
    if "/" in args.label or not args.label:
        parser.error("--label is a launchd label, it has no '/'")
    return WatchConfig(
        url=args.url or f"http://127.0.0.1:{args.port}/healthz",
        label=args.label,
        state_file=args.state_file or _default_state_file(args.label),
        launchctl=args.launchctl,
        stall_sec=args.stall_sec,
        timeout_sec=args.timeout_sec,
    )


def _default_state_file(label: str) -> Path:
    # Read here, not at the top: the folder is the client's own (`backend/_common/paths.py`), whose import also makes
    # the client's folders, and a run that is given `--state-file` has no use for either.
    from backend._common import paths

    return paths.DATA_DIR / "watchdog" / f"{label}.json"
