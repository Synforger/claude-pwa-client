"""The actuals of a row of the book this machine keeps, taken up by a tab of the other machine: counted by that machine (`POST /agent-messages/deck/actuals`) with its records, its price table and its
yardstick. `company` declares `personal peer:home`, so a tab of the company machine works rows of the home machine's book."""
from __future__ import annotations

import json
import os
import sqlite3
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
from starlette.testclient import TestClient

from backend.deck.doors import actual_fill
from backend.deck.store.scale import RowScales, Scale
from backend.jsonl import head_records, tab_records
from backend.tests.deck.deck_env import deck_env  # noqa: F401
from backend.tests.deck.relay.two_machines import ADDRESSES, machines  # noqa: F401

T0 = datetime(2026, 12, 13, 9, 0, tzinfo=timezone.utc)
PRICES = '[cache_write]\nephemeral_1h = 2.0\n[models.model-x]\ninput = 2.0\noutput = 10.0\ncache_read = 0.1\n'
DOLLAR = 100_000  # output tokens that cost 1 dollar at model-x
ESTIMATES = {"estimate_head_pct": 1.0, "estimate_children_pct": 1.0, "estimate_hours": 1.0}
ACTUALS_PATH = "/agent-messages/deck/actuals"
EVIDENCE = "a commit https://example.test/proof"


def iso(minutes: int) -> str:
    return (T0 + timedelta(minutes=minutes)).isoformat()


@pytest.fixture
def counting(machines, tmp_path, monkeypatch):
    """Each machine has its own conversation records and its own yardstick (1 dollar is 1% at home, 2 dollars are 1% at the company), both with the same prices."""
    (tmp_path / "prices.toml").write_text(PRICES)
    monkeypatch.setattr(actual_fill, "_config", SimpleNamespace(MODEL_PRICES_PATH=str(tmp_path / "prices.toml"),
                                                                MACHINE_NAME="home"))
    monkeypatch.setattr(head_records, "history", SimpleNamespace(ended=lambda tab: []))
    monkeypatch.setattr(head_records, "jsonl_watcher", SimpleNamespace(get_jsonl_for=lambda tab: None))
    records = {name: tmp_path / f"records-{name}" for name in ("company", "home")}
    for folder in records.values():
        folder.mkdir()
    dollars_per_pct = {"company": 2.0, "home": 1.0}

    class PerMachine:
        @staticmethod
        def read():
            scale = Scale("personal", dollars_per_pct[machines.machines.now])
            return SimpleNamespace(scales_of=lambda holder: RowScales(scale, scale))

    monkeypatch.setattr(actual_fill, "Yardstick", PerMachine)
    original_use = machines.machines.use

    def use(name: str) -> None:
        original_use(name)
        monkeypatch.setattr(tab_records, "TAB_RECORDS_PATH", records[name] / "tab_records.jsonl")
        actual_fill._config.MACHINE_NAME = name

    machines.machines.use = use
    use("company")

    def write(machine: str, name: str, answers: list[tuple[int, int]], *, tab: str, parent: str = "", first: int | None = None) -> None:
        lines = [] if first is None else [{"type": "user", "timestamp": iso(first), "message": {"role": "user"}}]
        lines += [{"type": "assistant", "timestamp": iso(minute), "message": {"id": f"{name}-{minute}", "model": "model-x",
                                                                              "usage": {"output_tokens": tokens}}}
                  for minute, tokens in answers]
        path = records[machine] / f"{name}.jsonl"
        path.write_text("".join(json.dumps(line) + "\n" for line in lines))
        written = (T0 + timedelta(days=1)).timestamp()
        os.utime(path, (written, written))
        with (records[machine] / "tab_records.jsonl").open("a") as handle:
            handle.write(json.dumps({"tab": tab, "path": str(path), "parent": parent}) + "\n")

    machines.write = write
    return machines


def _taken_up(env, *, at: int = 0) -> int:
    """A task of the home machine's book taken up by the company's tab `ses_deck` at minute `at`."""
    goal = env.screen.post("/deck/operator/items", json={"book": "personal", "fields": {
        "level": "goal", "title": "Goal", "deadline": "2099-12-31", "deadline_with": "the operator", "due": "2099-12-28", "done_condition": "shipped"}}).json()["item"]["id"]
    project = env.client.post("/deck/items", json={"tab": "ses_deck", "book": "personal", "operator_said": True, "fields": {
        "level": "project", "for_whom": "the team", "origin": "https://example.test/talk", "parent_id": goal, "title": "Project", "owner": "me", "deliverable": "a repo",
        "done_condition": "merged", "purpose": "to ship", "start_planned": "2099-12-01", "due": "2099-12-25"}}).json()["item"]["id"]
    row = env.client.post("/deck/items", json={"tab": "ses_deck", "book": "personal", "fields": {
        "level": "task", "parent_id": project, "title": "Work", "assignee": "me", "done_condition": "x", "start_planned": "2099-12-01", "due": "2099-12-19",
        **ESTIMATES}}).json()["item"]["id"]
    started = env.client.post(f"/deck/items/personal/{row}/start", json={"tab": "ses_deck", "session_id": "sess-a", "at": iso(at)})
    assert started.status_code == 200, started.text
    return row


