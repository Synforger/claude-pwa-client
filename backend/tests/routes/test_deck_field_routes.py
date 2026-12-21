"""The doors of Deck for the first words of a request (written once), for the tab told that it was given a row, for `mine` with the
way each row is held, and for a question stood as one only a human answers."""
from __future__ import annotations

from backend.tests.deck.deck_env import CLIENT_TIER_ID, DECK_TIER_ID, add_child_tab, ask_decision, deck_env, make_tree, wait_for  # noqa: F401

SAID = "Make the list by project and tell me when the week view is done."


def _error(response) -> tuple[int, str]:
    return response.status_code, response.json()["detail"]["code"]


def _codes(response) -> list[str]:
    return response.json()["detail"]["params"]["codes"]


def _task(deck_env, ids, **fields):
    return deck_env.client.post("/deck/items", json={"tab": "ses_deck", "book": "personal", "fields": {
        "level": "task", "parent_id": ids["project"], "title": "Another", "assignee": "me", "done_condition": "x", "start_planned": "2099-12-01", "due": "2099-12-19", **fields}})


def test_the_request_is_kept_with_the_row_and_no_door_changes_it_after(deck_env):
    ids = make_tree(deck_env)
    made = _task(deck_env, ids, request_text=SAID)
    assert made.status_code == 200 and made.json()["item"]["request_text"] == SAID
    row = made.json()["item"]["id"]
    assert deck_env.client.get(f"/deck/items/personal/{row}", params={"tab": "ses_deck"}).json()["item"]["request_text"] == SAID
    same = deck_env.client.patch(f"/deck/items/personal/{row}", json={"tab": "ses_deck", "changes": {"request_text": SAID}})
    assert _codes(same) == ["request_text_fixed"]
    refused = deck_env.client.patch(f"/deck/items/personal/{row}", json={"tab": "ses_deck", "changes": {"request_text": "x"}})
    assert _error(refused)[1] == "deck_refused" and _codes(refused) == ["request_text_fixed"]
    assert deck_env.client.get(f"/deck/items/personal/{ids['task']}", params={"tab": "ses_deck"}).json()["item"]["request_text"] is None


def test_the_operator_makes_a_row_with_the_request_and_cannot_change_it_either(deck_env):
    ids = make_tree(deck_env)
    made = deck_env.screen.post("/deck/operator/items", json={"book": "personal", "fields": {
        "level": "task", "start_planned": "2099-12-01", "due": "2099-12-19", "parent_id": ids["project"], "title": "Said", "assignee": DECK_TIER_ID, "done_condition": "x",
        "request_text": SAID}})
    assert made.status_code == 200 and made.json()["item"]["request_text"] == SAID
    mended = deck_env.screen.post("/deck/operator/items", json={"book": "personal", "source": "list:9", "fields": {
        "level": "task", "start_planned": "2099-12-01", "due": "2099-12-19", "parent_id": ids["project"], "title": "From a list", "assignee": DECK_TIER_ID, "done_condition": "x",
        "request_text": SAID}})
    again = deck_env.screen.post("/deck/operator/items", json={"book": "personal", "source": "list:9", "fields": {"request_text": SAID, "title": "Renamed"}})
    assert mended.status_code == 200 and again.status_code == 200 and again.json()["item"]["title"] == "Renamed"
    other = deck_env.screen.post("/deck/operator/items", json={"book": "personal", "source": "list:9", "fields": {"request_text": "other"}})
    assert other.status_code in (400, 409) and _codes(other) == ["request_text_fixed"]


def test_a_tab_is_told_when_a_row_is_made_for_its_tier_or_given_to_it(deck_env):
    ids = make_tree(deck_env)
    made = _task(deck_env, ids, assignee=CLIENT_TIER_ID)
    assert made.status_code == 200
    assert wait_for(lambda: len(deck_env.typed) == 1)
    (tab, text), = deck_env.typed
    assert tab == "ses_client" and 'kind="assigned"' in text and f'item="{made.json()["item"]["id"]}"' in text and "Another" not in text
    given = deck_env.client.patch(f"/deck/items/personal/{ids['task']}", json={"tab": "ses_deck", "changes": {"assignee": CLIENT_TIER_ID}})
    assert given.status_code == 200 and wait_for(lambda: len(deck_env.typed) == 2)
    assert deck_env.typed[1][0] == "ses_client" and f'item="{ids["task"]}"' in deck_env.typed[1][1]


def test_a_tab_is_not_told_of_a_row_it_gave_itself_or_the_operator_or_one_that_stays_as_it_was(deck_env):
    ids = make_tree(deck_env)
    _task(deck_env, ids, assignee="me")
    _task(deck_env, ids, assignee="operator", recommendation="a", candidates=["a", "b"], due="2099-12-01")
    deck_env.client.patch(f"/deck/items/personal/{ids['task']}", json={"tab": "ses_deck", "changes": {"title": "Renamed", "assignee": "me"}})
    assert deck_env.typed == []
    first = _task(deck_env, ids, assignee=CLIENT_TIER_ID)
    assert first.status_code == 200 and wait_for(lambda: len(deck_env.typed) == 1)
    deck_env.client.patch(f"/deck/items/personal/{first.json()['item']['id']}", json={"tab": "ses_deck", "changes": {"title": "Renamed again"}})
    assert len(deck_env.typed) == 1


