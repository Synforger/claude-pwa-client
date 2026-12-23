"""The doors of Deck for the tabs: who may call, which books a tab sees, that the writer of a row is made from the tab and
its tier, the guard's judgement of what a tab writes, the writes only a human may make, the notices kept and sent again."""
from __future__ import annotations

import asyncio

import pytest
from fastapi import HTTPException

from backend.deck.doors import notice_sender, open_books
from backend.deck.rules.judged_text import ASK_DONE_CONDITION
from backend.deck.service import calendar_service
from backend.deck.store.book_declarations import read_declarations
from backend.tests.deck.builders import ESTIMATES
from backend.tests.deck.deck_env import (CHILD_AGENT, CLIENT_TIER_ID, DECK_TIER_ID, add_child_tab, ask_decision, deck_env,  # noqa: F401
                                         make_tree, wait_for)


def _error(response) -> tuple[int, str]:
    return response.status_code, response.json()["detail"]["code"]


def _codes(response) -> list[str]:
    return response.json()["detail"]["params"]["codes"]


def test_a_tab_reads_the_books_its_tier_may_read_and_uses_the_book_of_its_own_boundary(deck_env):
    client = deck_env.client
    own = client.get("/deck/books", params={"tab": "ses_deck"}).json()
    assert own["default"] == "personal" and [book["name"] for book in own["books"]] == ["personal"]
    company = client.get("/deck/books", params={"tab": "ses_company"}).json()
    assert company["default"] == "company" and [book["name"] for book in company["books"]] == ["company", "personal"] or \
        [book["name"] for book in company["books"]] == ["personal", "company"]
    deck_env.guard.answer(covers={})
    allowed = client.get("/deck/books", params={"tab": "ses_deck"}).json()
    assert allowed["default"] == "personal" and {book["name"] for book in allowed["books"]} == {"personal", "company"}


def test_a_book_the_guard_does_not_let_a_tab_read_is_answered_as_one_that_is_not_declared(deck_env):
    refused = deck_env.client.get("/deck/items", params={"tab": "ses_deck", "book": "company"})
    nowhere = deck_env.client.get("/deck/items", params={"tab": "ses_deck", "book": "nowhere"})
    assert _error(refused) == _error(nowhere) == (404, "deck_unknown_book")
    assert refused.json()["detail"]["message"].split(":")[0] == nowhere.json()["detail"]["message"].split(":")[0]
    assert deck_env.client.get("/deck/items", params={"tab": "ses_deck", "book": "personal,company"}).status_code == 404
    assert deck_env.client.get("/deck/items", params={"tab": "ses_deck", "book": "personal"}).status_code == 200
    several = deck_env.client.post("/deck/items", json={"tab": "ses_deck", "book": "personal,company", "fields": {
        "level": "goal", "title": "x", "state": "provisional"}})
    assert _error(several) == (404, "deck_unknown_book")


def test_the_book_of_a_tabs_own_boundary_is_read_without_asking_the_guard(deck_env):
    deck_env.client.get("/deck/items", params={"tab": "ses_company"})
    assert deck_env.guard.calls("covers") == []


def test_the_doors_of_the_tabs_answer_this_machine_and_the_operators_doors_not_the_open_internet(deck_env):
    assert _error(deck_env.screen.get("/deck/books", params={"tab": "ses_deck"})) == (403, "deck_local_only")
    assert _error(deck_env.public.get("/deck/operator/books")) == (403, "deck_local_only")
    assert deck_env.screen.get("/deck/operator/books").status_code == 200
    assert _error(deck_env.client.get("/deck/books", params={"tab": "nobody"})) == (400, "deck_unknown_tab")


def test_the_first_call_of_a_tab_makes_no_standing_row_and_a_task_is_refused_without_a_project(deck_env):
    first = deck_env.client.get("/deck/mine", params={"tab": "ses_deck"}).json()
    assert first["items"] == [] and first["tier"] == DECK_TIER_ID
    assert deck_env.client.get("/deck/items", params={"tab": "ses_deck", "state": "all"}).json()["items"] == []
    fields = {"level": "task", "title": "A task that no project holds", "assignee": "me", "done_condition": "it is done",
              "start_planned": "2099-12-01", "due": "2099-12-20"}
    alone = deck_env.client.post("/deck/items", json={"tab": "ses_deck", "book": "personal", "fields": fields})
    assert _error(alone) == (400, "deck_refused") and _codes(alone) == ["missing_field:parent"]
    assert "本物のプロジェクトを探して" in alone.json()["detail"]["message"]
    ids = make_tree(deck_env)
    under_task = deck_env.client.post("/deck/items", json={"tab": "ses_deck", "book": "personal", "fields": {**fields, "parent_id": ids["task"]}})
    assert _error(under_task) == (400, "deck_refused") and _codes(under_task) == ["parent_must_be:project_or_goal_or_milestone"]
    assert "テーマを探して" in under_task.json()["detail"]["message"]
    assert deck_env.client.get("/deck/items", params={"tab": "ses_deck", "level": "task"}).json()["items"][0]["title"] == "Task"


def test_the_door_that_put_a_decision_under_a_standing_task_is_gone(deck_env):
    asked = deck_env.client.post("/deck/decisions", json={"tab": "ses_deck", "book": "personal", "fields": {"title": "Spend?"}})
    assert asked.status_code in (404, 405)


def test_a_row_is_written_under_the_tab_and_its_tier_which_decide_who_may_close_it(deck_env):
    ids = make_tree(deck_env)
    record = deck_env.client.get(f"/deck/items/personal/{ids['task']}/record", params={"tab": "ses_deck"}).json()["events"]
    assert (record[0]["writer_kind"], record[0]["writer_id"], record[0]["kind"]) == ("tab", "ses_deck", "created")
    path = f"/deck/items/personal/{ids['task']}/state"
    other = deck_env.client.post(path, json={"tab": "ses_client", "to": "done", "evidence": "a commit https://example.test/proof"})
    assert _error(other) == (403, "deck_refused") and "not_the_closer:task" in _codes(other)
    without_proof = deck_env.client.post(path, json={"tab": "ses_deck", "to": "done"})
    assert without_proof.status_code == 400
    done = deck_env.client.post(path, json={"tab": "ses_deck", "to": "done", "evidence": "a commit https://example.test/proof"})
    assert done.status_code == 200 and done.json()["item"]["state"] == "done" and done.json()["item"]["done_evidence"] == "a commit https://example.test/proof"


def test_a_tab_names_a_party_as_me_a_tab_or_a_person_and_the_tab_that_asks_holds_the_question(deck_env):
    ids = make_tree(deck_env)
    made = ask_decision(deck_env, {"title": "Ask", "due": "2099-12-01", "recommendation": "yes", "candidates": ["yes", "no"], "done_condition": "decided"},
                        under=ids["task"]).json()["item"]
    assert made["assignee"] == "operator" and made["counterpart_tab"] == "ses_deck"
    handed = deck_env.client.post("/deck/items", json={"tab": "ses_deck", "book": "personal", "fields": {
        "level": "subtask", "start_planned": "2099-12-01", "due": "2099-12-19", "parent_id": ids["task"], "title": "Hand", "assignee": "client", "done_condition": "one line"}}).json()["item"]
    assert handed["assignee"] == CLIENT_TIER_ID


def test_a_tier_written_without_its_agent_gets_the_agent_of_the_tab_that_writes_it(deck_env):
    ids = make_tree(deck_env)
    made = deck_env.client.post("/deck/items", json={"tab": "ses_deck", "book": "personal", "fields": {
        "level": "task", "start_planned": "2099-12-01", "due": "2099-12-19", "parent_id": ids["project"], "title": "By its path", "assignee": "tiers/AP/tiers/Client",
        "done_condition": "x"}}).json()["item"]
    assert made["assignee"] == CLIENT_TIER_ID
    own = deck_env.client.post("/deck/items", json={"tab": "ses_deck", "book": "personal", "fields": {
        "level": "task", "start_planned": "2099-12-01", "due": "2099-12-19", "parent_id": ids["project"], "title": "By the folder", "assignee": "normal", "done_condition": "x"}}).json()["item"]
    assert own["assignee"] == "agent_a:normal"
    mended = deck_env.client.patch(f"/deck/items/personal/{made['id']}", json={"tab": "ses_deck", "changes": {
        "assignee": "tiers/AP/tiers/Deck"}})
    assert mended.json()["item"]["assignee"] == DECK_TIER_ID
    listed = deck_env.client.get("/deck/items", params={"tab": "ses_deck", "assignee": "tiers/AP/tiers/Deck"})
    assert made["id"] in [row["id"] for row in listed.json()["items"]]


