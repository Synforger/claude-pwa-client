"""Which tab's addition to which ticket the check of its text did not let through, so that the tab's next `pass`, `ask` or
`close` of that ticket is refused until an addition of its goes through: typed in one line with the addition, the command
would otherwise move the ticket on without what the tab meant to leave in it.

Kept in this process's memory only, since the command to hold back comes seconds after the refusal: a restart forgets. The
machine that keeps the ticket remembers what its own check refused (`ticket_service.py` for its tabs, `relay_home.py` for
the other machine's), and a machine that sends a text to it remembers what its check refused before the text left
(`ticket_relay.py`). The lines are drawn there and in `ticket_pass.py`.
"""
from __future__ import annotations

import logging
from collections.abc import Iterator
from contextlib import contextmanager

from fastapi import HTTPException

from backend._common.errors import raise_error

logger = logging.getLogger(__name__)

#: The codes that say the check of a text did not let it through: the check of the machine that keeps the ticket
#: (`ticket_*`) and the check of a text before it leaves for that machine (`agent_message_*`)
REFUSAL_CODES = frozenset({"ticket_refused", "ticket_check_failed", "agent_message_refused", "agent_message_check_failed"})

#: (ticket's id, the tab as the ticket names it: `relay_judgement.tab_of`) -> the code its addition was refused with
_refusals: dict[tuple[str, str], str] = {}


@contextmanager
def remembering(ticket: str, tab: str) -> Iterator[None]:
    """Around the check of the text `tab` adds to `ticket`: a refusal of the text (`REFUSAL_CODES`) is remembered and goes
    on to the caller as it was."""
    try:
        yield
    except HTTPException as error:
        code = error.detail.get("code") if isinstance(error.detail, dict) else None
        if code in REFUSAL_CODES:
            _refusals[ticket, tab] = code
        raise


def remove(ticket: str, tab: str) -> None:
    """An addition of `tab` to `ticket` went through: nothing is held back any more."""
    _refusals.pop((ticket, tab), None)


def remove_all() -> None:
    """Forget every refusal, as a restart does."""
    _refusals.clear()


def refuse_while_remembered(ticket: str, tab: str, command: str) -> None:
    """`ticket_add_refused` while an addition of `tab` to `ticket` stands refused. `command` is the one the tab typed
    (`pass`, `ask` or `close`), named in the message."""
    code = _refusals.get((ticket, tab))
    if code is None:
        return
    logger.info("ticket %s: %s by %s held back, its addition was refused (%s)", ticket, command, tab, code)
    raise_error(409, "ticket_add_refused",
                f"その票への書き足しが断られたままです。 理由を直して add を打ち直してから {command} してください: {ticket}",
                id=ticket)
