"""broadcast_push の開き先 (`url`) の試験 (= webpush の送信だけ差し替え、 payload の中身を読む)。

通知を押した時に開く物を payload の `url` に載せる。 載せてよいのは同じ origin の相対 path だけで、
外の住所は載せずに warning を 1 行出す。
"""
from __future__ import annotations

import asyncio
import json
import logging

import pytest

import backend._common.state as state_mod
import backend.push.push as push_mod


def _send(monkeypatch, **kwargs) -> dict:
    """webpush を記録 stub に差し替えて broadcast_push を 1 回流し、 送った payload を dict で返す。"""
    payloads: list[str] = []
    monkeypatch.setattr(push_mod, "_HAS_WEBPUSH", True)
    monkeypatch.setattr(push_mod, "vapid_config", {"private_b64": "test-key"})
    monkeypatch.setattr(push_mod, "subscriptions", [{"endpoint": "a"}])
    monkeypatch.setattr(push_mod, "unread_count", 0)
    monkeypatch.setattr(state_mod, "views_by_conn", {})
    monkeypatch.setattr(push_mod, "webpush", lambda subscription_info, data, **_: payloads.append(data))
    asyncio.run(push_mod.broadcast_push("hello", **kwargs))
    assert len(payloads) == 1
    return json.loads(payloads[0])


def test_url_of_the_same_origin_is_carried_in_the_payload(monkeypatch):
    payload = _send(monkeypatch, url="/?deck=your-turn")
    assert payload["url"] == "/?deck=your-turn"


def test_no_url_leaves_the_payload_without_one(monkeypatch):
    assert "url" not in _send(monkeypatch, session_id="ses_x")


@pytest.mark.parametrize("outside", ["https://evil.example/x", "//evil.example/x", "evil/x", "/\\evil.example", ""])
def test_an_address_outside_is_not_carried_and_warns_once(monkeypatch, caplog, outside):
    with caplog.at_level(logging.WARNING, logger="backend.push.push"):
        payload = _send(monkeypatch, url=outside)
    assert "url" not in payload
    warned = [r for r in caplog.records if r.name == "backend.push.push" and "push url dropped" in r.getMessage()]
    assert len(warned) == (1 if outside else 0)