def test_a_name_no_tab_answers_to_is_refused_for_an_assignee_an_owner_and_a_counterpart_tab_and_nothing_is_written(deck_env):
    ids = make_tree(deck_env)
    before = deck_env.client.get("/deck/items", params={"tab": "ses_deck", "state": "all"}).json()["items"]
    for field, level, parent in (("assignee", "task", ids["project"]), ("owner", "project", ids["goal"])):
        refused = deck_env.client.post("/deck/items", json={"tab": "ses_deck", "book": "personal", "fields": {
            "level": level, "parent_id": parent, "title": "Nobody", field: "somebody", "done_condition": "x"}})
        assert _error(refused) == (400, "deck_refused") and _codes(refused) == [f"unknown_assignee:{field}"]
    asked = deck_env.client.post("/deck/items", json={"tab": "ses_deck", "book": "personal", "fields": {
        "level": "subtask", "parent_id": ids["task"], "title": "Ask", "assignee": "operator", "counterpart_tab": "ses_gone",
        "due": "2099-12-01", "done_condition": "decided"}})
    assert _codes(asked) == ["unknown_assignee:counterpart_tab"]
    mended = deck_env.client.patch(f"/deck/items/personal/{ids['task']}", json={"tab": "ses_deck", "changes": {"assignee": "somebody"}})
    assert _codes(mended) == ["unknown_assignee:assignee"]
    assert deck_env.client.get("/deck/items", params={"tab": "ses_deck", "state": "all"}).json()["items"] == before
    assert deck_env.client.get("/deck/items", params={"tab": "ses_deck", "assignee": "somebody"}).json()["items"] == []


def test_a_task_under_a_row_with_a_deadline_needs_a_due_day_that_is_not_after_it(deck_env):
    ids = make_tree(deck_env)
    deck_env.screen.patch(f"/deck/operator/items/personal/{ids['project']}", json={"changes": {
        "start_planned": "2026-12-01", "deadline": "2026-12-20", "deadline_with": "the client", "due": "2026-12-19"}})
    fields = {"level": "task", "parent_id": ids["project"], "title": "Dated", "assignee": "me", "done_condition": "x",
              "start_planned": "2026-12-05"}
    without = deck_env.client.post("/deck/items", json={"tab": "ses_deck", "book": "personal", "fields": fields})
    assert _error(without) == (400, "deck_refused") and _codes(without) == ["missing_field:due"]
    late = deck_env.client.post("/deck/items", json={"tab": "ses_deck", "book": "personal", "fields": {**fields, "due": "2026-12-21"}})
    assert _codes(late) == ["due_after_parent_deadline"]
    fine = deck_env.client.post("/deck/items", json={"tab": "ses_deck", "book": "personal", "fields": {**fields, "due": "2026-12-20"}})
    assert fine.status_code == 200
    moved = deck_env.client.patch(f"/deck/items/personal/{fine.json()['item']['id']}", json={"tab": "ses_deck", "changes": {"due": "2026-12-22"}})
    assert _codes(moved) == ["due_after_parent_deadline"]


def test_a_write_the_operator_has_to_agree_to_is_refused_with_the_way_out_and_goes_through_on_their_words(deck_env):
    ids = make_tree(deck_env)
    goal_fields = {"level": "goal", "title": "Second goal", "owner": "me", "due": "2099-12-30", "done_condition": "y"}
    made = deck_env.client.post("/deck/items", json={"tab": "ses_deck", "book": "personal", "fields": goal_fields})
    assert _error(made) == (403, "deck_refused") and _codes(made) == ["needs_approval:make_goal"]
    message = made.json()["detail"]["message"]
    assert "--operator-said" in message and "--operator-quote" in message and "--proposal" in message
    project_fields = {"level": "project", "for_whom": "the team", "origin": "https://example.test/talk", "parent_id": ids["goal"], "title": "Second", "owner": "me", "deliverable": "x", "done_condition": "y", "purpose": "z", "start_planned": "2099-12-01", "due": "2099-12-25"}
    project_refused = deck_env.client.post("/deck/items", json={"tab": "ses_deck", "book": "personal", "fields": project_fields})
    assert _error(project_refused) == (403, "deck_refused") and _codes(project_refused) == ["needs_approval:make_project"]
    assert deck_env.client.post("/deck/items", json={"tab": "ses_deck", "book": "personal", "operator_said": True, "fields": project_fields}).status_code == 200
    said = deck_env.client.post("/deck/items", json={"tab": "ses_deck", "book": "personal", "operator_said": True, "fields": goal_fields})
    assert said.status_code == 200
    renamed = deck_env.client.patch(f"/deck/items/personal/{ids['goal']}", json={"tab": "ses_deck", "changes": {"title": "Other"}})
    assert _error(renamed) == (403, "deck_refused") and _codes(renamed) == ["needs_approval:title"]
    assert deck_env.client.patch(f"/deck/items/personal/{ids['goal']}", json={
        "tab": "ses_deck", "operator_said": True, "changes": {"title": "Other"}}).status_code == 200
    state = f"/deck/items/personal/{ids['project']}/state"
    dropped = deck_env.client.post(state, json={"tab": "ses_deck", "to": "cancelled", "reason": "not needed"})
    assert _error(dropped) == (403, "deck_refused") and _codes(dropped) == ["needs_approval:cancel"]
    goals = deck_env.client.get("/deck/items", params={"tab": "ses_deck", "level": "goal", "state": "all"}).json()["items"]
    order = {"tab": "ses_deck", "parent_id": None, "ids": [goal["id"] for goal in sorted(goals, key=lambda goal: goal["position"], reverse=True)]}
    ordered = deck_env.client.post("/deck/items/personal/reorder", json=order)
    assert _error(ordered) == (403, "deck_refused") and _codes(ordered) == ["needs_approval:reorder"]
    assert deck_env.client.post("/deck/items/personal/reorder", json={**order, "operator_said": True}).status_code == 200
    below = deck_env.client.post(f"/deck/items/personal/{ids['task']}/state", json={"tab": "ses_deck", "to": "cancelled", "reason": "not needed", "operator_said": True})
    assert below.status_code == 200, below.text
    assert deck_env.client.post(state, json={"tab": "ses_deck", "to": "cancelled", "reason": "not needed", "operator_said": True}).status_code == 200


def test_a_change_says_whether_the_tab_that_wrote_it_is_alive(deck_env):
    ids = make_tree(deck_env)
    child = add_child_tab(deck_env)
    assert deck_env.client.patch(f"/deck/items/personal/{ids['task']}", json={"tab": child, "changes": {"title": "By the child"}}).status_code == 200
    assert deck_env.client.patch(f"/deck/items/personal/{ids['project']}", json={"tab": "ses_deck", "changes": {"deliverable": "x"}}).status_code == 200
    alive = {change["writer_id"]: change["writer_alive"] for change in deck_env.screen.get("/deck/operator/changes").json()["changes"]}
    assert alive == {child: True, "ses_deck": True}
    del deck_env.tabs[child]
    alive = {change["writer_id"]: change["writer_alive"] for change in deck_env.screen.get("/deck/operator/changes").json()["changes"]}
    assert alive == {child: False, "ses_deck": True}


def test_what_a_tab_does_on_its_own_goes_in_and_the_operator_sees_it_once(deck_env):
    ids = make_tree(deck_env)
    assert deck_env.screen.get("/deck/operator/changes").json() == {"ok": True, "changes": []}
    renamed = deck_env.client.patch(f"/deck/items/personal/{ids['task']}", json={"tab": "ses_deck", "changes": {"title": "Other"}})
    assert renamed.status_code == 200 and renamed.json()["item"]["title"] == "Other"
    delivered = deck_env.client.patch(f"/deck/items/personal/{ids['project']}", json={"tab": "ses_deck", "changes": {"deliverable": "x"}})
    assert delivered.status_code == 200
    changes = deck_env.screen.get("/deck/operator/changes").json()["changes"]
    assert [(change["kind"], change["item_id"]) for change in changes] == [("fields_changed", ids["project"]), ("fields_changed", ids["task"])]
    assert changes[1]["payload"] == {"title": {"from": "Task", "to": "Other"}, "review": True} and changes[1]["item"]["title"] == "Other"
    assert changes[1]["writer_id"] == "ses_deck" and changes[1]["book"] == "personal"
    assert deck_env.screen.get("/deck/operator/your-turn").json()["changed_count"] == 1
    assert deck_env.screen.get("/deck/operator/your-turn").json()["count"] == 0, "a change is only looked at"
    seen = deck_env.screen.post("/deck/operator/changes/seen", json={"book": "personal", "event_ids": [changes[1]["event_id"], 424242]})
    assert seen.json() == {"ok": True, "seen": 1, "told": []}
    assert [change["kind"] for change in deck_env.screen.get("/deck/operator/changes").json()["changes"]] == ["fields_changed"]
    seen = deck_env.screen.post("/deck/operator/changes/seen", json={"book": "personal", "event_ids": [changes[0]["event_id"]]})
    assert deck_env.screen.get("/deck/operator/your-turn").json()["count"] == 0
    assert _error(deck_env.public.post("/deck/operator/changes/seen", json={"book": "personal", "event_ids": []})) == (403, "deck_local_only")
    assert _error(deck_env.public.get("/deck/operator/changes")) == (403, "deck_local_only")


