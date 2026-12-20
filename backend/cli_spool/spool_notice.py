"""The words of what the patrol sends a tab about a kept message: the line that heads a message delivered late, and the
notice to the tab that wrote a message that was refused or ran out of time (and, for a report, to the parent that did not
get it). The first line of a notice is the one the client's own notices begin with, so a reader can tell the operator did
not type it.

Used by `spool_redeliver.py` and `spool_patrol.py`.
"""
from __future__ import annotations

from datetime import datetime

from backend.cli_spool.spool_judgement import EXPIRY_SEC, REPORT
from backend.jsonl.jsonl_predicates import CLIENT_NOTICE_OPENING as OPENING

TAG = "cli-spool"
REFUSED = "refused"
EXPIRED = "expired"

_HOUR_SEC = 3600


def _attr(value: str) -> str:
    return value.replace('"', "'").replace("\n", " ").replace("<", "&lt;")


def _typed_at(message: dict) -> str:
    return datetime.fromtimestamp(message["created_at"]).astimezone().strftime("%Y-%m-%d %H:%M")


def late_line(message: dict) -> str:
    """The line put before a kept message when it is delivered: when it was typed, and why it comes now."""
    return f"({_typed_at(message)} に打たれ、backend が止まっていたため今届きました)"


def _sentence(event: str, message: dict, detail: str, *, for_parent: bool) -> str:
    what = "report" if message["kind"] == REPORT else "message"
    head = (f"The {what} of the child tab {message['from']} to you, typed at {_typed_at(message)} while the backend "
            "did not answer, could not be delivered" if for_parent else
            f"The {what} you typed at {_typed_at(message)} to {message['to']} while the backend did not answer was kept "
            "and could not be delivered")
    if event == EXPIRED:
        return (f"{head}: it waited more than {EXPIRY_SEC // _HOUR_SEC} hours and was dropped. "
                + ("" if for_parent else "Send it again."))
    return f"{head}: {detail}. " + ("" if for_parent else "Send it again, or tell the receiver yourself.")


def notice_envelope(event: str, message: dict, detail: str = "", code: str = "", *, for_parent: bool = False) -> str:
    """The notice about the kept `message` that was refused (`REFUSED`, with the words and the code of the refusal in
    `detail` and `code`) or ran out of time (`EXPIRED`). `for_parent` words it for the parent of the child that wrote a
    report."""
    code_attribute = f' code="{_attr(code)}"' if code else ""
    return (f'{OPENING}\n<{TAG} event="{event}" to="{_attr(message["to"])}"{code_attribute}>\n'
            f"{_sentence(event, message, detail, for_parent=for_parent).rstrip()}\n"
            f"</{TAG}>")
