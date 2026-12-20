"""One call to another machine's backend (`agent_message_peers`), and what came back.

Used by `routes/agent_messages.py` (the tab list and a message handed over directly), `peer_patrol.py` (the watch),
`outbox_flush.py` (a kept message sent again), `backend/tickets/ticket_relay.py` (a ticket's commands) and
`backend/remote_run/relay.py` (a command run on the other machine).
"""
from __future__ import annotations

import asyncio
import http.client
import json
import logging
import socket
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field

logger = logging.getLogger(__name__)

# How long to wait for the other backend when a message is handed over. It runs its own check before it delivers, so
# this is longer than that check's own limit.
RELAY_TIMEOUT_SEC = 240.0
# How long to wait for the other machine's tab list. A machine that is down must not keep the caller waiting (= no
# check runs for a list, so a short wait is enough).
PEER_LIST_TIMEOUT_SEC = 10.0
# How long to wait for the connection itself before any call. urllib uses one limit for connecting and for reading,
# so without this a machine that sleeps would hold a handed-over message for the whole `RELAY_TIMEOUT_SEC` before it is
# kept (= a connection over the tailnet opens in well under a second when the machine is up). A call whose own
# timeout is shorter waits no longer than that for the connection, so that it does not hold its thread past its limit.
CONNECT_TIMEOUT_SEC = PEER_LIST_TIMEOUT_SEC
# The paths the backends call on each other (= accepted only from a configured machine's address).
RELAYED_PATH = "/agent-messages/relayed"
PEER_TABS_PATH = "/agent-messages/tabs"
# The doors a ticket's commands cross by (`<path>/<ticket id>/<command>`, and the list at the path itself).
TICKETS_PATH = "/agent-messages/tickets"
# The door that lists the tickets a tab of the calling machine holds, each as one line of its list.
TICKETS_HELD_PATH = f"{TICKETS_PATH}/held"
# The doors a command run for another machine crosses by (`tabs remote-run`: `POST` the request here, `GET <path>/<run id>`).
REMOTE_RUNS_PATH = "/agent-messages/remote-runs"


@dataclass(frozen=True)
class PeerReply:
    """What one call got back. `status` is the HTTP status, or None when no answer came.

    `connected` tells the two ways of getting no answer apart: False = the request could not be sent (connection
    refused, timed out while connecting, no route): it did not arrive. True = the request was sent and the answer
    never came (timed out while reading, connection dropped): it may have arrived."""

    status: int | None
    body: dict = field(default_factory=dict)
    connected: bool = False

    @property
    def answered(self) -> bool:
        return self.status is not None


def _call_peer(url: str, payload: dict | None, timeout: float) -> tuple[int, dict]:
    _check_connects(url, min(CONNECT_TIMEOUT_SEC, timeout))
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    request = urllib.request.Request(url, data=data, method="POST" if data else "GET",
                                     headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:  # noqa: S310 (= url is from the settings)
            raw, status = response.read(), response.status
    except urllib.error.HTTPError as error:
        raw, status = error.read(), error.code
    try:
        body = json.loads(raw or b"{}")
    except ValueError:
        body = {}
    return status, body if isinstance(body, dict) else {}


def _check_connects(url: str, limit_sec: float = CONNECT_TIMEOUT_SEC) -> None:
    """Open and close a connection to the machine within `limit_sec`, so that a machine that is down is
    told apart in seconds. Raises `URLError` (= the request was never sent) when it does not open."""
    parts = urllib.parse.urlsplit(url)
    port = parts.port or (443 if parts.scheme == "https" else 80)
    try:
        socket.create_connection((parts.hostname, port), timeout=limit_sec).close()
    except OSError as error:
        raise urllib.error.URLError(error) from None


async def call_peer(name: str, peer: dict, path: str, payload: dict | None = None,
                    timeout: float = RELAY_TIMEOUT_SEC) -> PeerReply:
    """Call the other machine's backend once. `payload` None = GET, else POST of its JSON."""
    try:
        status, body = await asyncio.to_thread(_call_peer, peer["url"] + path, payload, timeout)
    except urllib.error.URLError as error:
        # urllib wraps what goes wrong while connecting and sending, and nothing that happens after the request left
        logger.warning("agent message: peer %s could not be reached: %s", name, error)
        return PeerReply(None, connected=False)
    except (OSError, http.client.HTTPException) as error:
        logger.warning("agent message: peer %s gave no answer after the request was sent: %s", name, error)
        return PeerReply(None, connected=True)
    return PeerReply(status, body, connected=True)
