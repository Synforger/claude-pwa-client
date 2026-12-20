"""`tabs usage-cost`: asks this machine's backend what an account's conversations cost within a span of time, here or
on another machine (`--peer`), and prints the answer as one line of JSON. Called by `cli/tabs.py`, which hands it the
call to the backend. It uses the standard library alone, as `tabs` does.

Exit 0 with the answer; 3 when the other machine does not answer (= it sleeps, or its backend is down), so that a
program can tell this from every other failure, which is 1; 2 for arguments that cannot be read. A failure is one line
on stderr.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
import urllib.parse
from collections.abc import Callable

EXIT_FAILED = 1
EXIT_PEER_UNREACHABLE = 3
#: The codes of a machine that does not answer (`peers/peer_health_judgement.py`)
PEER_UNREACHABLE_CODES = ("agent_message_peer_offline", "agent_message_peer_unreachable")
#: Longer than the backend waits for the other machine (`routes/usage_cost.py`: 60 seconds), so that its reason arrives
TIMEOUT_SEC = 90


def run(argv: list[str], call: Callable[..., tuple[int, object]]) -> int:
    parser = argparse.ArgumentParser(
        prog="tabs usage-cost",
        description="What the conversations of an account cost within a span of time, as one line of JSON.")
    parser.add_argument("--peer", help="ask this machine of agent_message_peers instead of this one")
    parser.add_argument("--account", required=True, help="an account of the answering machine's configuration")
    parser.add_argument("--since", required=True, type=_epoch_seconds, help="epoch seconds")
    parser.add_argument("--until", type=_epoch_seconds, help="epoch seconds, not included (default: now)")
    asked = parser.parse_args(argv)
    if asked.until is not None and asked.until <= asked.since:
        parser.error("--until must be later than --since")
    query = {name: value for name, value in vars(asked).items() if value is not None}
    status, body = call(f"/usage-cost?{urllib.parse.urlencode(query)}", timeout=TIMEOUT_SEC)
    if status == 200 and isinstance(body, dict) and "usd" in body:
        print(json.dumps(body, ensure_ascii=False))
        return 0
    detail = body.get("detail") if isinstance(body, dict) else None
    detail = detail if isinstance(detail, dict) else {"message": str(detail or body)}
    code = detail.get("code", status)
    message = " ".join(str(detail.get("message", "")).split())
    print(f"tabs: usage-cost [{code}]: {message}", file=sys.stderr)
    return EXIT_PEER_UNREACHABLE if code in PEER_UNREACHABLE_CODES else EXIT_FAILED


def _epoch_seconds(text: str) -> int:
    """Whole seconds from a number such as `1796000000` or `1796000000.5`."""
    try:
        value = float(text)
    except ValueError:
        value = math.nan
    if not math.isfinite(value) or value < 0:
        raise argparse.ArgumentTypeError(f"not epoch seconds: {text}")
    return int(value)
