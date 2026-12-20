"""The message the client sends the tab that wrote a kept message, when the kept message arrived, was refused, or was
dropped. The first line is the one the client's own notices begin with, so a reader can tell the operator did not type it.

Used by `outbox_flush.py`.
"""
from __future__ import annotations

from datetime import datetime

from backend.jsonl.jsonl_predicates import CLIENT_NOTICE_OPENING as OPENING
from backend.peers.outbox_judgement import EXPIRY_SEC, UNKNOWN_RECEIVER, words_taken

TAG = "peer-outbox"
DELIVERED = "delivered"
REFUSED = "refused"
EXPIRED = "expired"
UNCONFIRMED = "unconfirmed"

_HOUR_SEC = 3600


def _attr(value: str) -> str:
    return value.replace('"', "'").replace("\n", " ").replace("<", "&lt;")


def _words_told(entry: dict, answer: dict | None) -> dict:
    """What the other machine answered about the operator's words the kept message carried: `operator_said` and, when left
    out, `operator_said_left_out`. Empty when the message carried none."""
    return words_taken(answer or {}, True) if entry.get("operator_said_text") else {}


def _words_sentence(entry: dict, answer: dict | None) -> str:
    told = _words_told(entry, answer)
    if not told:
        return ""
    if told["operator_said"]:
        return " The operator's words you asked for went with it and are in that tab's conversation."
    return (" The operator's words you asked for did not go in: "
            f"{_attr(told.get('operator_said_left_out', 'unknown'))}. Quote the operator's words in a message if they are needed.")


def _sentence(event: str, entry: dict, detail: str, answer: dict | None = None) -> str:
    target = _attr(f"{entry['peer']}:{entry['to']}")
    kept_at = datetime.fromtimestamp(entry["kept_at"]).astimezone().strftime("%Y-%m-%d %H:%M")
    head = f"The message you sent to {target} at {kept_at} was kept because that machine did not answer."
    if event == DELIVERED:
        return f"{head} The machine is back and the message has arrived.{_words_sentence(entry, answer)}"
    if event == UNCONFIRMED:
        return (f"{head} The machine is back and typed the message into that tab, but could not confirm that it arrived. "
                "It may have arrived and was not sent again: check that tab's conversation before sending it again.")
    if event == EXPIRED:
        return (f"{head} The machine did not come back within {EXPIRY_SEC // _HOUR_SEC} hours, so the message was "
                "dropped. Send it again when the machine is back.")
    return f"{head} The machine is back but refused it, so the message was dropped: {detail}"


def notice_envelope(event: str, entry: dict, detail: str = "", code: str = "", answer: dict | None = None) -> str:
    """The notice about the kept message `entry` (= `DELIVERED` with the other machine's `answer`, which says whether the
    operator's words the message carried were put in the tab and why not, `REFUSED` with the other machine's code and words
    in `code` and `detail`, `UNCONFIRMED`, or `EXPIRED`)."""
    if code == UNKNOWN_RECEIVER:
        detail = "there is no such tab on that machine (it was renamed or closed)"
    target = _attr(f"{entry['peer']}:{entry['to']}")
    code_attribute = f' code="{_attr(code)}"' if code else ""
    told = _words_told(entry, answer) if event == DELIVERED else {}
    words_attributes = "".join((f' operator_said="{str(told["operator_said"]).lower()}"' if told else "",
                                f' operator_said_left_out="{_attr(told["operator_said_left_out"])}"'
                                if told.get("operator_said_left_out") else ""))
    return (f'{OPENING}\n<{TAG} event="{event}" to="{target}"{code_attribute}{words_attributes}>\n'
            f"{_sentence(event, entry, detail, answer)}\n"
            f"</{TAG}>")