def _two_changes(deck_env) -> tuple[dict, list[int]]:
    """Two changes `ses_deck` wrote on its own, on two rows. → the ids, and the `event_id` of each change."""
    ids = make_tree(deck_env)
    assert deck_env.client.patch(f"/deck/items/personal/{ids['task']}", json={"tab": "ses_deck", "changes": {"title": "Other"}}).status_code == 200
    assert deck_env.client.patch(f"/deck/items/personal/{ids['project']}", json={"tab": "ses_deck", "changes": {"deliverable": "x"}}).status_code == 200
    return ids, [change["event_id"] for change in deck_env.screen.get("/deck/operator/changes").json()["changes"]]


def _noted_lines(deck_env, item: int) -> list[dict]:
    record = deck_env.screen.get(f"/deck/operator/items/personal/{item}/record").json()["events"]
    return [line["payload"] for line in record if line["kind"] == "noted"]


def test_a_sentence_written_with_seeing_the_changes_is_kept_in_each_row_and_told_to_the_tab_that_wrote_them(deck_env):
    ids, events = _two_changes(deck_env)
    seen = deck_env.screen.post("/deck/operator/changes/seen", json={"book": "personal", "event_ids": events, "note": "  fine, go on  ", "label": "2026-12-20 の 2 件"})
    assert seen.json() == {"ok": True, "seen": 2, "told": ["ses_deck"]}
    assert deck_env.screen.get("/deck/operator/changes").json()["changes"] == []
    assert [_noted_lines(deck_env, ids[row]) for row in ("task", "project")] == [[{"decision": "seen", "note": "fine, go on"}]] * 2
    assert wait_for(lambda: len(deck_env.typed) == 1)
    tab, text = deck_env.typed[0]
    assert tab == "ses_deck" and 'kind="seen"' in text and "操作者が変更『2026-12-20 の 2 件』を見た: fine, go on" in text


def test_seeing_the_changes_with_no_sentence_tells_nobody_and_keeps_no_line(deck_env):
    ids, events = _two_changes(deck_env)
    seen = deck_env.screen.post("/deck/operator/changes/seen", json={"book": "personal", "event_ids": events, "note": "   "})
    assert seen.json() == {"ok": True, "seen": 2, "told": []}
    assert _noted_lines(deck_env, ids["task"]) == [] and deck_env.typed == []


def test_putting_the_changes_back_is_always_told_to_the_tab_that_wrote_them_with_the_sentence_when_there_is_one(deck_env):
    ids, events = _two_changes(deck_env)
    back = deck_env.screen.post("/deck/operator/changes/seen", json={"book": "personal", "event_ids": events[:1], "decision": "reverted"})
    assert back.json() == {"ok": True, "seen": 1, "told": ["ses_deck"]}
    assert wait_for(lambda: len(deck_env.typed) == 1) and "を元へ戻しました" in deck_env.typed[0][1] and 'kind="reverted"' in deck_env.typed[0][1]
    again = deck_env.screen.post("/deck/operator/changes/seen", json={"book": "personal", "event_ids": events[1:], "decision": "reverted", "note": "not this way", "label": "x"})
    assert again.json()["told"] == ["ses_deck"]
    assert wait_for(lambda: len(deck_env.typed) == 2) and "操作者が変更『x』を戻した: not this way" in deck_env.typed[1][1]
    assert [payload for row in ("task", "project") for payload in _noted_lines(deck_env, ids[row])] == [{"decision": "reverted", "note": "not this way"}]


def test_a_sentence_with_the_changes_of_a_tab_that_is_gone_is_kept_and_told_to_nobody(deck_env):
    child = add_child_tab(deck_env)
    ids = make_tree(deck_env)
    assert deck_env.client.patch(f"/deck/items/personal/{ids['task']}", json={"tab": child, "changes": {"title": "By the child"}}).status_code == 200
    (change,) = deck_env.screen.get("/deck/operator/changes").json()["changes"]
    del deck_env.tabs[child]
    seen = deck_env.screen.post("/deck/operator/changes/seen", json={"book": "personal", "event_ids": [change["event_id"]], "decision": "reverted", "note": "no"})
    assert seen.json() == {"ok": True, "seen": 1, "told": []}
    assert _noted_lines(deck_env, ids["task"]) == [{"decision": "reverted", "note": "no"}] and deck_env.typed == []


def _rename(deck_env, ids, **words):
    """Change the title of the goal: the words of a goal wait for the operator's word."""
    return deck_env.client.patch(f"/deck/items/personal/{ids['goal']}", json={
        "tab": "ses_deck", "changes": {"title": "Other"}, **words})


def test_a_quote_of_the_operators_words_is_found_in_the_conversation_and_the_write_keeps_them(deck_env, monkeypatch):
    ids = make_tree(deck_env)
    monkeypatch.setattr("backend.routes.deck.operator_quote_is_said", lambda tab, quote: quote.strip() == "call the task Other")
    renamed = _rename(deck_env, ids, operator_quote="  call the task Other ")
    assert renamed.status_code == 200 and renamed.json()["item"]["title"] == "Other"
    assert deck_env.guard.calls("write")[-1]["text"].endswith("call the task Other")
    elsewhere = _rename(deck_env, ids, operator_quote="call it Another")
    assert _error(elsewhere) == (409, "deck_refused") and _codes(elsewhere) == ["operator_quote_not_found"]
    assert "操作者の発話" in elsewhere.json()["detail"]["message"]
    row = deck_env.client.get(f"/deck/items/personal/{ids['goal']}", params={"tab": "ses_deck"}).json()["item"]
    assert row["title"] == "Other"


def test_a_write_on_the_operators_last_words_is_refused_when_the_conversation_holds_none_and_the_tab_cannot_write_them(deck_env, monkeypatch):
    ids = make_tree(deck_env)
    monkeypatch.setattr("backend.routes.deck.operator_words_of", lambda tab: None)
    refused = _rename(deck_env, ids, operator_said=True)
    assert _error(refused) == (409, "deck_refused") and _codes(refused) == ["no_operator_words"]
    plain = _rename(deck_env, ids)
    assert _error(plain) == (403, "deck_refused") and _codes(plain) == ["needs_approval:title"]
    assert deck_env.client.get(f"/deck/items/personal/{ids['goal']}", params={"tab": "ses_deck"}).json()["item"]["title"] == "Goal"


def test_the_operators_words_the_guard_refuses_leave_the_row_as_it_was(deck_env, monkeypatch):
    ids = make_tree(deck_env)
    monkeypatch.setattr("backend.routes.deck.operator_quote_is_said", lambda tab, quote: True)
    deck_env.guard.answer(write={"refuse_containing": "SECRET", "reason": "names a boundary"})
    refused = _rename(deck_env, ids, operator_quote="rename it for the SECRET client")
    assert _error(refused) == (403, "deck_refused")
    assert refused.json()["detail"]["params"]["reason"] == "names a boundary" and refused.json()["detail"]["params"]["hits"] == ["SECRET"]
    assert "SECRET" in deck_env.guard.calls("write")[-1]["text"]
    assert deck_env.client.get(f"/deck/items/personal/{ids['goal']}", params={"tab": "ses_deck"}).json()["item"]["title"] == "Goal"


def test_the_quote_is_asked_at_every_door_of_the_approval_line(deck_env, monkeypatch):
    ids = make_tree(deck_env)
    monkeypatch.setattr("backend.routes.deck.operator_quote_is_said", lambda tab, quote: quote == "the words")
    made = {"tab": "ses_deck", "book": "personal", "operator_quote": "other words", "fields": {
        "level": "project", "for_whom": "the team", "origin": "https://example.test/talk", "parent_id": ids["goal"], "title": "Second", "owner": "me", "deliverable": "x", "done_condition": "y", "purpose": "z", "start_planned": "2099-12-01", "due": "2099-12-25"}}
    assert _codes(deck_env.client.post("/deck/items", json=made)) == ["operator_quote_not_found"]
    assert deck_env.client.post("/deck/items", json={**made, "operator_quote": "the words"}).status_code == 200
    state = f"/deck/items/personal/{ids['task']}/state"
    assert _codes(deck_env.client.post(state, json={"tab": "ses_deck", "to": "cancelled", "reason": "r", "operator_quote": "x"})) == [
        "operator_quote_not_found"]
    assert deck_env.client.post(state, json={"tab": "ses_deck", "to": "cancelled", "reason": "r", "operator_quote": "the words"}).status_code == 200
    order = {"tab": "ses_deck", "parent_id": ids["goal"], "ids": [ids["project"]]}
    assert _codes(deck_env.client.post("/deck/items/personal/reorder", json={**order, "operator_quote": "x"})) == ["operator_quote_not_found"]


