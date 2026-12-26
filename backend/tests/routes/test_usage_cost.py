"""`GET /usage-cost` and the door another machine asks it at (`routes/usage_cost.py`): who may ask, what is refused, and
what comes back from a machine that is asked. No machine is called: the one call to it is replaced."""
from __future__ import annotations

import json
import urllib.error
import urllib.parse
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from starlette.testclient import TestClient

import backend._common.config as config_mod
from backend._generated import http_endpoints as declared
from backend.peers import peer_call, peer_health
from backend.routes import usage_cost

PEER_ADDRESS = "100.64.0.2"
ASKED = {"account": "personal", "since": 1_796_000_000, "until": 1_796_000_100}
ANSWER = {**ASKED, "usd": 12.5, "sessions": 2, "answers": 3, "unpriced_tokens": 0, "usd_by_model": {"model-a": 12.5},
          "shared_with": [], "substituted_models": {}}


@pytest.fixture(autouse=True)
def machine(monkeypatch, tmp_path):
    """Two accounts with empty records, a table of prices, and one other machine that may ask about `personal`."""
    # The default records folder is read too, so it must not be the real one of whoever runs the tests
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    prices = tmp_path / "prices.toml"
    prices.write_text("[models.model-a]\ninput = 1.0\noutput = 1.0\ncache_read = 1.0\n", encoding="utf-8")
    config = {"accounts": {name: {"env": {"CLAUDE_CONFIG_DIR": str(tmp_path / name)}} for name in ("personal", "work")},
              "model_prices": str(prices),
              "agent_message_peers": {"home": {"url": "https://home.test", "address": PEER_ADDRESS,
                                               "accounts": ["personal"]}}}

    def write(**changes) -> None:
        path = tmp_path / "config.json"
        path.write_text(json.dumps({**config, **changes}), encoding="utf-8")
        monkeypatch.setattr(config_mod, "CONFIG_PATH", path)
        config_mod.get_config.cache_clear()
    write()
    return write


def _client(address: str | None = None) -> TestClient:
    app = FastAPI()
    app.include_router(usage_cost.router)
    return TestClient(app, client=(address, 50000)) if address else TestClient(app)


def _code(response) -> tuple[int, str]:
    return response.status_code, response.json()["detail"]["code"]


def _peer_answers(monkeypatch, status: int, body: dict) -> list[str]:
    urls: list[str] = []

    def call(url, payload, timeout):
        urls.append(url)
        return status, body
    monkeypatch.setattr(peer_call, "_call_peer", call)
    return urls


def test_this_machine_counts_up_to_now_in_the_declared_shape():
    response = _client().get(usage_cost.LOCAL_PATH, params={"account": "personal", "since": ASKED["since"]})
    assert response.status_code == 200
    answer = declared.GetUsageCostResponse.model_validate(response.json())
    assert (answer.usd, answer.sessions) == (0.0, 0) and answer.until > ASKED["since"]


def test_the_local_door_is_for_this_machine_alone():
    assert _code(_client(PEER_ADDRESS).get(usage_cost.LOCAL_PATH, params=ASKED)) == (403, "usage_cost_local_only")


@pytest.mark.parametrize("address", ["100.64.0.9", "127.0.0.1"])
def test_the_peer_door_refuses_a_caller_that_is_no_configured_machine(address):
    assert _code(_client(address).get(usage_cost.PEER_PATH, params=ASKED)) == (403, "agent_message_unknown_peer")


def test_the_peer_door_answers_a_configured_machine():
    response = _client(PEER_ADDRESS).get(usage_cost.PEER_PATH, params=ASKED)
    assert response.status_code == 200 and response.json()["account"] == "personal"


def test_the_peer_door_keeps_an_account_the_other_machine_may_not_talk_to():
    response = _client(PEER_ADDRESS).get(usage_cost.PEER_PATH, params={**ASKED, "account": "work"})
    assert _code(response) == (403, "agent_message_peer_not_allowed")


