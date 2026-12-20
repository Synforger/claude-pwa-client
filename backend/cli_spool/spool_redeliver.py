"""Delivers one kept message the way the door of the backend would have: through `deliver_agent_message`, as the
message of the tab that wrote it, with the line that says it comes late in front of the text. Answers what the delivery
came to (`spool_judgement.py`) instead of raising, so that the patrol decides what to do with the file.

Used by `spool_patrol.py`.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass

from fastapi import HTTPException

from backend.cli_spool import spool_judgement
from backend.cli_spool.spool_notice import late_line

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Redelivery:
    """What delivering a kept message came to (`spool_judgement.DELIVERED` and the others), with the code and the words of
    the refusal when it raised one."""
    outcome: str
    code: str = ""
    detail: str = ""


async def redeliver(message: dict) -> Redelivery:
    """Deliver the kept `message` once. Never raises (but for a cancellation): an error nobody foresaw counts as a cause
    that may pass, so the message stays kept until it runs out of time."""
    # Imported here: the message routes are imported by the whole backend, and this package is read by `tabs`.
    from backend.routes.agent_messages import deliver_agent_message  # noqa: PLC0415
    try:
        answer = await deliver_agent_message(
            message["to"], f"{late_line(message)}\n{message['text']}", message_id=message["message_id"],
            sender=message["from"], hands_work=message["hands_work"])
    except HTTPException as error:
        detail = error.detail if isinstance(error.detail, dict) else {}
        code = str(detail.get("code") or "")
        return Redelivery(spool_judgement.outcome_of_refusal(code), code, str(detail.get("message") or error.detail))
    except Exception:
        logger.exception("kept message %s: delivering it failed unexpectedly", message["message_id"])
        return Redelivery(spool_judgement.TRY_LATER)
    return Redelivery(spool_judgement.outcome_of_answer(answer))