def test_a_task_a_tab_was_given_is_returned_to_the_one_who_asked_not_cancelled_at_the_door(deck_env):
    ids = make_tree(deck_env)
    given = deck_env.client.post("/deck/items", json={"tab": "ses_deck", "book": "personal", "fields": {
        "level": "task", "parent_id": ids["project"], "title": "Handed", "assignee": "client", "done_condition": "x", "start_planned": "2099-12-01", "due": "2099-12-19"}})
    row = given.json()["item"]["id"]
    refused = deck_env.client.post(f"/deck/items/personal/{row}/state", json={"tab": "ses_client", "to": "cancelled", "reason": "no"})
    assert _error(refused) == (403, "deck_refused") and _codes(refused) == ["not_the_requester"]
    assert "頼んだ側" in refused.json()["detail"]["message"]


def test_a_child_tab_holds_rows_under_its_parents_tier_while_the_writer_stays_the_child(deck_env):
    ids = make_tree(deck_env)
    child = add_child_tab(deck_env)
    mine = deck_env.client.get("/deck/mine", params={"tab": child}).json()
    assert mine["tier"] == DECK_TIER_ID and ids["task"] in [row["id"] for row in mine["items"]]
    made = deck_env.client.post("/deck/items", json={"tab": child, "book": "personal", "fields": {
        "level": "task", "start_planned": "2099-12-01", "due": "2099-12-19", "parent_id": ids["project"], "title": "By the child", "assignee": "me", "done_condition": "x"}}).json()["item"]
    assert made["assignee"] == DECK_TIER_ID
    named = deck_env.client.post("/deck/items", json={"tab": "ses_client", "book": "personal", "fields": {
        "level": "task", "start_planned": "2099-12-01", "due": "2099-12-19", "parent_id": ids["project"], "title": "Handed", "assignee": child, "done_condition": "x"}}).json()["item"]
    assert named["assignee"] == DECK_TIER_ID
    record = deck_env.client.get(f"/deck/items/personal/{made['id']}/record", params={"tab": child}).json()["events"]
    assert (record[0]["writer_kind"], record[0]["writer_id"]) == ("tab", child)
    done = deck_env.client.post(f"/deck/items/personal/{ids['task']}/state", json={"tab": child, "to": "done", "evidence": "a commit https://example.test/proof"})
    assert done.status_code == 200 and done.json()["item"]["state"] == "done"


def test_a_tab_with_no_parent_or_whose_parent_is_gone_holds_rows_under_its_own_agent(deck_env):
    ids = make_tree(deck_env)
    orphan = add_child_tab(deck_env, "ses_orphan", parent="ses_gone")
    own = f"{CHILD_AGENT}:tiers/AP/tiers/Deck"
    assert deck_env.client.get("/deck/mine", params={"tab": orphan}).json()["tier"] == own
    refused = deck_env.client.post(f"/deck/items/personal/{ids['task']}/state", json={"tab": orphan, "to": "done", "evidence": "x https://example.test/proof"})
    assert _error(refused) == (403, "deck_refused") and "not_the_closer:task" in _codes(refused)


def test_what_a_tab_writes_is_judged_for_the_place_of_the_book_and_a_refused_text_writes_nothing(deck_env):
    ids = make_tree(deck_env)
    deck_env.guard.answer(write={"refuse_containing": "SECRET", "reason": "names a boundary"})
    before = len(deck_env.client.get("/deck/items", params={"tab": "ses_deck", "state": "all"}).json()["items"])
    refused = deck_env.client.post("/deck/items", json={"tab": "ses_deck", "book": "personal", "fields": {
        "level": "task", "start_planned": "2099-12-01", "due": "2099-12-19", "parent_id": ids["project"], "title": "about SECRET", "assignee": "me", "done_condition": "x"}})
    assert _error(refused) == (403, "deck_refused")
    assert refused.json()["detail"]["params"]["reason"] == "names a boundary" and refused.json()["detail"]["params"]["hits"] == ["SECRET"]
    assert len(deck_env.client.get("/deck/items", params={"tab": "ses_deck", "state": "all"}).json()["items"]) == before
    assert deck_env.guard.calls("write")[-1]["flags"]["--to-place"] == str(deck_env.root / "state")
    state = deck_env.client.post(f"/deck/items/personal/{ids['task']}/state", json={"tab": "ses_deck", "to": "done", "evidence": "SECRET proof https://example.test/proof"})
    assert _error(state) == (403, "deck_refused")
    assert deck_env.client.get(f"/deck/items/personal/{ids['task']}", params={"tab": "ses_deck"}).json()["item"]["state"] == "todo"


def test_the_done_condition_the_client_writes_for_a_question_is_not_judged_but_the_tabs_words_are(deck_env):
    make_tree(deck_env)
    deck_env.guard.answer(write={"refuse_containing": ASK_DONE_CONDITION, "reason": "a copy of a boundary's file"})
    asked = ask_decision(deck_env, {
        "title": "Spend?", "due": "2099-12-01", "recommendation": "yes", "candidates": ["yes", "no"],
        "done_condition": ASK_DONE_CONDITION})
    assert asked.status_code == 200 and asked.json()["item"]["done_condition"] == ASK_DONE_CONDITION
    assert deck_env.guard.calls("write")[-1]["text"] == "Spend?\n\noperator\n\nses_deck"
    refused = ask_decision(deck_env, {
        "title": "Spend?", "due": "2099-12-01", "recommendation": "yes", "candidates": ["yes", "no"],
        "done_condition": f"{ASK_DONE_CONDITION}, and the tab's own words"})
    assert _error(refused) == (403, "deck_refused")


def test_a_write_to_another_book_is_judged_for_that_books_place_and_a_check_that_cannot_run_is_a_503(deck_env):
    deck_env.client.post("/deck/items", json={"tab": "ses_company", "book": "company", "fields": {
        "level": "goal", "title": "Company goal", "state": "provisional"}})
    assert deck_env.guard.calls("write")[-1]["flags"]["--to-place"] == str(deck_env.root / "firm")
    deck_env.guard.answer(write={"status": 2})
    broken = deck_env.client.post("/deck/items", json={"tab": "ses_company", "book": "company", "fields": {
        "level": "goal", "title": "Another goal", "state": "provisional"}})
    assert _error(broken) == (503, "deck_check_failed")


def test_a_tab_confirms_a_provisional_row_on_the_operators_words_and_not_without_them(deck_env, monkeypatch):
    ids = make_tree(deck_env)
    provisional = deck_env.client.post("/deck/items", json={"tab": "ses_deck", "book": "personal", "fields": {
        "level": "task", "parent_id": ids["project"], "title": "Maybe", "assignee": "me", "due": "2099-12-10", "done_condition": "it works", "state": "provisional"}}).json()["item"]
    state = f"/deck/items/personal/{provisional['id']}/state"
    assert "operator_only:confirm_provisional" in _codes(deck_env.client.post(state, json={"tab": "ses_deck", "to": "todo"}))
    monkeypatch.setattr("backend.routes.deck.operator_quote_is_said", lambda tab, quote: quote == "put them all in")
    assert _codes(deck_env.client.post(state, json={"tab": "ses_deck", "to": "todo", "operator_quote": "never said"})) == ["operator_quote_not_found"]
    confirmed = deck_env.client.post(state, json={"tab": "ses_deck", "to": "todo", "operator_quote": "put them all in"})
    assert confirmed.status_code == 200 and confirmed.json()["item"]["state"] == "todo"


def test_a_write_that_only_a_human_may_make_is_refused_for_a_tab(deck_env):
    ids = make_tree(deck_env)
    asked = ask_decision(deck_env, {"title": "Pay", "due": "2099-12-01", "needs_human": True, "recommendation": "no", "candidates": ["yes", "no"],
                                    "done_condition": "decided"}, under=ids["task"]).json()["item"]
    answered = deck_env.client.post(f"/deck/items/personal/{asked['id']}/answer", json={"tab": "ses_deck", "answer": "no"})
    assert _error(answered) == (403, "deck_refused") and "human_answer_required" in _codes(answered)
    provisional = deck_env.client.post("/deck/items", json={"tab": "ses_deck", "book": "personal", "fields": {
        "level": "task", "parent_id": ids["project"], "title": "Maybe", "state": "provisional", "assignee": "me", "done_condition": "x",
        "start_planned": "2099-12-01", "due": "2099-12-19"}}).json()["item"]
    confirmed = deck_env.client.post(f"/deck/items/personal/{provisional['id']}/state", json={"tab": "ses_deck", "to": "todo"})
    assert _error(confirmed) == (403, "deck_refused") and "operator_only:confirm_provisional" in _codes(confirmed)
    assert deck_env.client.post("/deck/items", json={"tab": "ses_deck", "book": "personal", "fields": {
        "level": "goal", "title": "My goal", "deadline": "2099-12-31", "due": "2099-12-28", "done_condition": "x"}}).status_code == 403


