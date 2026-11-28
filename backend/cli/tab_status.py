"""`tabs status`: two lines on what this tab still holds, its tickets and its child tabs.

    tabs status                 line 1: the tickets this tab holds that are not closed: how many, how many wait (`waiting`),
                                how many wait for the operator (`waiting-operator`), and how many carry each mark.
                                line 2: the child tabs this tab opened: how many, how long the one that has been still the
                                longest has done nothing, and `all-tokens`, the tokens of their conversations (input, cache
                                write, cache read and output together). `none` is a figure there is nothing to read from

`tabs.py` reads the command word and hands the rest here with its way of calling the backend. The door is `GET /tab-status`
(`backend/routes/tab_status.py`); the tab that asks is `PWA_SID`. There are always two lines on stdout: when the counts
cannot be read both say `UNKNOWN (<reason>)` and the command ends with 1.
"""
from __future__ import annotations

import os
import sys
import urllib.parse
from collections.abc import Callable

USAGE = "tabs status"
#: How long the answer is waited for: it normally comes in well under a second, and whoever reads the lines at a start
#: must not hang on a backend that is stuck
TIMEOUT_SEC = 10.0
MINUTE_SEC = 60
HOUR_SEC = 60 * MINUTE_SEC
DAY_SEC = 24 * HOUR_SEC


def run(argv: list[str], call: Callable[..., tuple[int, object]]) -> int:
    """Run `tabs status` with `argv` (= the words after `status`)."""
    if argv:
        print(f"usage: {USAGE}", file=sys.stderr)
        return 2
    tab = os.environ.get("PWA_SID")
    if not tab:
        return _unknown("no PWA_SID: run it inside a tab")
    status, body = call(f"/tab-status?{urllib.parse.urlencode({'tab': tab})}", timeout=TIMEOUT_SEC)
    if status != 200 or not isinstance(body, dict) or "tickets" not in body or "children" not in body:
        detail = body.get("detail") if isinstance(body, dict) else None
        message = detail.get("message") if isinstance(detail, dict) else detail
        return _unknown(f"HTTP {status}: {message}")
    print(tickets_line(body["tickets"]))
    print(children_line(body["children"]))
    return 0


def tickets_line(tickets: dict) -> str:
    marks = ", ".join(f"{mark} {count}" for mark, count in tickets["marks"].items())
    line = (f"tickets: {tickets['held']}, waiting {tickets['waiting']}, "
            f"waiting-operator {tickets['waiting_operator']}, marks: {marks}")
    notes = []
    if tickets["unanswered"]:
        notes.append(f"not counted, no answer from: {' '.join(tickets['unanswered'])}")
    if tickets["age_unread"]:
        notes.append(f"age not read: {tickets['age_unread']}")
    return line + "".join(f" ({note})" for note in notes)


def children_line(children: dict) -> str:
    still, tokens = children["oldest_activity_sec"], children["tokens"]
    line = (f"children: {children['count']}, oldest activity {'none' if still is None else _ago(still)}, "
            f"all-tokens {'none' if tokens is None else _amount(tokens)}")
    return line + (f" (no record: {children['without_record']})" if children["without_record"] else "")


def _ago(seconds: int) -> str:
    if seconds < MINUTE_SEC:
        return f"{seconds}s ago"
    if seconds < HOUR_SEC:
        return f"{seconds // MINUTE_SEC}m ago"
    if seconds < DAY_SEC:
        return f"{seconds // HOUR_SEC}h{seconds % HOUR_SEC // MINUTE_SEC:02d}m ago"
    return f"{seconds // DAY_SEC}d{seconds % DAY_SEC // HOUR_SEC:02d}h ago"


def _amount(tokens: int) -> str:
    if tokens < 1000:
        return str(tokens)
    if tokens < 999_950:          # from here one decimal of thousands would read 1000.0k
        return f"{tokens / 1000:.1f}k"
    return f"{tokens / 1_000_000:.1f}M"


def _unknown(reason: str) -> int:
    reason = " ".join(reason.split())
    print(f"tickets: UNKNOWN ({reason})")
    print(f"children: UNKNOWN ({reason})")
    return 1