def test_a_child_tab_that_gives_a_row_to_its_own_parents_tier_tells_nobody(deck_env):
    ids = make_tree(deck_env)
    child = add_child_tab(deck_env)
    made = deck_env.client.post("/deck/items", json={"tab": child, "book": "personal", "fields": {
        "level": "task", "start_planned": "2099-12-01", "due": "2099-12-19", "parent_id": ids["project"], "title": "From the child", "assignee": "me", "done_condition": "x"}})
    assert made.status_code == 200 and deck_env.typed == []


def test_mine_gives_the_rows_assigned_and_the_tasks_under_an_owned_project_and_says_which(deck_env):
    ids = make_tree(deck_env)
    client = _task_as(deck_env, "ses_client", ids, "Client's own", "me")
    mine = deck_env.client.get("/deck/mine", params={"tab": "ses_deck"}).json()["items"]
    held = {row["id"]: row["held_by"] for row in mine}
    standing = {row["id"] for row in mine if row["permanent_key"]}
    assert {item: how for item, how in held.items() if item not in standing} == {ids["task"]: ["assignee", "owner"], client: ["owner"]}
    theirs = deck_env.client.get("/deck/mine", params={"tab": "ses_client"}).json()["items"]
    assert {row["id"]: row["held_by"] for row in theirs if not row["permanent_key"]} == {client: ["assignee"]}


def _task_as(deck_env, tab: str, ids, title: str, assignee: str) -> int:
    return deck_env.client.post("/deck/items", json={"tab": tab, "book": "personal", "fields": {
        "level": "task", "start_planned": "2099-12-01", "due": "2099-12-19", "parent_id": ids["project"], "title": title, "assignee": assignee, "done_condition": "x"}}).json()["item"]["id"]


def test_a_question_stood_as_box3_is_answered_only_by_a_human(deck_env):
    make_tree(deck_env)
    asked = ask_decision(deck_env, {
        "title": "Spend?", "due": "2099-12-01", "recommendation": "no", "candidates": ["yes", "no"], "done_condition": "decided",
        "needs_human": True})
    assert asked.status_code == 200 and asked.json()["item"]["needs_human"] is True
    row = asked.json()["item"]["id"]
    refused = deck_env.client.post(f"/deck/items/personal/{row}/answer", json={"tab": "ses_deck", "answer": "no"})
    assert _error(refused)[1] == "deck_refused" and "human_answer_required" in _codes(refused)
    answered = deck_env.screen.post("/deck/operator/answer", json={"book": "personal", "item_id": row, "recommend": True})
    assert answered.status_code == 200 and answered.json()["item"]["state"] == "done"


def test_a_due_day_the_operator_writes_follows_the_operator_and_one_a_tab_writes_is_an_estimate(deck_env):
    ids = make_tree(deck_env)
    row = _task(deck_env, ids).json()["item"]["id"]
    read = lambda: deck_env.client.get(f"/deck/items/personal/{row}", params={"tab": "ses_deck"}).json()["item"]
    assert (read()["due_kind"], read()["due_follow"]) == ("estimate", None)
    deck_env.screen.patch(f"/deck/operator/items/personal/{row}", json={"changes": {"due": "2099-12-18"}})
    assert read()["due_kind"] == "sure" and read()["due_follow"] == {"kind": "operator", "target": None, "title": None}
    followed = _task(deck_env, ids, due_follows=f"after:{ids['task']}").json()["item"]
    assert deck_env.client.get(f"/deck/items/personal/{followed['id']}", params={"tab": "ses_deck"}).json()["item"]["due_follow"] == {
        "kind": "after", "target": str(ids["task"]), "title": "Task"}


def test_a_tab_is_asked_the_day_a_row_is_looked_at_next_when_it_puts_the_row_to_wait_and_the_operator_is_not(deck_env):
    ids = make_tree(deck_env)
    wait = lambda **body: deck_env.client.post(f"/deck/items/personal/{ids['task']}/state", json={"tab": "ses_deck", "to": "waiting", **body})
    assert _codes(wait()) == ["missing_field:next_check"]
    deck_env.client.patch(f"/deck/items/personal/{ids['task']}", json={"tab": "ses_deck", "changes": {"next_check": "2099-12-10"}})
    waiting = wait().json()["item"]
    assert (waiting["state"], waiting["next_check"]) == ("waiting", "2099-12-10") and waiting["state_at"]
    other = _task(deck_env, ids).json()["item"]["id"]
    assert deck_env.screen.post(f"/deck/operator/items/personal/{other}/state", json={"to": "waiting"}).status_code == 200


def test_the_work_done_on_a_row_with_no_folder_is_kept_in_its_record_and_read_newest_first(deck_env):
    ids = make_tree(deck_env)
    log = lambda what: deck_env.client.post(f"/deck/items/personal/{ids['task']}/log", json={"tab": "ses_deck", "what": what, "next": "go on"})
    first = log("read the code")
    assert first.status_code == 200 and first.json()["work_path"] is None
    log("wrote the test")
    notes = deck_env.client.get(f"/deck/items/personal/{ids['task']}/record", params={"tab": "ses_deck"}).json()["notes"]
    assert [note["what"] for note in notes] == ["wrote the test", "read the code"] and notes[0]["next"] == "go on"