def _done(env, row: int, minute: int = 50, **body):
    return env.client.post(f"/deck/items/personal/{row}/state", json={"tab": "ses_deck", "to": "done", "evidence": EVIDENCE, "at": iso(minute), **body})


def _actuals(response) -> tuple:
    item = response.json()["item"]
    return item["actual_head_pct"], item["actual_children_pct"], item["actual_hours"]


def test_a_row_taken_up_by_a_tab_of_the_other_machine_is_counted_there_with_that_machines_yardstick(counting):
    counting.write("company", "head", [(5, 2 * DOLLAR), (15, 2 * DOLLAR)], tab="ses_deck")
    counting.write("company", "child", [(12, DOLLAR)], tab="ses_child", parent="ses_deck", first=10)
    row = _taken_up(counting)
    done = _done(counting, row)
    assert done.status_code == 200, done.text
    assert _actuals(done) == (2.0, 0.5, 0.25)
    assert [call for call in counting.machines.calls_to(ACTUALS_PATH)] == [("home", "POST", ACTUALS_PATH)]


def test_a_machine_that_does_not_answer_refuses_the_done_and_names_it(counting):
    row = _taken_up(counting)
    counting.machines.use("home")
    counting.machines.down.add("company")
    refused = counting.screen.post(f"/deck/operator/items/personal/{row}/state", json={"to": "done", "evidence": EVIDENCE, "at": iso(50)})
    assert refused.status_code == 400, refused.text
    assert refused.json()["detail"]["params"]["codes"][-1] == "actuals_not_filled:machine_unreachable:company"
    assert "company" in refused.json()["detail"]["message"]


def test_a_tab_whose_head_record_is_not_found_gets_no_zero_for_its_children(counting):
    row = _taken_up(counting)
    refused = _done(counting, row)
    codes = refused.json()["detail"]["params"]["codes"]
    assert [code for code in codes if code.startswith("missing_field:")] == [
        "missing_field:actual_head_pct", "missing_field:actual_children_pct", "missing_field:actual_hours"]
    assert "actuals_not_filled:no_record" in codes


def test_stretches_on_two_machines_add_their_percents_and_hours(counting):
    counting.write("company", "head-c", [(6, 2 * DOLLAR)], tab="ses_deck")
    counting.write("home", "head-h", [(36, 3 * DOLLAR)], tab="ses_deck")
    row = _taken_up(counting)
    counting.machines.use("home")
    taken_over = counting.client.post(f"/deck/items/personal/{row}/start", json={"tab": "ses_deck", "session_id": "sess-b", "at": iso(30)})
    assert taken_over.status_code == 200, taken_over.text
    counting.machines.use("company")
    done = _done(counting, row)
    assert done.status_code == 200, done.text
    assert _actuals(done) == (4.0, 0.0, pytest.approx(12 / 60, abs=1e-4))


def test_a_tab_written_with_this_machines_own_name_is_counted_here(counting):
    counting.write("home", "head", [(5, DOLLAR)], tab="ses_deck")
    row = _taken_up(counting)
    counting.machines.use("home")
    # a line of a book that was merged in names this machine's own tab with this machine's name
    with sqlite3.connect(counting.root / "home" / "personal.sqlite") as connection:
        connection.execute("DROP TRIGGER events_never_changed")
        connection.execute("UPDATE events SET writer_id = 'home:ses_deck' WHERE kind = 'started' AND item_id = ?", (row,))
    done = counting.screen.post(f"/deck/operator/items/personal/{row}/state", json={"to": "done", "evidence": EVIDENCE, "at": iso(50)})
    assert done.status_code == 200, done.text
    assert done.json()["item"]["actual_head_pct"] == 1.0
    assert counting.machines.calls_to(ACTUALS_PATH) == []


def test_the_door_that_counts_answers_the_configured_machine_only_and_returns_no_record(counting):
    counting.write("company", "head", [(5, DOLLAR)], tab="ses_deck")
    asked = {"holder": None, "spans": [{"tab": "ses_deck", "start": iso(0), "end": iso(50)}]}
    stranger = TestClient(counting.client.app, client=("198.51.100.1", 50000)).post(ACTUALS_PATH, json=asked)
    assert stranger.status_code == 403
    answer = TestClient(counting.client.app, client=(ADDRESSES["home"], 50000)).post(ACTUALS_PATH, json=asked)
    assert answer.status_code == 200, answer.text
    assert answer.json()["values"]["actual_head_pct"] == 0.5
    assert "records-company" not in answer.text and "head.jsonl" not in answer.text
    broken = TestClient(counting.client.app, client=(ADDRESSES["home"], 50000)).post(ACTUALS_PATH, json={"spans": "all"})
    assert (broken.status_code, broken.json()["detail"]["code"]) == (400, "deck_peer_bad_actuals")
