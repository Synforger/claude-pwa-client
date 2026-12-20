"""The door of the look at the requests made for the operator, over the declared books: a request whose check holds is closed and the tab that made it is told with the proof, a request open the
day after its due is asked about once and the card of "your turn" says the maker is checking, the maker's tier is told when the tab is gone, and the look at the machine is replaced by a function."""
from __future__ import annotations

import asyncio
import sqlite3

from backend.deck.doors import check_door, notice_sender
from backend.deck.rules.done_check_rules import DoneCheck, Verdict
from backend.tests.deck.deck_env import deck_env, make_tree, wait_for  # noqa: F401


def _request(deck_env, ids: dict, **fields) -> int:
    body = {"level": "subtask", "parent_id": ids["task"], "title": "Stop the VM", "assignee": "operator", "due": "2099-12-10", "recommendation": "stop it",
            "candidates": ["stop it", "keep it"], "done_condition": "the VM is stopped", **fields}
    made = deck_env.client.post("/deck/items", json={"tab": "ses_deck", "book": "personal", "fields": body})
    assert made.status_code == 200, made.text
    return made.json()["item"]["id"]


def _made_late(deck_env, row: int) -> None:
    """Move the due day of a row to a day long past, as a request that was not closed in time holds it (a write of a past day under a parent that is not yet started is refused)."""
    with sqlite3.connect(deck_env.root / "state" / "personal.sqlite") as connection:
        connection.execute("UPDATE items SET due = '2020-01-01' WHERE id = ?", (row,))


def _look(look) -> int:
    async def run() -> int:
        seen = await check_door.look_in_books(look)
        await asyncio.gather(*list(notice_sender._tasks))
        return seen

    return asyncio.run(run())


def _row(deck_env, row: int) -> dict:
    books = deck_env.screen.get("/deck/operator/items").json()["books"]
    return next(item for book in books if book["name"] == "personal" for item in book["items"] if item["id"] == row)


def _told(deck_env, kind: str) -> list[tuple[str, str]]:
    return [(tab, text) for tab, text in deck_env.typed if f'kind="{kind}"' in text]


def met(check: DoneCheck) -> Verdict:
    return Verdict(True, "stopped")


def not_met(check: DoneCheck) -> Verdict:
    return Verdict(False, "started")


def test_a_request_whose_check_holds_is_closed_and_the_tab_that_made_it_is_told_with_the_proof(deck_env):
    ids = make_tree(deck_env)
    row = _request(deck_env, ids, done_check="vm_stopped Windows11")
    assert _look(met) == 1
    closed = _row(deck_env, row)
    assert closed["state"] == "done" and closed["done_evidence"].startswith("機械の確かめ `vm_stopped Windows11`")
    ((tab, text),) = _told(deck_env, "checked")
    assert tab == "ses_deck" and f'item="{row}"' in text and closed["done_evidence"] in text
    assert _look(met) == 0 and len(_told(deck_env, "checked")) == 1


def test_a_request_whose_check_does_not_hold_stays_open_and_nobody_is_told(deck_env):
    ids = make_tree(deck_env)
    row = _request(deck_env, ids, done_check="vm_stopped Windows11")
    assert _look(not_met) == 0
    assert _row(deck_env, row)["state"] == "todo" and _told(deck_env, "checked") == []


def test_when_the_tab_that_made_the_request_is_gone_the_tab_of_its_tier_is_told(deck_env):
    ids = make_tree(deck_env)
    row = _request(deck_env, ids, done_check="port_closed 8443")
    with sqlite3.connect(deck_env.root / "state" / "personal.sqlite") as connection:
        connection.execute("UPDATE items SET counterpart_tab = 'ses_gone' WHERE id = ?", (row,))
    assert _look(met) == 1
    assert [tab for tab, _ in _told(deck_env, "checked")] == ["ses_deck"] and _row(deck_env, row)["state"] == "done"


def test_a_request_open_past_its_due_is_asked_about_once_and_the_card_says_the_maker_is_checking(deck_env):
    ids = make_tree(deck_env)
    row = _request(deck_env, ids, done_check="vm_stopped Windows11")
    other = _request(deck_env, ids, title="Not late")
    _made_late(deck_env, row)
    assert _look(not_met) == 1
    ((tab, text),) = _told(deck_env, "recheck")
    assert tab == "ses_deck" and f'item="{row}"' in text and "2020-01-01" in text
    assert _look(not_met) == 0 and len(_told(deck_env, "recheck")) == 1
    shown = {entry["item"]["id"]: entry["recheck"] for entry in deck_env.screen.get("/deck/operator/your-turn").json()["open"]}
    assert shown == {row: True, other: False}


def test_the_card_stops_saying_so_when_the_maker_moves_the_due_day_and_a_request_the_operator_made_is_not_asked_about(deck_env):
    ids = make_tree(deck_env)
    row = _request(deck_env, ids)
    _made_late(deck_env, row)
    mine = deck_env.screen.post("/deck/operator/items", json={"book": "personal", "fields": {
        "level": "subtask", "parent_id": ids["task"], "title": "Mine", "assignee": "operator", "due": "2099-12-10", "recommendation": "a",
        "candidates": ["a", "b"], "done_condition": "decided"}}).json()["item"]["id"]
    _made_late(deck_env, mine)
    assert _look(not_met) == 1 and len(_told(deck_env, "recheck")) == 1
    moved = deck_env.client.patch(f"/deck/items/personal/{row}", json={"tab": "ses_deck", "changes": {"due": "2099-12-11"}})
    assert moved.status_code == 200, moved.text
    shown = {entry["item"]["id"]: entry["recheck"] for entry in deck_env.screen.get("/deck/operator/your-turn").json()["open"]}
    assert shown[row] is False and shown[mine] is False


def test_a_check_written_through_the_door_is_judged_and_kept_on_the_row(deck_env):
    ids = make_tree(deck_env)
    row = _request(deck_env, ids)
    refused = deck_env.client.patch(f"/deck/items/personal/{row}", json={"tab": "ses_deck", "changes": {"done_check": "rm -rf /"}})
    assert refused.status_code >= 400 and "invalid_check:unknown_kind" in refused.text
    kept = deck_env.client.patch(f"/deck/items/personal/{row}", json={"tab": "ses_deck", "changes": {"done_check": "port_closed 8443"}})
    assert kept.status_code == 200 and _row(deck_env, row)["done_check"] == "port_closed 8443"


def test_a_request_the_operator_made_with_no_tab_to_tell_is_closed_and_nobody_is_told(deck_env):
    ids = make_tree(deck_env)
    made = deck_env.screen.post("/deck/operator/items", json={"book": "personal", "fields": {
        "level": "subtask", "parent_id": ids["task"], "title": "Mine", "assignee": "operator", "due": "2099-12-10", "recommendation": "a",
        "candidates": ["a", "b"], "done_condition": "decided", "done_check": "port_closed 8443"}})
    assert made.status_code == 200, made.text
    row = made.json()["item"]["id"]
    assert _look(met) == 1
    assert _row(deck_env, row)["state"] == "done" and _told(deck_env, "checked") == []
