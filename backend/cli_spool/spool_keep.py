"""What `tabs report` and `tabs send` do when the backend gives no answer: keep the message (`spool_store.py`) for the
backend to deliver once it is back, unless the same sender already kept the same text for the same receiver (a sender
that types the command again must not put it to the receiver twice). Standard library only, because `tabs` imports it.

Used by `backend/cli/tabs.py`.
"""
from __future__ import annotations

import logging
import re
import time

from backend.cli_spool import spool_store
from backend.cli_spool.spool_judgement import REPORT

logger = logging.getLogger(__name__)

KEPT_SENTENCE = "backend に繋がりません。預けました。backend が戻ったら届けます"
ALREADY_KEPT_SENTENCE = "既に預けてあります"
# The id of a tab (`backend/_common/state.py`). A name is resolved by the backend, which does not answer now.
_TAB_ID = re.compile(r"^ses_[0-9a-f]{12}$")


def names_a_tab_by_id(to: str) -> bool:
    """Whether `to` is the id of a tab or `<machine>:<tab>`, which the backend resolves the same way when it is back; any
    other word is a name, and a name is not kept."""
    return bool(_TAB_ID.match(to) or (":" in to and not any(space in to for space in " \t\n")))


def keep_unanswered(kind: str, sender: str, to: str, text: str, *, message_id: str, hands_work: bool = True,
                    parent_state_before: str | None = None, reported_state: str | None = None) -> str | None:
    """Keep a message the backend did not answer, and say what was done in a sentence for the sender, or None when the
    message could not be written (the sender then sees the failure as before). `parent_state_before` and
    `reported_state` are the memo's state line before and after a report (`kind` is `REPORT`)."""
    try:
        if spool_store.find_same(sender, to, text) is not None:
            return ALREADY_KEPT_SENTENCE
        message = {"message_id": message_id, "kind": kind, "from": sender, "to": to, "text": text,
                   "hands_work": hands_work, "created_at": time.time()}
        if kind == REPORT:
            message.update(parent_state_before=parent_state_before, reported_state=reported_state)
        spool_store.keep(message)
    except OSError as error:
        logger.warning("the message could not be kept: %s", error)
        return None
    return KEPT_SENTENCE
