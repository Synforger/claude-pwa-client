"""Refuse a message, or the line of a ticket's pass, to a tab that takes them only from named senders
(`agent_message_receivers`). Called before anything is typed and before the receiver is woken, by
`routes/agent_messages.py` (a message from a tab of this machine or of another) and by the tickets (`ticket_pass.py`,
`relay_home.py`). What the operator types or answers, and the client's own lines, do not come this way.

The sender is the id the caller gives, so this keeps tabs that work together to the intended route; it does not
authenticate them.
"""
from __future__ import annotations

import logging

from backend._common import config as _config
from backend._common.errors import raise_error
from backend._common.state import sessions_meta
from backend.message_guards.sender_judgement import is_sender_allowed, refusal_message

logger = logging.getLogger(__name__)

REFUSED_CODE = "agent_message_sender_not_allowed"


def refuse_unlisted_sender(receiver_id: str, sender: str, *, machine: str | None = None) -> None:
    """Raise 403 `agent_message_sender_not_allowed` when the tab `receiver_id` of this machine does not take messages
    from the tab `sender`, which is a tab of this machine, or of the other machine `machine`."""
    rule = _config.AGENT_MESSAGE_RECEIVERS.get(receiver_id)
    if rule is None:
        return
    named = sender if machine is None else f"{machine}:{sender}"
    meta = sessions_meta.get(sender) if machine is None else None
    is_child = meta is not None and meta.child and meta.parent_id == receiver_id
    if is_sender_allowed(rule, named, is_receiver_s_child=is_child):
        return
    logger.info("agent message refused: sender not allowed sender=%s receiver=%s", named, receiver_id)
    message = refusal_message(rule)
    raise_error(403, REFUSED_CODE, message, reason=rule.get("refusal", ""))