def _box3_row(deck_env) -> int:
    ids = make_tree(deck_env)
    return ask_decision(deck_env, {"title": "Pay", "due": "2099-12-01", "needs_human": True, "recommendation": "no", "candidates": ["yes", "no"],
                                   "done_condition": "decided"}, under=ids["task"]).json()["item"]["id"]


def _row_as_kept(deck_env, row: int) -> tuple:
    item = deck_env.client.get(f"/deck/items/personal/{row}", params={"tab": "ses_deck"}).json()["item"]
    events = deck_env.client.get(f"/deck/items/personal/{row}/record", params={"tab": "ses_deck"}).json()["events"]
    return item["state"], item["answer"], item["done_evidence"], item["needs_human"], events


@pytest.mark.parametrize("door", ["answer", "state", "fields", "outside_list"])
def test_no_door_lets_the_last_thing_the_operator_typed_close_or_answer_a_row_that_needs_a_human(deck_env, monkeypatch, door):
    ids = make_tree(deck_env)
    made = {"level": "subtask", "parent_id": ids["task"], "title": "Pay", "assignee": "operator", "due": "2099-12-01", "needs_human": True,
            "recommendation": "no", "candidates": ["yes", "no"], "done_condition": "decided", "state": "todo"}
    row = deck_env.client.post("/deck/items", json={"tab": "ses_deck", "book": "personal", "source": "list:1", "fields": made}).json()["item"]["id"]
    deck_env.client.post(f"/deck/items/personal/{row}/actual", json={"tab": "ses_deck", "head_pct": 0.1, "children_pct": 0, "hours": 0.1})
    monkeypatch.setattr("backend.routes.deck.operator_words_of", lambda tab: "tidy the notes")
    monkeypatch.setattr("backend.routes.deck.operator_quote_is_said", lambda tab, quote: quote == "pay half now")

    def write(**words):
        if door == "answer":
            return deck_env.client.post(f"/deck/items/personal/{row}/answer", json={"tab": "ses_deck", "answer": "half", **words})
        if door == "state":
            return deck_env.client.post(f"/deck/items/personal/{row}/state", json={"tab": "ses_deck", "to": "done", **words})
        if door == "fields":
            return deck_env.client.patch(f"/deck/items/personal/{row}", json={"tab": "ses_deck", "changes": {"answer": "half"}, **words})
        return deck_env.client.post("/deck/items", json={"tab": "ses_deck", "book": "personal", "source": "list:1", "fields": {"state": "done"}, **words})

    before = _row_as_kept(deck_env, row)
    refused = write(operator_said=True)
    assert _error(refused) == (403, "deck_refused") and "human_answer_required" in _codes(refused)
    assert "--operator-quote" in refused.json()["detail"]["message"] and "--operator-said" not in refused.json()["detail"]["message"]
    assert _row_as_kept(deck_env, row) == before
    unsaid = write(operator_quote="pay all of it now")
    assert _error(unsaid) == (409, "deck_refused") and _codes(unsaid) == ["operator_quote_not_found"]
    assert _row_as_kept(deck_env, row) == before
    assert write(operator_quote="pay half now").status_code == 200
    state, answer = _row_as_kept(deck_env, row)[:2]
    assert (state, answer) == {"answer": ("done", "half"), "state": ("done", None), "fields": ("todo", "half"), "outside_list": ("done", None)}[door]


def test_a_tab_answers_a_row_that_needs_a_human_with_the_words_the_operator_said_in_its_conversation(deck_env, monkeypatch):
    row = _box3_row(deck_env)
    monkeypatch.setattr("backend.routes.deck.operator_quote_is_said", lambda tab, quote: quote == "pay half now")
    answered = deck_env.client.post(f"/deck/items/personal/{row}/answer", json={"tab": "ses_deck", "answer": "half", "operator_quote": "pay half now"})
    assert answered.status_code == 200
    item = answered.json()["item"]
    assert (item["state"], item["answer"], item["done_evidence"]) == ("done", "half", "operator said: pay half now")
    assert "pay half now" in deck_env.guard.calls("write")[-1]["text"]


def test_the_operators_words_are_never_taken_from_the_tab_and_a_conversation_with_none_writes_nothing(deck_env, monkeypatch):
    row = _box3_row(deck_env)
    monkeypatch.setattr("backend.routes.deck.operator_words_of", lambda tab: None)
    refused = deck_env.client.post(f"/deck/items/personal/{row}/answer", json={"tab": "ses_deck", "answer": "half", "operator_said": True})
    assert _error(refused) == (409, "deck_refused") and _codes(refused) == ["no_operator_words"]
    assert "操作者の発話" in refused.json()["detail"]["message"]
    plain = deck_env.client.post(f"/deck/items/personal/{row}/answer", json={"tab": "ses_deck", "answer": "half"})
    assert _error(plain) == (403, "deck_refused") and "human_answer_required" in _codes(plain)
    shown = deck_env.screen.get("/deck/operator/your-turn").json()
    assert [entry["item"]["id"] for entry in shown["open"]] == [row]


def test_the_operators_words_the_guard_refuses_leave_the_row_as_it_was_with_no_answer_and_no_line_of_the_words(deck_env, monkeypatch):
    row = _box3_row(deck_env)
    monkeypatch.setattr("backend.routes.deck.operator_quote_is_said", lambda tab, quote: True)
    deck_env.guard.answer(write={"refuse_containing": "SECRET", "reason": "names a boundary"})
    refused = deck_env.client.post(f"/deck/items/personal/{row}/answer", json={
        "tab": "ses_deck", "answer": "half", "operator_quote": "pay it from the SECRET account"})
    assert _error(refused) == (403, "deck_refused")
    assert refused.json()["detail"]["params"]["reason"] == "names a boundary" and refused.json()["detail"]["params"]["hits"] == ["SECRET"]
    assert "SECRET" in deck_env.guard.calls("write")[-1]["text"]
    item = deck_env.client.get(f"/deck/items/personal/{row}", params={"tab": "ses_deck"}).json()["item"]
    assert (item["state"], item["answer"], item["done_evidence"]) == ("todo", None, None)
    assert [entry["item"]["id"] for entry in deck_env.screen.get("/deck/operator/your-turn").json()["open"]] == [row]
    assert deck_env.screen.get("/deck/operator/your-turn").json()["answered"] == []


def test_a_tab_that_does_not_hold_the_row_cannot_close_it_with_the_operators_words(deck_env, monkeypatch):
    row = _box3_row(deck_env)
    monkeypatch.setattr("backend.routes.deck.operator_quote_is_said", lambda tab, quote: True)
    refused = deck_env.client.post(f"/deck/items/personal/{row}/answer", json={"tab": "ses_client", "answer": "yes", "operator_quote": "yes"})
    assert refused.status_code in (403, 404)
    assert [entry["item"]["id"] for entry in deck_env.screen.get("/deck/operator/your-turn").json()["open"]] == [row]


def _two_tasks_with_a_wait(deck_env):
    ids = make_tree(deck_env)
    waiting = deck_env.client.post("/deck/items", json={"tab": "ses_client", "book": "personal", "fields": {
        "level": "task", "start_planned": "2099-12-01", "due": "2099-12-19", "parent_id": ids["project"], "title": "Waits", "assignee": "me", "done_condition": "it works"}}).json()["item"]["id"]
    link = deck_env.client.post("/deck/links", json={"tab": "ses_client", "book": "personal", "item_id": waiting,
                                                     "kind": "depends", "other_id": ids["task"]})
    assert link.status_code == 200
    return ids["task"], waiting


def test_a_wait_that_ends_tells_the_tab_of_the_tier_that_holds_the_row_once(deck_env):
    first, waiting = _two_tasks_with_a_wait(deck_env)
    done = deck_env.client.post(f"/deck/items/personal/{first}/state", json={"tab": "ses_deck", "to": "done", "evidence": "x https://example.test/proof"})
    assert done.json()["told"] == [CLIENT_TIER_ID]
    assert wait_for(lambda: deck_env.typed)
    (tab, text), = deck_env.typed
    assert tab == "ses_client" and 'kind="unblocked"' in text and f'item="{waiting}"' in text and 'book="personal"' in text
    assert text.startswith("Sent by the client (the operator did not type this):")
    assert "Waits" not in text and "tabs deck show" in text


def test_a_notice_that_could_not_be_sent_stays_owed_and_is_sent_again_once(deck_env):
    first, waiting = _two_tasks_with_a_wait(deck_env)
    deck_env.fail["ses_client"] = RuntimeError("tab did not take it")
    deck_env.client.post(f"/deck/items/personal/{first}/state", json={"tab": "ses_deck", "to": "done", "evidence": "x https://example.test/proof"})
    assert wait_for(lambda: not notice_sender._tasks) and deck_env.typed == []
    assert asyncio.run(notice_sender.resend_owed()) == 0
    del deck_env.fail["ses_client"]
    assert asyncio.run(notice_sender.resend_owed()) == 1
    assert [tab for tab, _ in deck_env.typed] == ["ses_client"]
    assert asyncio.run(notice_sender.resend_owed()) == 0 and len(deck_env.typed) == 1


