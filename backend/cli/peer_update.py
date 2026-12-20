"""`tabs peer-update`: start the platform's update on the other machine, now (`docs/reference/agent-messages.md`).

    tabs peer-update <machine>

`<machine>` is a key of the client's `agent_message_peers`. This machine's backend asks that machine's, which starts its update
service and nothing else. Nothing is kept for later (= a start means something only now). When the other machine does not
answer, it ends within 10 seconds: it waits for its own backend at most `CALL_TIMEOUT_SEC`, and that backend waits for the other
machine for less (`WHOLE_CALL_LIMIT_SEC` of `backend/peer_update/relay.py`). Ends with 0 when it was started,
and with 1 and one line on stderr, `peer-update: <reason>`, when it was not (= the machine is not known, does not answer,
refused, or has no update service). `tabs.py` reads the command word and hands the rest here with its way of calling the backend.
"""
from __future__ import annotations

import sys
from collections.abc import Callable

USAGE = "tabs peer-update <machine>"
FAILED = 1
USAGE_EXIT = 2
#: A little longer than the backend's own wait for the other machine (`relay.WHOLE_CALL_LIMIT_SEC`), and under the 10 seconds the whole command may take.
CALL_TIMEOUT_SEC = 9

#: The backend's call: (path, form, method, timeout, body) → (HTTP status, JSON body); status 0 when nothing answered
Call = Callable[..., tuple[int, object]]


def run(argv: list[str], call: Call) -> int:
    """Run `tabs peer-update` with `argv` (= the words after `peer-update`). → 0 when the other machine started its update."""
    if len(argv) != 1 or argv[0].startswith("-"):
        print(f"usage: {USAGE}", file=sys.stderr)
        return USAGE_EXIT
    status, body = call(f"/peer-update/{argv[0]}", method="POST", body={}, timeout=CALL_TIMEOUT_SEC)
    if status == 200 and isinstance(body, dict) and body.get("kicked") is True:
        return 0
    print(f"peer-update: {_reason(status, body)}", file=sys.stderr)
    return FAILED


def _reason(status: int, body: object) -> str:
    detail = body.get("detail") if isinstance(body, dict) else None
    if isinstance(detail, dict) and detail.get("message"):
        return f"{detail['message']} [{detail.get('code', status)}]"
    return f"the backend answered {status}" if status else "the backend did not answer"
