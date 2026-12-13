"""`tabs child-account`: the account a child tab opened now would run on.

    tabs child-account [--account <account>]
                                prints that account's name alone, one line (when the tier forces the account of
                                its children and that took the place of the one named, one line on stderr says so).
                                `--account` asks for `tabs new --account <account>`. No tab is opened and nothing is
                                written.

A program that has to know the account before a child is opened reads the one line. It ends with 0 and the name, with 1
when the question is refused (an unknown account, an unknown tab, not inside a tab of the client), and with 3 when the
backend gives no account to go by (it does not answer, or names none); the reason is one line on stderr.

`tabs.py` reads the command word and hands the rest here with its way of calling the backend. The door is
`GET /sessions/{id}/child-account` (`backend/routes/child_sessions.py`), which chooses as `tabs new` does; the tab
that asks is `PWA_SID`, a child tab included.
"""
from __future__ import annotations

import os
import sys
import urllib.parse
from collections.abc import Callable

USAGE = "tabs child-account [--account <account>]"
#: The exit code when the backend gives no account to go by
NO_ANSWER = 3


def run(argv: list[str], call: Callable[..., tuple[int, object]]) -> int:
    """Run `tabs child-account` with `argv` (= the words after `child-account`)."""
    if argv and not (len(argv) == 2 and argv[0] == "--account" and argv[1].strip()):
        print(f"usage: {USAGE}", file=sys.stderr)
        return 2
    me = os.environ.get("PWA_SID")
    if not me:
        print("tabs: child-account works only inside a tab of the client (PWA_SID is not set)", file=sys.stderr)
        return 1
    query = f"?{urllib.parse.urlencode({'account': argv[1]})}" if argv else ""
    status, body = call(f"/sessions/{urllib.parse.quote(me)}/child-account{query}")
    if status == 200 and isinstance(body, dict) and body.get("account"):
        print(body["account"])
        if body.get("override"):
            print(body["override"], file=sys.stderr)
        return 0
    detail = body.get("detail") if isinstance(body, dict) else None
    if isinstance(detail, dict) and detail.get("code"):
        print(f"tabs: no account for a child [{detail['code']}]: {detail.get('message')}", file=sys.stderr)
        return 1
    reason = detail.get("message") if isinstance(detail, dict) else detail or "the answer names no account"
    print(f"tabs: no account for a child [{status}]: {reason}", file=sys.stderr)
    return NO_ANSWER