def test_a_notice_typed_but_not_confirmed_counts_as_delivered_and_is_not_sent_again(deck_env):
    # `agent_message_unconfirmed`: the text may be in the tab, and a second one would be read twice.
    first, waiting = _two_tasks_with_a_wait(deck_env)
    deck_env.fail["ses_client"] = HTTPException(500, detail={"code": "agent_message_unconfirmed", "message": "may have arrived"})
    deck_env.client.post(f"/deck/items/personal/{first}/state", json={"tab": "ses_deck", "to": "done", "evidence": "x https://example.test/proof"})
    assert wait_for(lambda: not notice_sender._tasks)
    del deck_env.fail["ses_client"]
    assert asyncio.run(notice_sender.resend_owed()) == 0 and deck_env.typed == []


def test_a_notice_refused_with_another_code_stays_owed(deck_env):
    first, waiting = _two_tasks_with_a_wait(deck_env)
    deck_env.fail["ses_client"] = HTTPException(409, detail={"code": "agent_message_receiver_not_ready", "message": "nothing typed"})
    deck_env.client.post(f"/deck/items/personal/{first}/state", json={"tab": "ses_deck", "to": "done", "evidence": "x https://example.test/proof"})
    assert wait_for(lambda: not notice_sender._tasks)
    del deck_env.fail["ses_client"]
    assert asyncio.run(notice_sender.resend_owed()) == 1 and [tab for tab, _ in deck_env.typed] == ["ses_client"]


def test_a_notice_for_a_tier_with_no_tab_waits_until_a_tab_works_there(deck_env):
    first, waiting = _two_tasks_with_a_wait(deck_env)
    held = deck_env.tabs.pop("ses_client")
    deck_env.client.post(f"/deck/items/personal/{first}/state", json={"tab": "ses_deck", "to": "done", "evidence": "x https://example.test/proof"})
    assert asyncio.run(notice_sender.resend_owed()) == 0 and deck_env.typed == []
    deck_env.tabs["ses_client"] = held
    assert asyncio.run(notice_sender.resend_owed()) == 1 and deck_env.typed[0][0] == "ses_client"


def test_a_tab_is_not_told_of_what_it_wrote_itself(deck_env):
    ids = make_tree(deck_env)
    asked = ask_decision(deck_env, {
        "title": "Spend?", "due": "2099-12-01", "recommendation": "yes", "candidates": ["yes", "no"], "done_condition": "decided"})
    assert asked.status_code == 200 and asked.json()["item"]["counterpart_tab"] == "ses_deck"
    answered = deck_env.client.post(f"/deck/items/personal/{asked.json()['item']['id']}/answer",
                                    json={"tab": "ses_deck", "answer": "yes"})
    assert answered.status_code == 200 and answered.json()["item"]["answer"] == "yes"
    assert deck_env.typed == [] and ids["task"]


def test_the_questions_a_tab_asks_come_in_the_one_order_with_their_marks(deck_env):
    ids = make_tree(deck_env)
    deck_env.screen.patch(f"/deck/operator/items/personal/{ids['project']}", json={"changes": {"start_planned": "1999-12-01"}})
    late = deck_env.client.post("/deck/items", json={"tab": "ses_deck", "book": "personal", "operator_said": True, "fields": {
        "level": "task", "parent_id": ids["project"], "title": "Late", "assignee": "me", "done_condition": "x",
        "start_planned": "1999-12-15", "due": "2000-01-01", "deadline": "2000-01-02", "deadline_with": "the client"}}).json()["item"]["id"]
    mine = deck_env.client.get("/deck/mine", params={"tab": "ses_deck"}).json()["items"]
    assert [row["title"] for row in mine][0] == "Late" and mine[0]["rank"] == 0 and "overdue" in mine[0]["marks"]
    review = deck_env.client.get("/deck/review", params={"tab": "ses_deck"}).json()["items"]
    assert [entry["item"]["id"] for entry in review] == [late] and "overdue" in review[0]["marks"]
    marks = deck_env.client.get("/deck/marks", params={"tab": "ses_deck"}).json()["marks"]
    assert [entry["marks"] for entry in marks if entry["item_id"] == late] == [["late_start", "overdue"]]
    order = deck_env.client.get("/deck/order", params={"tab": "ses_deck"}).json()["items"]
    assert order[0]["id"] == late and [row["rank"] for row in order] == sorted(row["rank"] for row in order)
    shown = deck_env.client.get(f"/deck/items/personal/{late}", params={"tab": "ses_deck"}).json()
    assert [step["level"] for step in shown["path"]] == ["goal", "project"] and shown["totals"] == {"estimate": None, "actual": None}


def test_a_tab_starts_a_row_writes_its_actuals_orders_the_rows_and_ties_labels(deck_env):
    ids = make_tree(deck_env)
    started = deck_env.client.post(f"/deck/items/personal/{ids['task']}/start", json={"tab": "ses_deck", "session_id": "conv-1"})
    assert started.json()["item"]["state"] == "doing"
    deck_env.client.post(f"/deck/items/personal/{ids['task']}/actual", json={
        "tab": "ses_deck", "head_pct": 1.5, "children_pct": 0, "hours": 2})
    totals = deck_env.client.get(f"/deck/items/personal/{ids['task']}/totals", params={"tab": "ses_deck"}).json()
    assert totals["actual"] == {"head_pct": 1.5, "children_pct": 0.0, "hours": 2.0}
    kinds = [event["kind"] for event in deck_env.client.get(f"/deck/items/personal/{ids['task']}/record", params={"tab": "ses_deck"}).json()["events"]]
    assert "started" in kinds and "actual_changed" in kinds
    second = deck_env.client.post("/deck/items", json={"tab": "ses_deck", "book": "personal", "fields": {
        "level": "task", "start_planned": "2099-12-01", "due": "2099-12-19", "parent_id": ids["project"], "title": "Second", "assignee": "me", "done_condition": "x"}}).json()["item"]["id"]
    moved = deck_env.client.post("/deck/items/personal/reorder", json={"tab": "ses_deck", "parent_id": ids["project"],
                                                                    "ids": [second, ids["task"]]})
    assert [row["id"] for row in moved.json()["items"]] == [second, ids["task"]]
    wrong = deck_env.client.post("/deck/items/personal/reorder", json={"tab": "ses_deck", "parent_id": ids["project"], "ids": [second]})
    assert _error(wrong) == (409, "deck_refused")
    label = f"/deck/items/personal/{ids['task']}/labels"
    unlisted = deck_env.client.post(label, json={"tab": "ses_deck", "name": "backend"})
    assert _error(unlisted) == (400, "deck_refused") and _codes(unlisted) == ["label_not_listed:backend"] and "tabs deck labels add" in unlisted.json()["detail"]["message"]
    assert deck_env.client.post("/deck/labels/personal", json={"tab": "ses_deck", "name": "backend", "note": "work on the backend", "on_row": ids["project"]}).json()["added"] is True
    assert deck_env.client.post(label, json={"tab": "ses_deck", "name": "backend"}).json()["changed"] is True
    assert deck_env.client.post(label, json={"tab": "ses_deck", "name": "backend"}).json()["changed"] is False
    listed = deck_env.client.get("/deck/items", params={"tab": "ses_deck", "label": "backend"}).json()["items"]
    assert [row["id"] for row in listed] == [ids["task"]]
    assert deck_env.client.delete(f"{label}/backend", params={"tab": "ses_deck"}).json()["changed"] is True


def test_a_row_of_an_outside_list_is_made_once_and_mended_after_with_the_time_it_was_written(deck_env):
    ids = make_tree(deck_env)
    body = {"tab": "ses_deck", "book": "personal", "source": "vikunja:12:3", "at": "2026-11-01T09:00:00+09:00", "fields": {
        "level": "task", "start_planned": "2099-12-01", "due": "2099-12-19", "parent_id": ids["project"], "title": "Moved", "assignee": "me", "done_condition": "x"}}
    first = deck_env.client.post("/deck/items", json=body).json()
    again = deck_env.client.post("/deck/items", json={**body, "fields": {**body["fields"], "title": "Moved again"}}).json()
    assert first["created"] is True and again["created"] is False and again["item"]["id"] == first["item"]["id"]
    assert again["item"]["title"] == "Moved again" and again["item"]["source_name"] == "vikunja"
    events = deck_env.client.get(f"/deck/items/personal/{first['item']['id']}/record", params={"tab": "ses_deck"}).json()["events"]
    assert events[0]["at"] == "2026-11-01T00:00:00+00:00"
    assert deck_env.client.post("/deck/items", json={**body, "source": "nocolon"}).status_code == 400


