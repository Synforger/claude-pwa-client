"""Done through the doors with the actuals left out: filled from the cost records by the tab's door and by the operator's, a value
given winning, and a refusal that says why nothing could be counted."""
from __future__ import annotations

import json
import os
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

from backend.deck.doors import actual_fill
from backend.deck.store.scale import RowScales, Scale
from backend.jsonl import head_records, tab_records
from backend.tests.deck.deck_env import deck_env, make_tree  # noqa: F401

T0 = datetime(2026, 12, 13, 9, 0, tzinfo=timezone.utc)
ESTIMATES = {"estimate_head_pct": 1.0, "estimate_children_pct": 1.0, "estimate_hours": 1.0}


def iso(minutes: int) -> str:
    return (T0 + timedelta(minutes=minutes)).isoformat()


def _record(folder, name: str, answers: list[tuple[int, int]]):
    path = folder / f"{name}.jsonl"
    path.write_text("".join(json.dumps({"type": "assistant", "timestamp": iso(minute), "message": {
        "id": f"{name}-{minute}", "model": "model-x", "usage": {"output_tokens": tokens}}}) + "\n" for minute, tokens in answers))
    written = (T0 + timedelta(days=1)).timestamp()
    os.utime(path, (written, written))
    return path


def _counting(deck_env, tmp_path, monkeypatch) -> None:
    (tmp_path / "prices.toml").write_text('[cache_write]\nephemeral_1h = 2.0\n[models.model-x]\ninput = 2.0\noutput = 10.0\ncache_read = 0.1\n')
    monkeypatch.setattr(actual_fill, "_config", SimpleNamespace(MODEL_PRICES_PATH=str(tmp_path / "prices.toml")))
    monkeypatch.setattr(head_records, "history", SimpleNamespace(ended=lambda tab: []))
    monkeypatch.setattr(head_records, "jsonl_watcher", SimpleNamespace(get_jsonl_for=lambda tab: None))
    monkeypatch.setattr(tab_records, "TAB_RECORDS_PATH", tmp_path / "tab_records.jsonl")
    one_dollar = Scale("personal", 1.0)  # one dollar makes 1% of the window, so the records' cost in dollars is the same number in %
    monkeypatch.setattr(actual_fill, "Yardstick", SimpleNamespace(read=lambda: SimpleNamespace(scales_of=lambda holder: RowScales(one_dollar, one_dollar))))
    tab_records.add("ses_deck", _record(tmp_path, "sess-a", [(5, 100_000), (15, 100_000)]))


def _taken_up(deck_env, at: str | None = None) -> int:
    ids = make_tree(deck_env)
    row = deck_env.client.post("/deck/items", json={"tab": "ses_deck", "book": "personal", "fields": {
        "level": "task", "parent_id": ids["project"], "title": "Work", "assignee": "me", "done_condition": "x", "start_planned": "2099-12-01", "due": "2099-12-19", **ESTIMATES}}).json()["item"]["id"]
    started = deck_env.client.post(f"/deck/items/personal/{row}/start", json={"tab": "ses_deck", "session_id": "sess-a", "at": at or iso(0)})
    assert started.status_code == 200
    return row


def test_a_done_with_no_actuals_is_filled_from_the_records_by_the_tabs_door(deck_env, tmp_path, monkeypatch):
    _counting(deck_env, tmp_path, monkeypatch)
    row = _taken_up(deck_env)
    done = deck_env.client.post(f"/deck/items/personal/{row}/state", json={"tab": "ses_deck", "to": "done", "evidence": "commit https://example.test/proof", "at": iso(50)})
    assert done.status_code == 200 and done.json()["item"]["state"] == "done"
    item = done.json()["item"]
    assert (item["actual_head_pct"], item["actual_children_pct"], item["actual_hours"]) == (2.0, 0.0, 0.25)
    record = deck_env.client.get(f"/deck/items/personal/{row}/record", params={"tab": "ses_deck"}).json()
    assert [line["payload"].get("auto") for line in record["events"] if line["kind"] == "actual_changed"] == ["cost_record"] * 3


def test_a_value_given_to_the_done_stays_and_the_others_are_filled(deck_env, tmp_path, monkeypatch):
    _counting(deck_env, tmp_path, monkeypatch)
    row = _taken_up(deck_env)
    assert deck_env.client.post(f"/deck/items/personal/{row}/actual", json={"tab": "ses_deck", "hours": 7.0}).status_code == 200
    done = deck_env.client.post(f"/deck/items/personal/{row}/state", json={"tab": "ses_deck", "to": "done", "evidence": "commit https://example.test/proof", "at": iso(50)})
    item = done.json()["item"]
    assert (item["actual_head_pct"], item["actual_hours"]) == (2.0, 7.0)


def test_the_operators_done_is_filled_the_same_way(deck_env, tmp_path, monkeypatch):
    _counting(deck_env, tmp_path, monkeypatch)
    row = _taken_up(deck_env)
    done = deck_env.screen.post(f"/deck/operator/items/personal/{row}/state", json={"to": "done", "evidence": "seen https://example.test/proof", "at": iso(50)})
    assert done.status_code == 200 and done.json()["item"]["actual_head_pct"] == 2.0


def test_a_refused_done_says_why_the_actuals_could_not_be_counted(deck_env):
    row = _taken_up(deck_env)
    done = deck_env.client.post(f"/deck/items/personal/{row}/state", json={"tab": "ses_deck", "to": "done", "evidence": "commit https://example.test/proof", "at": iso(50)})
    detail = done.json()["detail"]
    assert done.status_code == 400 and detail["code"] == "deck_refused"
    assert detail["params"]["codes"] == ["missing_field:actual_head_pct", "missing_field:actual_children_pct", "missing_field:actual_hours",
                                         "actuals_not_filled:no_price_table"]
    assert "実績を記録から入れられませんでした: cost の単価の表が読めなかった" in detail["message"]
