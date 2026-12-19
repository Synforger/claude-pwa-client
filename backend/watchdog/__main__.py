"""Entry of the watchdog: `python -m backend.watchdog --port <port> --label <launchd label>`. Started by launchd every 30 seconds."""
from __future__ import annotations

import sys
import time
from collections.abc import Sequence

from backend.watchdog.watch_args import parse_args
from backend.watchdog.watch_run import run_once


def main(argv: Sequence[str]) -> int:
    run_once(parse_args(argv), now=time.time())
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