def test_a_row_of_an_outside_list_made_with_no_state_comes_in_provisional_and_a_mend_keeps_the_state(deck_env):
    ids = make_tree(deck_env)
    body = {"tab": "ses_deck", "book": "personal", "source": "vikunja:12:9", "fields": {
        "level": "subtask", "parent_id": ids["task"], "title": "Moved", "assignee": "operator", "done_condition": "answered"}}
    first = deck_env.client.post("/deck/items", json=body)
    item = first.json()["item"]
    assert first.status_code == 200 and first.json()["created"] is True and item["state"] == "provisional"
    assert not item["recommendation"] and not item["candidates"] and not item["due"]
    mended = deck_env.client.post("/deck/items", json={**body, "fields": {**body["fields"], "title": "Moved again"}}).json()
    assert mended["created"] is False and mended["item"]["title"] == "Moved again" and mended["item"]["state"] == "provisional"
    cancelled = deck_env.client.post(f"/deck/items/personal/{item['id']}/state", json={"tab": "ses_deck", "to": "cancelled", "reason": "x"})
    assert cancelled.status_code == 200
    again = deck_env.client.post("/deck/items", json={**body, "fields": {**body["fields"], "title": "Moved once more"}}).json()
    assert again["created"] is False and again["item"]["state"] == "cancelled"


def test_the_calendar_doors_answer_from_the_book_the_tab_uses(deck_env):
    window = {"from": "2026-12-14T00:00:00+09:00", "to": "2026-12-21T00:00:00+09:00"}
    asked = deck_env.client.get("/deck/calendar", params={"tab": "ses_deck", **window})
    assert _error(asked) == (404, "calendar_not_configured")
    assert _error(deck_env.client.get("/deck/calendar", params={"tab": "nobody", **window})) == (400, "deck_unknown_tab")
    assert _error(deck_env.public.get("/deck/operator/calendar", params=window)) == (403, "deck_local_only")

    personal = open_books.database_of(read_declarations().find("personal"))
    calendar_service.add_deck_entry(personal, title="standing meeting", starts_at="2026-12-15T15:00:00+09:00",
                                    ends_at="2026-12-15T16:00:00+09:00")
    answer = deck_env.client.get("/deck/calendar", params={"tab": "ses_deck", **window})
    assert answer.status_code == 200 and answer.headers["cache-control"] == "no-store"
    assert [event["title"] for event in answer.json()["events"]] == ["standing meeting"]
    assert answer.json()["unread_calendars"] == 0
    other_book = deck_env.client.get("/deck/calendar", params={"tab": "ses_company", **window})
    assert _error(other_book) == (404, "calendar_not_configured")


def test_the_screen_reads_the_calendars_of_every_book_at_once_and_tags_each_event_with_its_book(deck_env):
    window = {"from": "2026-12-14T00:00:00+09:00", "to": "2026-12-21T00:00:00+09:00"}
    nothing = deck_env.screen.get("/deck/operator/calendar", params=window)
    assert nothing.status_code == 200 and nothing.headers["cache-control"] == "no-store"
    assert nothing.json()["events"] == [] and nothing.json()["unread_calendars"] == 0
    assert sorted((line["book"], line["error"]) for line in nothing.json()["books"]) == [
        ("company", "calendar_not_configured"), ("personal", "calendar_not_configured")]

    # the screen needs no open tab, and a book whose boundary the open tab cannot read is read too: the doors of the screen are the operator's
    for name, title in (("personal", "standing meeting"), ("company", "board")):
        calendar_service.add_deck_entry(open_books.database_of(read_declarations().find(name)), title=title,
                                        starts_at="2026-12-15T15:00:00+09:00", ends_at="2026-12-15T16:00:00+09:00")
    both = deck_env.screen.get("/deck/operator/calendar", params=window).json()
    assert sorted((event["book"], event["title"]) for event in both["events"]) == [("company", "board"), ("personal", "standing meeting")]
    assert sorted((line["book"], line["error"]) for line in both["books"]) == [("company", None), ("personal", None)]

    only = deck_env.screen.get("/deck/operator/calendar", params={**window, "book": "company"}).json()
    assert [event["title"] for event in only["events"]] == ["board"] and [line["book"] for line in only["books"]] == ["company"]
    assert _error(deck_env.screen.get("/deck/operator/calendar", params={**window, "book": "nowhere"})) == (404, "deck_unknown_book")
    assert _error(deck_env.screen.get("/deck/operator/calendar", params={"from": "2026-12-21T00:00:00+09:00", "to": window["from"]})) == (
        400, "calendar_bad_range")


def _event(title: str = "standing meeting", **changes) -> dict:
    return {"tab": "ses_deck", "title": title, "starts_at": "2026-12-15T15:00:00+09:00", "ends_at": "2026-12-15T16:00:00+09:00", **changes}


def test_a_tab_adds_an_event_to_the_calendar_of_its_book_and_reads_it_back_by_the_same_id(deck_env):
    window = {"from": "2026-12-14T00:00:00+09:00", "to": "2026-12-21T00:00:00+09:00"}
    made = deck_env.client.post("/deck/calendar", json=_event())
    assert made.status_code == 200 and made.json()["book"] == "personal"
    event = made.json()["event"]
    assert event["title"] == "standing meeting" and event["all_day"] is False
    assert (event["start"], event["end"]) == ("2026-12-15T15:00:00+09:00", "2026-12-15T16:00:00+09:00")
    whole = deck_env.client.post("/deck/calendar", json=_event("trip", starts_at="2026-12-17", ends_at="2026-12-19", all_day=True))
    assert whole.status_code == 200 and whole.json()["event"]["all_day"] is True
    read = deck_env.client.get("/deck/calendar", params={"tab": "ses_deck", **window})
    assert read.status_code == 200
    assert {(row["id"], row["title"], row["start"], row["end"], row["all_day"]) for row in read.json()["events"]} == {
        (row["id"], row["title"], row["start"], row["end"], row["all_day"]) for row in (event, whole.json()["event"])}
    assert deck_env.client.get("/deck/calendar", params={"tab": "ses_company", **window}).status_code == 404


def test_an_event_is_kept_in_the_book_named_and_a_book_the_tab_may_not_read_is_answered_as_not_declared(deck_env):
    window = {"from": "2026-12-14T00:00:00+09:00", "to": "2026-12-21T00:00:00+09:00"}
    refused = deck_env.client.post("/deck/calendar", json=_event(book="company"))
    nowhere = deck_env.client.post("/deck/calendar", json=_event(book="nowhere"))
    assert _error(refused) == _error(nowhere) == (404, "deck_unknown_book")
    assert deck_env.client.post("/deck/calendar", json=_event(book="personal,company")).status_code == 404
    assert _error(deck_env.client.get("/deck/calendar", params={"tab": "ses_deck", **window})) == (404, "calendar_not_configured")
    own = deck_env.client.post("/deck/calendar", json={**_event(), "tab": "ses_company"})
    assert own.status_code == 200 and own.json()["book"] == "company"
    other = deck_env.client.post("/deck/calendar", json={**_event("shared", book="personal"), "tab": "ses_company"})
    assert other.status_code == 200 and other.json()["book"] == "personal"
    assert [row["title"] for row in deck_env.client.get("/deck/calendar", params={"tab": "ses_company", **window}).json()["events"]] == [
        "standing meeting"]


def test_a_title_the_guard_refuses_is_not_kept_and_a_check_that_did_not_run_is_told(deck_env):
    window = {"from": "2026-12-14T00:00:00+09:00", "to": "2026-12-21T00:00:00+09:00"}
    deck_env.guard.answer(write={"refuse_containing": "SECRET", "reason": "names a boundary"})
    refused = deck_env.client.post("/deck/calendar", json=_event("SECRET meeting"))
    assert _error(refused) == (403, "deck_refused")
    assert _error(deck_env.client.get("/deck/calendar", params={"tab": "ses_deck", **window})) == (404, "calendar_not_configured")
    assert deck_env.client.post("/deck/calendar", json=_event("fine")).status_code == 200
    deck_env.guard.answer(write={"status": 2})
    assert _error(deck_env.client.post("/deck/calendar", json=_event("again"))) == (503, "deck_check_failed")


def test_an_event_with_no_title_or_a_wrong_time_is_refused_with_the_code_and_keeps_nothing(deck_env):
    window = {"from": "2026-12-14T00:00:00+09:00", "to": "2026-12-28T00:00:00+09:00"}
    cases = [({"title": "  "}, "missing_field:title"), ({"starts_at": "tomorrow"}, "invalid_time:starts_at"),
             ({"ends_at": "later"}, "invalid_time:ends_at"), ({"ends_at": "2026-12-15T14:00:00+09:00"}, "end_before_start"),
             ({"starts_at": "2026-12-20", "ends_at": "2026-12-20", "all_day": True}, "end_before_start"),
             ({"starts_at": "2026-12-20T09:00:00+09:00", "ends_at": "2026-12-21", "all_day": True}, "invalid_time:starts_at")]
    for changes, code in cases:
        refused = deck_env.client.post("/deck/calendar", json=_event(**changes))
        assert _error(refused) == (400, "deck_refused") and code in _codes(refused), changes
    assert _error(deck_env.client.get("/deck/calendar", params={"tab": "ses_deck", **window})) == (404, "calendar_not_configured")
    assert deck_env.client.post("/deck/calendar", json={"tab": "ses_deck", "title": "x"}).status_code == 422
    assert _error(deck_env.client.post("/deck/calendar", json=_event(tab="nobody"))) == (400, "deck_unknown_tab")
    assert _error(deck_env.public.post("/deck/calendar", json=_event())) == (403, "deck_local_only")


