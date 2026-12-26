"""The endpoints that answer what an account's conversations cost on a machine within a span of time
(= `tabs usage-cost`). An account's official usage is the sum over every machine that runs it, so a program that sets
USD against it has to ask each of them.

`GET /usage-cost` is for the programs of this machine: it counts here (`usage/account_cost.py`) or, given `peer`, asks
that machine (`agent_message_peers`) at its `GET /agent-messages/usage-cost`, which answers only a configured machine,
and only about an account that machine may talk to. Nothing of a conversation leaves: the answer is sums and counts.
Nothing is kept for a machine that does not answer; the caller asks again.
"""
from __future__ import annotations

import asyncio
import logging
import time
import urllib.parse
from datetime import datetime, timezone
from typing import NoReturn

from fastapi import APIRouter, Query, Request

from backend._common import config as _config
from backend._common.errors import raise_error
from backend._common.local_door import require_this_machine
from backend._internal.stop_signal import BackendStopping, until_stop
from backend.peers import peer_health
from backend.peers.peer_call import PeerReply, call_peer
from backend.peers.peer_health_judgement import error_code, unreachable_message
from backend.routes.agent_messages import require_peer
from backend.usage.account_cost import account_cost
from backend.usage.record_cost import load_prices

logger = logging.getLogger(__name__)
router = APIRouter()

LOCAL_PATH = "/usage-cost"
PEER_PATH = "/agent-messages/usage-cost"
#: How long the other machine may take to answer. Counting 7 days of records (401 files, 20650 answers) took 1.7
#: seconds; about 35 times that leaves room for a slower machine whose files are not in memory.
PEER_TIMEOUT_SEC = 60.0
#: What a proxy in front of the other backend (`tailscale serve`) answers while that backend does not
GATEWAY_STATUSES = (502, 503, 504)
#: The fields of an answer, the only ones passed on from another machine's
ANSWER_FIELDS = ("account", "since", "until", "usd", "sessions", "answers", "unpriced_tokens", "usd_by_model",
                 "shared_with")
#: A field a machine of an older version does not send: it counts no model at another's price, so it has none to name
SUBSTITUTED = "substituted_models"


@router.get(LOCAL_PATH)
async def get_usage_cost(request: Request, account: str = Query(...), since: int = Query(...),
                         until: int | None = Query(None), peer: str | None = Query(None)) -> dict:
    """What the answers of an account cost from `since` up to, not including, `until`, on this machine or on `peer`.
    Only a program on this machine may ask.

    query:
        account (str): an account of the answering machine's configuration
        since (int):   epoch seconds
        until (int):   epoch seconds; left out, the time the answering machine counts at
        peer (str):    a name of `agent_message_peers`; left out, this machine
    """
    require_this_machine(request, "usage_cost_local_only")
    _refuse_bad_span(since, until)
    if peer is None:
        return await _count_here(account, since, until)
    return await _ask_peer(peer, account, since, until)


@router.get(PEER_PATH)
async def get_usage_cost_for_peer(request: Request, account: str = Query(...), since: int = Query(...),
                                  until: int | None = Query(None)) -> dict:
    """The same sums of this machine, for the backend of a configured other machine. An account that machine may not
    talk to (= its entry's `accounts`) is refused, as its tabs are not listed to it either."""
    peer_name, peer = require_peer(request)
    _refuse_bad_span(since, until)
    _refuse_unknown_account(account)
    if peer.get("accounts") is not None and account not in peer["accounts"]:
        raise_error(403, "agent_message_peer_not_allowed",
                    f"口座 {account} の数は {peer_name} の機械へ出せません (= 相手の設定の accounts に無い)",
                    peer=peer_name)
    return await _count_here(account, since, until)


def _refuse_bad_span(since: int, until: int | None) -> None:
    if since < 0 or (until is not None and until <= since):
        raise_error(400, "usage_bad_span", "since は 0 以上、 until は since より後の epoch 秒で渡してください")


def _refuse_unknown_account(account: str) -> None:
    if account not in _config.ACCOUNTS:
        raise_error(404, "usage_account_unknown", f"その口座は設定にありません: {account}", account=account)


async def _count_here(account: str, since: int, until: int | None) -> dict:
    _refuse_unknown_account(account)
    prices = await asyncio.to_thread(load_prices, _config.MODEL_PRICES_PATH)
    if prices is None:
        raise_error(409, "usage_prices_unset", "単価の表が読めません (= 設定の model_prices が指す file)")
    end = int(time.time()) if until is None else until
    return await asyncio.to_thread(account_cost, account, since, end, prices)


async def _ask_peer(name: str, account: str, since: int, until: int | None) -> dict:
    """The answer of the machine `name`. Its refusal is raised as the same HTTP error; a machine that does not answer
    is `503 agent_message_peer_offline` or `503 agent_message_peer_unreachable`, as for a message."""
    peer = _config.AGENT_MESSAGE_PEERS.get(name)
    if peer is None:
        raise_error(404, "agent_message_unknown_peer", f"その名前の相手の機械は設定にありません: {name}", peer=name)
    asked = {"account": account, "since": since, **({} if until is None else {"until": until})}
    try:
        reply = await until_stop(
            call_peer(name, peer, f"{PEER_PATH}?{urllib.parse.urlencode(asked)}", timeout=PEER_TIMEOUT_SEC))
    except BackendStopping:
        raise_error(503, "usage_stopped", "backend が停止するので、 相手の答えを待つのをやめました。 もう一度打ってください")
    detail = reply.body.get("detail") if isinstance(reply.body.get("detail"), dict) else {}
    if reply.status is None or (reply.status in GATEWAY_STATUSES and not detail.get("code")):
        record = await peer_health.record_reply(name, peer, reply)
        raise_error(503, error_code(record), unreachable_message(name, record, datetime.now(timezone.utc)), peer=name)
    if reply.status != 200:
        _raise_refusal(name, reply, detail)
    if not all(key in reply.body for key in ANSWER_FIELDS):
        raise_error(502, "agent_message_peer_failed", f"{name} の機械の答えの形が違います", peer=name)
    await peer_health.record_reply(name, peer, reply)
    logger.info("usage cost asked of %s: account=%s since=%s", name, account, since)
    return {**{key: reply.body[key] for key in ANSWER_FIELDS}, SUBSTITUTED: reply.body.get(SUBSTITUTED, {})}


def _raise_refusal(name: str, reply: PeerReply, detail: dict) -> NoReturn:
    """Give the other machine's refusal back as the HTTP error it was."""
    status = reply.status if reply.status is not None and 400 <= reply.status < 600 else 502
    if detail.get("code"):
        raise_error(status, detail["code"], f"{name} の機械: {detail.get('message', '')}", peer=name)
    why = "その機械の client が古く、 この口がありません" if status == 404 else f"理由の無い失敗です (HTTP {reply.status})"
    raise_error(502, "agent_message_peer_failed", f"{name} の機械が答えられません: {why}", peer=name)