@pytest.mark.parametrize("path, address", [(usage_cost.LOCAL_PATH, None), (usage_cost.PEER_PATH, PEER_ADDRESS)])
def test_an_account_that_is_not_configured_is_unknown(path, address):
    response = _client(address).get(path, params={**ASKED, "account": "nobody"})
    assert _code(response) == (404, "usage_account_unknown")


def test_prices_that_cannot_be_read_are_said_so_and_not_counted_as_nothing(machine, tmp_path):
    machine(model_prices=str(tmp_path / "missing.toml"))
    assert _code(_client().get(usage_cost.LOCAL_PATH, params=ASKED)) == (409, "usage_prices_unset")


def test_a_span_that_ends_before_it_starts_is_refused():
    response = _client().get(usage_cost.LOCAL_PATH, params={**ASKED, "until": ASKED["since"]})
    assert _code(response) == (400, "usage_bad_span")


def test_a_peer_is_asked_at_its_door_and_only_the_sums_are_passed_on(monkeypatch):
    urls = _peer_answers(monkeypatch, 200, {**ANSWER, "titles": ["secret"]})
    response = _client().get(usage_cost.LOCAL_PATH, params={**ASKED, "peer": "home"})
    assert response.status_code == 200 and response.json() == ANSWER
    assert urls == [f"https://home.test{usage_cost.PEER_PATH}?{urllib.parse.urlencode(ASKED)}"]


def test_a_peer_of_a_version_that_sends_no_substitutes_named_none(monkeypatch):
    _peer_answers(monkeypatch, 200, {name: value for name, value in ANSWER.items() if name != "substituted_models"})
    response = _client().get(usage_cost.LOCAL_PATH, params={**ASKED, "peer": "home"})
    assert response.status_code == 200 and response.json() == ANSWER


def test_a_name_that_is_no_peer_is_unknown():
    response = _client().get(usage_cost.LOCAL_PATH, params={**ASKED, "peer": "elsewhere"})
    assert _code(response) == (404, "agent_message_unknown_peer")


@pytest.mark.parametrize("online, code", [(False, "agent_message_peer_offline"), (None, "agent_message_peer_unreachable")])
def test_a_peer_that_cannot_be_reached_is_said_as_for_a_message(monkeypatch, online, code):
    def call(url, payload, timeout):
        raise urllib.error.URLError("no route")
    monkeypatch.setattr(peer_call, "_call_peer", call)
    monkeypatch.setattr(peer_health, "tailnet_peers",
                        SimpleNamespace(peer_status=lambda address: {"online": online, "last_seen": None}))
    assert _code(_client().get(usage_cost.LOCAL_PATH, params={**ASKED, "peer": "home"})) == (503, code)


def test_a_proxy_answering_for_a_backend_that_is_down_is_a_peer_that_cannot_be_reached(monkeypatch):
    _peer_answers(monkeypatch, 502, {})
    response = _client().get(usage_cost.LOCAL_PATH, params={**ASKED, "peer": "home"})
    assert _code(response) == (503, "agent_message_peer_unreachable")


@pytest.mark.parametrize("status, body, expected", [
    (404, {"detail": {"code": "usage_account_unknown", "message": "m"}}, (404, "usage_account_unknown")),
    (409, {"detail": {"code": "usage_prices_unset", "message": "m"}}, (409, "usage_prices_unset")),
    (404, {"detail": "Not Found"}, (502, "agent_message_peer_failed")),
    (200, {"ok": True}, (502, "agent_message_peer_failed")),
])
def test_what_the_peer_refuses_or_cannot_answer_comes_back_as_an_error(monkeypatch, status, body, expected):
    _peer_answers(monkeypatch, status, body)
    assert _code(_client().get(usage_cost.LOCAL_PATH, params={**ASKED, "peer": "home"})) == expected