def test_a_time_with_no_offset_is_refused_by_the_door_itself_and_all_day_dates_are_not_asked_for_one(deck_env):
    window = {"from": "2026-12-14T00:00:00+09:00", "to": "2026-12-28T00:00:00+09:00"}
    for changes, code in (({"starts_at": "2026-12-15T15:00:00"}, "invalid_time:starts_at"), ({"ends_at": "2026-12-15T16:00:00"}, "invalid_time:ends_at")):
        refused = deck_env.client.post("/deck/calendar", json=_event(**changes))
        assert _error(refused) == (400, "deck_refused") and _codes(refused) == [code]
    assert _error(deck_env.client.get("/deck/calendar", params={"tab": "ses_deck", **window})) == (404, "calendar_not_configured")
    assert deck_env.client.post("/deck/calendar", json=_event(starts_at="2026-12-15T15:00:00Z", ends_at="2026-12-15T16:00:00Z")).status_code == 200


def test_the_calendar_is_read_from_the_book_it_names_when_the_tab_may_read_it(deck_env):
    window = {"from": "2026-12-14T00:00:00+09:00", "to": "2026-12-28T00:00:00+09:00"}
    deck_env.client.post("/deck/calendar", json={**_event("in personal"), "tab": "ses_company", "book": "personal"})
    deck_env.client.post("/deck/calendar", json={**_event("in company"), "tab": "ses_company"})

    def titles(book: str | None) -> list[str]:
        asked = deck_env.client.get("/deck/calendar", params={"tab": "ses_company", **window, **({"book": book} if book else {})})
        return [row["title"] for row in asked.json()["events"]]

    assert titles(None) == titles("company") == ["in company"] and titles("personal") == ["in personal"]
    assert [row["title"] for row in deck_env.client.get("/deck/calendar", params={"tab": "ses_deck", **window, "book": "personal"}).json()["events"]] == [
        "in personal"]
    for book in ("company", "nowhere", "personal,company"):
        assert _error(deck_env.client.get("/deck/calendar", params={"tab": "ses_deck", **window, "book": book})) == (404, "deck_unknown_book")


def test_a_row_whose_dependency_is_open_is_not_taken_up_by_the_tab_and_is_a_conflict(deck_env):
    ids = make_tree(deck_env)
    first = ids["task"]
    waiting = deck_env.client.post("/deck/items", json={"tab": "ses_client", "book": "personal", "fields": {
        "level": "task", "parent_id": ids["project"], "title": "Waits", "assignee": "me", "done_condition": "it works", "start_planned": "2099-12-01", "due": "2099-12-19", **ESTIMATES}}).json()["item"]["id"]
    deck_env.client.post("/deck/links", json={"tab": "ses_client", "book": "personal", "item_id": waiting, "kind": "depends", "other_id": first})
    started = deck_env.client.post(f"/deck/items/personal/{waiting}/start", json={"tab": "ses_client", "session_id": "s1"})
    assert _error(started) == (409, "deck_refused") and _codes(started) == [f"dependency_open:{first}"]
    moved = deck_env.client.post(f"/deck/items/personal/{waiting}/state", json={"tab": "ses_client", "to": "doing"})
    assert _error(moved) == (409, "deck_refused") and _codes(moved) == [f"dependency_open:{first}"]
    deck_env.client.post(f"/deck/items/personal/{first}/state", json={"tab": "ses_deck", "to": "done", "evidence": "x https://example.test/proof"})
    started = deck_env.client.post(f"/deck/items/personal/{waiting}/start", json={"tab": "ses_client", "session_id": "s1"})
    assert started.status_code == 200 and started.json()["item"]["state"] == "doing"


def test_mine_and_order_leave_the_provisional_rows_out_and_count_them(deck_env):
    ids = make_tree(deck_env)
    for title in ("Maybe 1", "Maybe 2"):
        put = deck_env.client.post("/deck/proposals/personal/rows", json={"tab": "ses_deck", "proposal": "map", "reason": "r", "summary": "s", "context": "c", "since_last": "last", "now_state": "now", "if_passed": "then", "fields": {
            "level": "task", "parent_id": ids["project"], "title": title, "assignee": "me", "start_planned": "2099-12-01", "due": "2099-12-19", "done_condition": "x"}})
        assert put.status_code == 200, put.text
    for door in ("/deck/mine", "/deck/order"):
        answer = deck_env.client.get(door, params={"tab": "ses_deck"}).json()
        titles = [row["title"] for row in answer["items"]]
        assert answer["provisional_count"] == 2 and "Task" in titles and not any(title.startswith("Maybe") for title in titles), door
    listed = deck_env.client.get("/deck/items", params={"tab": "ses_deck", "state": "provisional"}).json()["items"]
    assert sorted(row["title"] for row in listed) == ["Maybe 1", "Maybe 2"]


def test_a_tab_that_cannot_move_a_row_is_told_what_to_do_in_the_message(deck_env):
    ids = make_tree(deck_env)
    put = deck_env.client.post("/deck/proposals/personal/rows", json={"tab": "ses_deck", "proposal": "map", "reason": "r", "summary": "s", "context": "c", "since_last": "last", "now_state": "now", "if_passed": "then", "fields": {
        "level": "task", "parent_id": ids["project"], "title": "Maybe", "assignee": "me", "start_planned": "2099-12-01", "due": "2099-12-19", "done_condition": "x"}})
    row = put.json()["item"]["id"]
    refused = deck_env.client.post(f"/deck/items/personal/{row}/state", json={"tab": "ses_deck", "to": "todo"})
    assert _error(refused) == (403, "deck_refused") and _codes(refused) == ["operator_only:confirm_provisional"]
    assert "--operator-said" in refused.json()["detail"]["message"]
    closed = deck_env.client.post(f"/deck/items/personal/{ids['goal']}/state", json={"tab": "ses_deck", "to": "cancelled", "reason": "no"})
    assert _codes(closed) == ["operator_only:goal"] and "--proposal" in closed.json()["detail"]["message"]
    gone = deck_env.client.post("/deck/items", json={"tab": "ses_deck", "book": "personal", "fields": {
        "level": "subtask", "parent_id": 9999, "title": "Orphan", "assignee": "me", "done_condition": "x", "start_planned": "2099-12-01", "due": "2099-12-19"}})
    assert _error(gone)[0] == 404 and _codes(gone) == ["not_found:parent"] and "--under" in gone.json()["detail"]["message"]


def test_a_tab_lists_a_label_with_what_it_gathers_on_a_row_and_the_list_says_it_once(deck_env):
    ids = make_tree(deck_env)
    add = {"tab": "ses_deck", "name": "backend", "note": "work on the backend", "on_row": ids["project"]}
    assert deck_env.client.post("/deck/labels/personal", json=add).json() == {"ok": True, "added": True}
    assert deck_env.client.post("/deck/labels/personal", json={**add, "note": "again"}).json() == {"ok": True, "added": False}
    assert deck_env.client.post("/deck/labels/personal", json={**add, "name": "blank", "note": " "}).status_code == 400
    shown = deck_env.client.get("/deck/labels", params={"tab": "ses_deck", "book": "personal"}).json()
    assert shown["book"] == "personal" and [(label["name"], label["note"]) for label in shown["labels"]] == [("backend", "work on the backend")]
    assert shown["labels"][0]["added_by"] == "ses_deck"
    assert deck_env.client.post("/deck/labels/personal", json={**add, "name": "frontend", "note": "the screens"}).json()["added"] is True
    record = deck_env.client.get(f"/deck/items/personal/{ids['project']}/record", params={"tab": "ses_deck"}).json()["events"]
    assert [(event["payload"]["name"], event["payload"]["review"]) for event in record if event["kind"] == "label_added"] == [("backend", True), ("frontend", True)]
    assert deck_env.client.post("/deck/labels/personal", json={**add, "name": "x", "on_row": 9999}).status_code == 404
    without = {key: value for key, value in add.items() if key != "on_row"}
    assert deck_env.client.post("/deck/labels/personal", json={**without, "name": "y"}).json() == {"ok": True, "added": True}
    record = deck_env.client.get(f"/deck/items/personal/{ids['project']}/record", params={"tab": "ses_deck"}).json()["events"]
    assert "y" not in [event["payload"].get("name") for event in record if event["kind"] == "label_added"]
