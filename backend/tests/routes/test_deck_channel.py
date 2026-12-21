"""The `deck` channel of the unified stream: the picture carries each book's revision and the count of rows that wait for the
operator and nothing of what a row says, a write moves the revision and wakes the screens, and a picture that did not change
is not sent again."""
from __future__ import annotations

import asyncio
import json

from backend.deck.doors import deck_feed, deck_wake
from backend.routes import unified_stream as us
from backend.tests.deck.deck_env import ask_decision, deck_env, make_tree  # noqa: F401


def _ask(env, ids) -> int:
    return ask_decision(env, {"title": "Secret title", "due": "2099-12-01", "recommendation": "yes", "candidates": ["yes", "no"], "done_condition": "decided"},
                        under=ids["task"]).json()["item"]["id"]


def test_the_picture_gives_a_revision_for_each_declared_book_and_how_many_rows_wait_for_the_operator(deck_env) -> None:
    before = asyncio.run(deck_feed.snapshot())
    assert set(before["revisions"]) == {"personal", "company"} and before["your_turn"] == 0
    ids = make_tree(deck_env)
    asked = _ask(deck_env, ids)
    after = asyncio.run(deck_feed.snapshot())
    assert after["your_turn"] == 1 and after["revisions"]["personal"] > before["revisions"]["personal"]
    assert after["revisions"]["company"] == 0
    assert "Secret title" not in json.dumps(after)
    deck_env.screen.post("/deck/operator/answer", json={"book": "personal", "item_id": asked, "text": "yes"})
    assert asyncio.run(deck_feed.snapshot())["your_turn"] == 0


def test_a_write_wakes_the_screens_and_a_wake_with_no_change_sends_nothing(deck_env) -> None:
    ids = make_tree(deck_env)
    deck_env.client.post("/deck/labels/personal", json={"tab": "ses_deck", "name": "x", "note": "the label the write puts on", "on_row": ids["project"]})

    async def run() -> list[dict]:
        conn = us.UnifiedConn(conn_id="deck-c")
        event = deck_wake.subscribe()
        first = json.dumps(await deck_feed.snapshot(), ensure_ascii=False)
        pump = asyncio.create_task(us._deck_pump(conn, event, first))
        event.set()
        await asyncio.sleep(0.2)
        assert conn.queue.empty()
        await asyncio.to_thread(deck_env.client.post, f"/deck/items/personal/{ids['task']}/labels", json={"tab": "ses_deck", "name": "x"})
        frame = await asyncio.wait_for(conn.queue.get(), 3)
        pump.cancel()
        deck_wake.unsubscribe(event)
        return [frame]

    (frame,) = asyncio.run(run())
    assert frame["ch"] == "deck" and frame["data"]["revisions"]["personal"] > 0 and set(frame["data"]) == {"revisions", "your_turn"}
