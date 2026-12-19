"""A text a tab writes into Deck that has no UTF-8 form (a lone surrogate) is refused as 400 `deck_text_unwritable` before the guard is
asked and before anything is kept; the sentence of the row personal#246 (a `§` and brackets) is an ordinary text and is written."""
from __future__ import annotations

import json

from backend.tests.deck.deck_env import deck_env, make_tree  # noqa: F401

SENTENCE = "起動の hook 1 本の分は AP の B が持つ。§ 6.16 の 4 の棚卸しの下書きは AP が 1 か所で書く (全部のタブを起こさない)"
BROKEN = "起動の hook \udcc2\udca7 6.16"


def _send(env, method: str, path: str, body: dict):
    """The request as the command makes it: JSON with the escapes of the characters, so a lone surrogate reaches the backend."""
    return env.client.request(method, path, content=json.dumps(body), headers={"content-type": "application/json"})


def _task(env, parent: int, description: str) -> dict:
    return {"tab": "ses_deck", "book": "personal", "fields": {
        "level": "task", "parent_id": parent, "title": "Task", "assignee": "me", "start_planned": "2099-12-02", "due": "2099-12-20", "done_condition": "it works",
        "description": description, "estimate_head_pct": 1.0, "estimate_children_pct": 1.0, "estimate_hours": 1.0}}


def test_the_sentence_of_the_row_246_is_written_by_a_make_and_by_a_change(deck_env):
    ids = make_tree(deck_env)
    made = _send(deck_env, "POST", "/deck/items", _task(deck_env, ids["project"], SENTENCE))
    assert made.status_code == 200 and made.json()["item"]["description"] == SENTENCE
    changed = _send(deck_env, "PATCH", f"/deck/items/personal/{ids['task']}", {"tab": "ses_deck", "changes": {"description": SENTENCE}})
    assert changed.status_code == 200 and changed.json()["item"]["description"] == SENTENCE


def _row_ids(env) -> list[int]:
    rows = env.client.get("/deck/items", params={"tab": "ses_deck", "book": "personal", "state": "all"}).json()["items"]
    return [row["id"] for row in rows]


def test_a_lone_surrogate_in_a_make_is_a_400_that_says_where_and_keeps_nothing(deck_env):
    ids = make_tree(deck_env)
    before = _row_ids(deck_env)
    asked = len(deck_env.guard.calls("write"))
    refused = _send(deck_env, "POST", "/deck/items", _task(deck_env, ids["project"], BROKEN))
    detail = refused.json()["detail"]
    assert (refused.status_code, detail["code"]) == (400, "deck_text_unwritable")
    assert detail["params"]["position"] > 0 and "\\udcc2" in detail["params"]["around"] and "文字目" in detail["message"]
    assert len(deck_env.guard.calls("write")) == asked
    assert _row_ids(deck_env) == before


def test_a_lone_surrogate_in_a_change_is_a_400_and_the_row_keeps_its_words(deck_env):
    ids = make_tree(deck_env)
    refused = _send(deck_env, "PATCH", f"/deck/items/personal/{ids['task']}", {"tab": "ses_deck", "changes": {"description": BROKEN}})
    assert (refused.status_code, refused.json()["detail"]["code"]) == (400, "deck_text_unwritable")
    rows = deck_env.client.get("/deck/items", params={"tab": "ses_deck", "book": "personal", "state": "all"}).json()["items"]
    assert next(row for row in rows if row["id"] == ids["task"]).get("description") != BROKEN
