"""A book kept on the other machine (`personal peer:home`), written and read by a tab of this machine: the call is carried to the machine that keeps it, which runs its own door with the
tab as the writer (`<machine>:<tab>`), and the answer comes back as it was given. Two machines are played by one process (`two_machines.py`)."""
from __future__ import annotations

from backend.tests.deck.builders import asked_form
from backend.tests.deck.deck_env import deck_env, make_tree  # noqa: F401
from backend.tests.deck.relay.two_machines import machines  # noqa: F401

ASK = {"question": "Which one?", "recommendation": "A", "candidates": ["A", "B"], "due": "2099-12-01", **asked_form(["A", "B"])}


def _error(response) -> tuple[int, str]:
    return response.status_code, response.json()["detail"]["code"]


def _at_home(env, work):
    """Run `work()` as the home machine, and come back."""
    env.machines.use("home")
    try:
        return work()
    finally:
        env.machines.use("company")


def _rows_at_home(env) -> list[dict]:
    return _at_home(env, lambda: env.client.get("/deck/items", params={"tab": "ses_deck", "book": "personal", "state": "all"}).json()["items"])


def _record_at_home(env, item: int) -> list[dict]:
    return _at_home(env, lambda: env.client.get(f"/deck/items/personal/{item}/record", params={"tab": "ses_deck"}).json()["events"])


def test_a_tab_adds_sets_finishes_asks_and_answers_a_row_of_the_book_the_other_machine_keeps(machines):
    ids = make_tree(machines)
    assert not (machines.root / "state" / "personal.sqlite").exists() and (machines.root / "home" / "personal.sqlite").exists()
    assert {row["title"] for row in _rows_at_home(machines)} == {"Goal", "Project", "Task"}
    assert machines.client.get(f"/deck/items/personal/{ids['task']}", params={"tab": "ses_deck"}).json()["item"]["title"] == "Task"

    changed = machines.client.patch(f"/deck/items/personal/{ids['task']}", json={"tab": "ses_deck", "changes": {"title": "Task, renamed"}})
    assert changed.status_code == 200 and changed.json()["item"]["title"] == "Task, renamed"
    asked = machines.client.post(f"/deck/items/personal/{ids['task']}/ask", json={"tab": "ses_deck", **ASK})
    assert asked.status_code == 200 and asked.json()["item"]["state"] == "waiting"
    answered = machines.client.post(f"/deck/items/personal/{ids['task']}/answer", json={"tab": "ses_deck", "answer": "A", "operator_quote": "put it in"})
    assert answered.status_code == 200, answered.text
    done = machines.client.post(f"/deck/items/personal/{ids['task']}/state", json={"tab": "ses_deck", "to": "done", "evidence": "a commit https://example.test/proof"})
    assert done.status_code == 200 and done.json()["item"]["state"] == "done"

    # written at home as the tab of the other machine, and the operator's words kept with the answer
    record = _record_at_home(machines, ids["task"])
    writers = {(event["writer_kind"], event["writer_id"]) for event in record}
    assert ("tab", "company:ses_deck") in writers and not any(writer_id == "ses_deck" for _, writer_id in writers)
    assert any("put it in" in str(event["payload"]) for event in record)
    goal = _record_at_home(machines, ids["goal"])
    assert {(event["writer_kind"], event["writer_id"]) for event in goal} == {("human", "operator@company")}


def test_a_refusal_of_the_door_at_home_comes_back_as_it_was_given(machines):
    ids = make_tree(machines)
    refused = machines.client.post(f"/deck/items/personal/{ids['goal']}/ask", json={"tab": "ses_deck", **ASK})
    assert _error(refused) == (409, "deck_refused") and refused.json()["detail"]["params"]["codes"] == ["ask_under_not_task"]
    missing = machines.client.get("/deck/items/personal/999", params={"tab": "ses_deck"})
    at_home = _at_home(machines, lambda: machines.client.get("/deck/items/personal/999", params={"tab": "ses_deck"}))
    assert (missing.status_code, missing.json()) == (at_home.status_code, at_home.json())


def test_the_operators_words_are_read_here_and_a_quote_that_is_not_in_the_record_is_not_carried(machines):
    ids = make_tree(machines)
    machines.machines.calls.clear()
    refused = machines.client.post(f"/deck/items/personal/{ids['task']}/state", json={"tab": "ses_deck", "to": "cancelled", "reason": "no", "operator_quote": "never said this"})
    assert _error(refused) == (409, "deck_refused") and refused.json()["detail"]["params"]["codes"] == ["operator_quote_not_found"]
    assert machines.machines.calls_to("/agent-messages/deck/relay") == []


def test_the_guard_judges_the_words_of_a_write_for_the_place_of_the_book_before_it_goes(machines):
    ids = make_tree(machines)
    machines.machines.calls.clear()
    machines.guard.answer(write={"refuse_containing": "SECRET", "reason": "outside the boundary"})
    refused = machines.client.post(f"/deck/items/personal/{ids['task']}/log", json={"tab": "ses_deck", "what": "the SECRET is here"})
    assert _error(refused) == (403, "deck_refused")
    assert machines.machines.calls_to("/agent-messages/deck/relay") == []
    asked = [call for call in machines.guard.calls("write") if call["flags"]["--to-place"] == str(machines.root / "state")]
    assert asked and "SECRET" in asked[-1]["text"]
