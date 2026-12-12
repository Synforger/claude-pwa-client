"""Read a ticket kept on the other machine, from the machine whose tab typed `tabs ticket show`. A ticket's home is the machine
named at the head of its id. The command goes to that machine's backend through the doors under `/agent-messages/tickets`
(`relay_home.py` is the receiving end) and its answer comes back as it was. A machine that does not answer is `503
ticket_peer_down`, and the tab tries again when it is back. A stop of the backend ends the wait for the other machine
(`BackendStopping`, `ticket_stop.py`). Called by `routes/tickets.py` and `ticket_held.py`.
"""
from __future__ import annotations

import logging
import urllib.parse
from datetime import datetime, timezone
from typing import NamedTuple

from backend._common import config as _config
from backend._common.errors import raise_error
from backend._internal.stop_signal import BackendStopping, is_stopping, until_stop
from backend.peers import peer_health
from backend.peers.peer_call import TICKETS_PATH, PeerReply, call_peer
from backend.peers.peer_health_judgement import unreachable_message
from backend.routes.agent_messages import allowed_for_peer, peer_refusal_message
from backend.tickets import relay_judgement
from backend.tickets.relay_judgement import HERE

logger = logging.getLogger(__name__)


class Home(NamedTuple):
    """The other machine that keeps a ticket: its name in the configuration and its entry there."""

    name: str
    peer: dict


def home_of(ticket: str) -> Home | None:
    """The other machine a ticket is kept on, or None when it is kept on this one. `ticket_unknown` when the machine named
    in its id is neither this one nor one of the configured peers."""
    peers = _config.AGENT_MESSAGE_PEERS
    where = relay_judgement.home_of(ticket, _config.MACHINE_NAME, peers)
    if where is None:
        raise_error(404, "ticket_unknown", f"その id の票がありません: {ticket}", id=ticket)
    return None if where == HERE else Home(where, peers[where])


def _refusal_of(name: str, reply: PeerReply) -> None:
    """Give the other machine's refusal back to the tab as the HTTP error it was."""
    detail = reply.body.get("detail") if isinstance(reply.body.get("detail"), dict) else {}
    params = {key: value for key, value in (detail.get("params") or {}).items() if key not in ("status_code", "code", "message")}
    raise_error(reply.status if reply.status is not None and 400 <= reply.status < 600 else 502,
                detail.get("code") or "ticket_peer_failed",
                detail.get("message") or f"{name} の機械が理由を付けずに失敗を返しました (HTTP {reply.status})", **{**params, "peer": name})


def _may_talk_to(home: Home, sender: str) -> None:
    """The tab's account may talk to that machine (= the peer's `accounts`, as for a message)."""
    if not allowed_for_peer(home.peer, sender):
        raise_error(403, "agent_message_peer_not_allowed", peer_refusal_message(home.name, sender), peer=home.name)


async def show(home: Home, reader: str, ticket: str) -> dict:
    """`tabs ticket show` for a ticket kept on `home`: the home machine judges each line for this tab and gives no line of
    the operator's own words. → its answer. `503 ticket_peer_down` when it does not answer (= nothing is kept). A stop of the
    backend ends the wait (`BackendStopping`)."""
    _may_talk_to(home, reader)
    if is_stopping():
        raise BackendStopping
    try:
        reply = await until_stop(call_peer(home.name, home.peer, f"{TICKETS_PATH}/{ticket}?reader={urllib.parse.quote(reader, safe='')}"))
    except BackendStopping:
        logger.info("ticket relay: op=show id=%s to=%s result=stopped", ticket, home.name)
        raise
    record = await peer_health.record_reply(home.name, home.peer, reply)
    if reply.status is None:
        logger.info("ticket relay: op=show id=%s to=%s result=down", ticket, home.name)
        raise_error(503, "ticket_peer_down",
                    f"{unreachable_message(home.name, record, datetime.now(timezone.utc))}。 票はその機械にあるので、 戻ってからやり直してください",
                    peer=home.name)
    if reply.status != 200:
        logger.info("ticket relay: op=show id=%s to=%s result=refused http=%s", ticket, home.name, reply.status)
        _refusal_of(home.name, reply)
    logger.info("ticket relay: op=show id=%s to=%s result=ok", ticket, home.name)
    return reply.body
