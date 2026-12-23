"""The doors that read several books (`mine`, `order`, `review`, `marks`, `outlook`, `items`, `proposals`, and the screen's list and "your turn") put the rows of a book kept on the other
machine with the books kept here; a machine that does not answer leaves its books out and is named in `unreachable_books`, and a write to it is refused as `deck_book_unreachable`."""
from __future__ import annotations

from backend.tests.deck.builders import asked_form
from backend.tests.deck.deck_env import deck_env, make_tree  # noqa: F401
from backend.tests.deck.relay.two_machines import ADDRESSES, machines  # noqa: F401

ASK = {"question": "Which one?", "recommendation": "A", "candidates": ["A", "B"], "due": "2099-12-01", **asked_form(["A", "B"])}
TAB = {"tab": "ses_deck"}


def _error(response) -> tuple[int, str]:
    return response.status_code, response.json()["detail"]["code"]


def _tree_with_a_question(env) -> dict[str, int]:
    ids = make_tree(env)
    assert env.client.post(f"/deck/items/personal/{ids['task']}/ask", json={**TAB, **ASK}).status_code == 200
    return ids


def test_the_doors_that_read_several_books_join_the_books_kept_here_with_the_one_the_other_machine_keeps(machines):
    ids = _tree_with_a_question(machines)
    machines.guard.answer(covers={})
    mine = machines.client.get("/deck/mine", params=TAB).json()
    assert mine["books"] == ["personal"] and ids["task"] in {row["id"] for row in mine["items"]} and mine["unreachable_books"] == []
    both = machines.client.get("/deck/items", params={**TAB, "book": "personal,company", "state": "all"}).json()
    assert both["books"] == ["company", "personal"] and {row["title"] for row in both["items"]} == {"Goal", "Project", "Task"}
    one = machines.client.get("/deck/items", params={**TAB, "state": "all", "parent": ids["project"]}).json()
    assert [row["id"] for row in one["items"]] == [ids["task"]]
    for path in ("order", "review", "marks", "proposals", "outlook", "proposals/missing-summary-count"):
        answer = machines.client.get(f"/deck/{path}", params=TAB)
        assert answer.status_code == 200 and answer.json()["unreachable_books"] == [], path
    assert "personal" in {row["book"] for row in machines.client.get("/deck/order", params=TAB).json()["items"]}
    books = machines.client.get("/deck/books", params=TAB).json()
    assert books["default"] == "personal" and {"name": "personal", "boundary": None} in books["books"]


def test_a_machine_that_does_not_answer_is_named_and_a_write_to_it_is_refused_with_why_and_when_it_was_last_seen(machines):
    machines.guard.answer(covers={})
    machines.machines.down.add("home")
    machines.machines.last_seen[ADDRESSES["home"]] = {"online": False, "last_seen": "2026-12-23T01:00:00Z"}
    refused = machines.client.post("/deck/items", json={**TAB, "fields": {"level": "goal", "title": "x"}})
    assert _error(refused) == (503, "deck_book_unreachable")
    assert refused.json()["detail"]["params"] == {"book": "personal", "machine": "home", "why": "asleep", "last_seen": "2026-12-23T01:00:00Z", "sent": False}
    calls = len(machines.machines.calls)
    left_out = machines.client.get("/deck/items", params={**TAB, "book": "personal,company", "state": "all"})
    assert left_out.status_code == 200 and left_out.json()["books"] == ["company"]
    assert left_out.json()["unreachable_books"] == [{"book": "personal", "machine": "home", "why": "asleep", "last_seen": "2026-12-23T01:00:00Z"}]
    assert len(machines.machines.calls) == calls, "a machine the watch says does not answer is not called"
    assert machines.client.get("/deck/mine", params=TAB).json()["unreachable_books"][0]["book"] == "personal"
    stopped = {"online": True, "last_seen": None}
    machines.machines.last_seen[ADDRESSES["home"]] = stopped
    assert not (machines.root / "state" / "personal.sqlite").exists()


def test_a_machine_whose_version_has_no_door_is_told_as_old(machines):
    machines.machines.old.add("home")
    refused = machines.client.post("/deck/items", json={**TAB, "fields": {"level": "goal", "title": "x"}})
    assert _error(refused) == (409, "deck_peer_version_old")
    read = machines.client.get("/deck/mine", params=TAB).json()
    assert read["unreachable_books"] == [{"book": "personal", "machine": "home", "why": "not_given", "last_seen": None}]


def test_the_screens_list_and_your_turn_show_a_row_of_that_book_once_and_as_one_of_its_own(machines):
    ids = _tree_with_a_question(machines)
    turn = machines.screen.get("/deck/operator/your-turn").json()
    assert "open" in turn, turn
    asked = [entry for entry in turn["open"] if entry["item"]["id"] == ids["task"]]
    assert len(asked) == 1 and "machine" not in asked[0]["item"] and turn["book_kinds"]["personal"] == "personal" and turn["unreachable_books"] == []
    assert machines.machines.calls_to("/agent-messages/deck/your-turn"), "the other machine's own picture is read too, and left out for the book it keeps"
    listed = machines.screen.get("/deck/operator/items").json()
    assert [book["name"] for book in listed["books"]].count("personal") == 1 and all(not block["books"] for block in listed["machines"])
    assert {"name": "personal", "boundary": None} in machines.screen.get("/deck/operator/books").json()["books"]
    assert machines.screen.get("/deck/operator/outlook").status_code == 200

    answered = machines.screen.post("/deck/operator/answer", json={"book": "personal", "item_id": ids["task"], "text": "A"})
    assert answered.status_code == 200 and answered.json()["item"]["state"] != "waiting"
    machines.machines.use("home")
    try:
        record = machines.client.get(f"/deck/items/personal/{ids['task']}/record", params=TAB).json()["events"]
    finally:
        machines.machines.use("company")
    assert ("human", "operator@company") in {(event["writer_kind"], event["writer_id"]) for event in record}


def test_a_book_kept_on_the_other_machine_is_read_and_written_also_where_the_screen_shows_no_other_machine(machines):
    ids = _tree_with_a_question(machines)
    machines.guard.configure(deck_show_other_machines=False)
    turn = machines.screen.get("/deck/operator/your-turn").json()
    assert [entry["item"]["id"] for entry in turn["open"]] == [ids["task"]] and turn["peer_machines"] == [] and turn["unreachable_books"] == []
    assert not machines.machines.calls_to("/agent-messages/deck/your-turn"), "the other machine's own picture is not asked for"
    answered = machines.screen.post("/deck/operator/answer", json={"book": "personal", "item_id": ids["task"], "text": "A"})
    assert answered.status_code == 200 and answered.json()["item"]["state"] != "waiting"


def test_the_screen_names_the_book_it_could_not_read_and_leaves_the_others_be(machines):
    _tree_with_a_question(machines)
    machines.machines.down.add("home")
    turn = machines.screen.get("/deck/operator/your-turn")
    assert turn.status_code == 200 and [down["book"] for down in turn.json()["unreachable_books"]] == ["personal"]
    assert machines.screen.get("/deck/operator/items").json()["unreachable_books"][0]["machine"] == "home"
    refused = machines.screen.post("/deck/operator/answer", json={"book": "personal", "item_id": 1, "text": "A"})
    assert _error(refused) == (503, "deck_book_unreachable")
