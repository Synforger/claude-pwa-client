"""The doors of Deck for the operator's screen: every book is read, the operator writes as a human (so what only a human may write
goes in), a question answered tells the tab that holds it, and nothing the operator writes is judged by the guard."""
from __future__ import annotations

from backend.tests.deck.builders import ESTIMATES
from backend.tests.deck.deck_env import ask_decision, deck_env, holding_project, made_before_the_rule, make_tree, wait_for  # noqa: F401


def _ask(env, ids, *, needs_human=False, title="Where?") -> int:
    return ask_decision(env, {"title": title, "due": "2099-12-01", "recommendation": "yes", "candidates": ["yes", "no"], "done_condition": "decided",
                              "needs_human": needs_human, "conclusion": "one sentence"}, under=ids["task"]).json()["item"]["id"]


def test_your_turn_lists_the_operators_subtasks_with_their_way_from_the_goal_and_the_answered_ones_stay(deck_env):
    ids = make_tree(deck_env)
    asked, other = _ask(deck_env, ids), _ask(deck_env, ids, title="Later")
    deck_env.screen.post("/deck/operator/answer", json={"book": "personal", "item_id": other, "text": "no"})
    turn = deck_env.screen.get("/deck/operator/your-turn").json()
    assert [entry["item"]["id"] for entry in turn["open"]] == [asked] and turn["count"] == 1
    assert [step["title"] for step in turn["open"][0]["path"]] == ["Goal", "Project", "Task"]
    assert turn["open"][0]["order_key"] == [0, 1, turn["open"][0]["item"]["rank"], "2099-12-01", "personal", asked]
    assert all("order_key" not in entry for entry in turn["answered"])
    assert [entry["item"]["id"] for entry in turn["answered"]] == [other] and turn["answered"][0]["item"]["answer"] == "no"
    assert turn["proposals"] == []


def test_the_operator_answers_with_words_or_with_the_recommendation_and_the_record_says_a_human_wrote_it(deck_env):
    ids = make_tree(deck_env)
    asked, recommended = _ask(deck_env, ids), _ask(deck_env, ids, title="Second")
    said = deck_env.screen.post("/deck/operator/answer", json={"book": "personal", "item_id": asked, "text": " go ahead "})
    assert said.status_code == 200 and said.json()["item"]["answer"] == "go ahead" and said.json()["item"]["state"] == "done"
    taken = deck_env.screen.post("/deck/operator/answer", json={"book": "personal", "item_id": recommended, "recommend": True})
    assert taken.json()["item"]["answer"] == "yes"
    record = deck_env.client.get(f"/deck/items/personal/{asked}/record", params={"tab": "ses_deck"}).json()["events"]
    assert {(event["writer_kind"], event["writer_id"]) for event in record if event["kind"] == "answered"} == {("human", "operator")}
    assert deck_env.screen.post("/deck/operator/answer", json={"book": "personal", "item_id": asked, "text": ""}).status_code in (400, 409)


def test_the_operator_answers_a_row_that_needs_a_human_and_the_tab_that_holds_it_is_told(deck_env):
    ids = make_tree(deck_env)
    asked = _ask(deck_env, ids, needs_human=True)
    done = deck_env.screen.post("/deck/operator/answer", json={"book": "personal", "item_id": asked, "text": "yes, pay"})
    assert done.status_code == 200 and done.json()["told"] == ["ses_deck"]
    assert wait_for(lambda: deck_env.typed)
    (tab, text), = deck_env.typed
    assert tab == "ses_deck" and 'kind="answered"' in text and f'item="{asked}"' in text and "yes, pay" not in text


def test_a_row_that_is_not_the_operators_is_not_answered_and_an_empty_answer_is_refused(deck_env):
    ids = make_tree(deck_env)
    refused = deck_env.screen.post("/deck/operator/answer", json={"book": "personal", "item_id": ids["task"], "text": "x"})
    assert refused.status_code == 409 and "not_the_operators" in refused.json()["detail"]["params"]["codes"]
    asked = _ask(deck_env, ids)
    empty = deck_env.screen.post("/deck/operator/answer", json={"book": "personal", "item_id": asked, "text": "  "})
    assert empty.status_code == 400 and empty.json()["detail"]["code"] == "deck_empty"
    assert deck_env.screen.post("/deck/operator/answer", json={"book": "personal", "item_id": 9999, "text": "x"}).status_code == 404


def test_only_the_operator_confirms_a_provisional_row_and_it_shows_in_your_turn_until_then(deck_env):
    ids = make_tree(deck_env)
    maybe = deck_env.client.post("/deck/items", json={"tab": "ses_deck", "book": "personal", "fields": {
        "level": "task", "start_planned": "2099-12-01", "due": "2099-12-19", "parent_id": ids["project"], "title": "Maybe", "state": "provisional",
        "assignee": "agent_a:tiers/AP/tiers/Deck", "done_condition": "x"}}).json()["item"]["id"]
    made_before_the_rule(deck_env, "Maybe", "assignee", "done_condition")
    (bundle,) = deck_env.screen.get("/deck/operator/your-turn").json()["proposals"]
    assert bundle["tab"] == "ses_deck" and [entry["item"]["id"] for entry in bundle["entries"]] == [maybe]
    missing = deck_env.screen.post("/deck/operator/confirm", json={"book": "personal", "item_id": maybe})
    assert missing.status_code == 400 and any(code.startswith("missing_field") for code in missing.json()["detail"]["params"]["codes"])
    deck_env.screen.patch(f"/deck/operator/items/personal/{maybe}", json={"changes": {"assignee": "agent_a:tiers/AP/tiers/Deck", "done_condition": "x"}})
    confirmed = deck_env.screen.post("/deck/operator/confirm", json={"book": "personal", "item_id": maybe})
    assert confirmed.status_code == 200 and confirmed.json()["item"]["state"] == "todo"
    assert deck_env.screen.get("/deck/operator/your-turn").json()["proposals"] == []


def test_the_operator_closes_a_goal_and_orders_rows_and_nothing_they_write_is_judged(deck_env):
    ids = make_tree(deck_env)
    deck_env.guard.answer(write={"refuse_containing": "SECRET"})
    judged_before = len(deck_env.guard.calls("write"))
    made = deck_env.screen.post("/deck/operator/items", json={"book": "personal", "fields": {
        "level": "goal", "title": "About SECRET", "deadline": "2099-12-31", "deadline_with": "the operator", "due": "2099-12-30", "done_condition": "x"}})
    assert made.status_code == 200 and len(deck_env.guard.calls("write")) == judged_before
    goals = [row["id"] for row in deck_env.screen.get("/deck/operator/items").json()["books"][0]["items"] if row["level"] == "goal"]
    reversed_goals = list(reversed(goals))
    moved = deck_env.screen.post("/deck/operator/items/personal/reorder", json={"parent_id": None, "ids": reversed_goals})
    assert [row["id"] for row in moved.json()["items"]] == reversed_goals and made.json()["item"]["id"] in goals
    closed = deck_env.screen.post(f"/deck/operator/items/personal/{made.json()['item']['id']}/state", json={"to": "done", "evidence": "x https://example.test/proof"})
    assert closed.status_code == 200 and closed.json()["item"]["state"] == "done"
    by_tab = deck_env.client.post(f"/deck/items/personal/{ids['goal']}/state", json={"tab": "ses_deck", "to": "done"})
    assert by_tab.status_code == 403


def test_the_operator_cancels_a_goal_with_a_reason_and_is_refused_without_one(deck_env):
    goal = make_tree(deck_env)["goal"]
    asked = deck_env.screen.post(f"/deck/operator/items/personal/{goal}/state", json={"to": "cancelled"})
    assert asked.status_code == 400 and "cancel_reason_required" in asked.json()["detail"]["params"]["codes"]
    blank = deck_env.screen.post(f"/deck/operator/items/personal/{goal}/state", json={"to": "cancelled", "reason": "  "})
    assert blank.status_code == 400 and "cancel_reason_required" in blank.json()["detail"]["params"]["codes"]
    closed = deck_env.screen.post(f"/deck/operator/items/personal/{goal}/state", json={"to": "cancelled", "reason": "no longer wanted"})
    assert closed.status_code == 200 and closed.json()["item"]["state"] == "cancelled" and closed.json()["item"]["cancel_reason"] == "no longer wanted"


def test_the_operator_moves_a_deadline_with_whom_it_was_promised_to_and_takes_it_off(deck_env):
    goal = make_tree(deck_env)["goal"]
    path = f"/deck/operator/items/personal/{goal}"
    moved = deck_env.screen.patch(path, json={"changes": {"deadline": "2099-12-25", "deadline_with": "the customer"}})
    assert moved.status_code == 200
    assert (moved.json()["item"]["deadline"], moved.json()["item"]["deadline_with"]) == ("2099-12-25", "the customer")
    nobody = deck_env.screen.patch(path, json={"changes": {"deadline": "2099-12-26", "deadline_with": ""}})
    assert nobody.status_code == 400 and "deadline_with_required" in nobody.json()["detail"]["params"]["codes"]
    off = deck_env.screen.patch(path, json={"changes": {"deadline": None, "deadline_with": None}})
    assert off.status_code == 200 and (off.json()["item"]["deadline"], off.json()["item"]["deadline_with"]) == (None, None)
    record = deck_env.client.get(f"/deck/items/personal/{goal}/record", params={"tab": "ses_deck"}).json()["events"]
    assert {(event["writer_kind"], event["writer_id"]) for event in record if event["kind"] == "dates_changed"} == {("human", "operator")}


def test_the_screen_reads_every_book_with_the_picture_of_each_and_a_book_that_is_not_there_yet_is_left_out(deck_env):
    make_tree(deck_env)
    deck_env.client.post("/deck/items", json={"tab": "ses_company", "book": "company", "fields": {
        "level": "goal", "title": "Company goal", "owner": "me", "state": "provisional", "done_condition": "x", "due": "2099-12-30"}})
    picture = deck_env.screen.get("/deck/operator/items").json()
    assert [book["name"] for book in picture["books"]] == ["company", "personal"] and picture["today"]
    personal = next(book for book in picture["books"] if book["name"] == "personal")
    assert {"Goal", "Project", "Task"} <= {row["title"] for row in personal["items"]} and personal["health_advice"] == {}
    assert personal["obstacles"] == {} and personal["working_children"] == {}
    only = deck_env.screen.get("/deck/operator/items", params={"book": "personal"}).json()
    assert [book["name"] for book in only["books"]] == ["personal"]
    assert deck_env.screen.get("/deck/operator/items", params={"book": "nope"}).status_code == 404
    (bundle,) = deck_env.screen.get("/deck/operator/your-turn").json()["proposals"]
    assert [entry["item"]["title"] for entry in bundle["entries"]] == ["Company goal"] and bundle["book"] == "company"


def test_the_operator_is_stopped_by_an_open_dependency_as_a_tab_is(deck_env):
    ids = make_tree(deck_env)
    waiting = deck_env.client.post("/deck/items", json={"tab": "ses_deck", "book": "personal", "fields": {
        "level": "task", "parent_id": ids["project"], "title": "Waits", "assignee": "me", "done_condition": "it works", "start_planned": "2099-12-01", "due": "2099-12-19", **ESTIMATES}}).json()["item"]["id"]
    deck_env.client.post("/deck/links", json={"tab": "ses_deck", "book": "personal", "item_id": waiting, "kind": "depends", "other_id": ids["task"]})
    refused = deck_env.screen.post(f"/deck/operator/items/personal/{waiting}/state", json={"to": "doing"})
    assert refused.status_code == 409 and refused.json()["detail"]["params"]["codes"] == [f"dependency_open:{ids['task']}"]
    deck_env.screen.post(f"/deck/operator/items/personal/{ids['task']}/state", json={"to": "done", "evidence": "x https://example.test/proof"})
    assert deck_env.screen.post(f"/deck/operator/items/personal/{waiting}/state", json={"to": "doing"}).status_code == 200


def test_the_screen_reads_the_record_of_a_row_as_a_tab_does_and_a_row_that_is_not_there_is_not_found(deck_env):
    goal = make_tree(deck_env)["goal"]
    deck_env.screen.patch(f"/deck/operator/items/personal/{goal}", json={"changes": {"deadline": "2099-12-25", "deadline_with": "the customer"}})
    read = deck_env.screen.get(f"/deck/operator/items/personal/{goal}/record")
    by_tab = deck_env.client.get(f"/deck/items/personal/{goal}/record", params={"tab": "ses_deck"}).json()["events"]
    assert read.status_code == 200 and read.json()["events"] == by_tab
    assert [event["at"] for event in by_tab] == sorted(event["at"] for event in by_tab) and by_tab[-1]["writer_kind"] == "human"
    missing = deck_env.screen.get("/deck/operator/items/personal/999999/record")
    assert missing.status_code == 404 and missing.json()["detail"]["code"] == "deck_not_found"
    assert deck_env.screen.get(f"/deck/operator/items/nowhere/{goal}/record").status_code == 404


def test_the_screen_is_told_which_books_are_the_companys_and_which_personal_by_their_declaration(deck_env):
    make_tree(deck_env)
    holding_project(deck_env, "ses_company", "company")   # the company's file is made when a row is first written into it
    assert deck_env.screen.get("/deck/operator/your-turn").json()["book_kinds"] == {"personal": "personal", "company": "company"}
    listed = deck_env.screen.get("/deck/operator/items", params={"book": "company"}).json()
    assert listed["book_kinds"] == {"personal": "personal", "company": "company"}
    kinds = {book["name"]: book["kind"] for book in deck_env.screen.get("/deck/operator/items").json()["books"]}
    assert kinds == {"personal": "personal", "company": "company"}
    # a book a read leaves out is still named: the screen splits what it reads by the kinds of all
    assert deck_env.screen.get("/deck/operator/your-turn", params={"book": "personal"}).json()["book_kinds"] == {"personal": "personal", "company": "company"}


def test_this_machines_proposals_of_the_company_book_and_the_personal_book_are_both_in_your_turn(deck_env):
    for book, tab in (("personal", "ses_deck"), ("company", "ses_company")):
        deck_env.client.post(f"/deck/proposals/{book}/rows", json={"tab": tab, "proposal": "p1", "summary": f"In {book}", "reason": "r", "context": "c", "since_last": "last", "now_state": "now", "if_passed": "then", "fields": {
            "level": "task", "parent_id": holding_project(deck_env, tab, book), "title": f"T {book}", "assignee": "me", "done_condition": "x",
            "start_planned": "2099-01-01", "due": "2099-12-01"}})
    turn = deck_env.screen.get("/deck/operator/your-turn").json()
    assert sorted((bundle["book"], bundle["summary"]) for bundle in turn["proposals"]) == [("company", "In company"), ("personal", "In personal")]
    assert turn["count"] == 2


def test_the_way_to_a_row_carries_who_each_row_above_it_is_given_to_so_that_the_screen_finds_its_tier(deck_env):
    ids = make_tree(deck_env)
    asked = _ask(deck_env, ids)
    (entry,) = deck_env.screen.get("/deck/operator/your-turn").json()["open"]
    assert entry["item"]["id"] == asked
    project = next(step for step in entry["path"] if step["level"] == "project")
    assert project["owner"] == "agent_a:tiers/AP/tiers/Deck" and "assignee" in project


def test_the_operator_makes_a_milestone_ties_a_project_to_it_and_cuts_the_line_and_the_screen_reads_both(deck_env):
    ids = make_tree(deck_env)
    made = deck_env.screen.post("/deck/operator/items", json={"book": "personal", "fields": {
        "level": "milestone", "title": "Release day", "due": "2099-12-24", "done_condition": "the release is out", "owner": "tiers/Deck"}})
    assert made.status_code == 200 and made.json()["item"]["level"] == "milestone" and made.json()["item"]["due"] == "2099-12-24"
    milestone = made.json()["item"]["id"]
    tied = deck_env.screen.post("/deck/operator/links", json={"book": "personal", "item_id": ids["project"], "kind": "milestone", "other_id": milestone})
    assert tied.status_code == 200 and tied.json()["link"]["kind"] == "milestone" and tied.json()["link"]["other_id"] == milestone
    again = deck_env.screen.post("/deck/operator/links", json={"book": "personal", "item_id": ids["project"], "kind": "milestone", "other_id": milestone})
    assert again.json()["link"]["id"] == tied.json()["link"]["id"]
    refused = deck_env.screen.post("/deck/operator/links", json={"book": "personal", "item_id": ids["task"], "kind": "milestone", "other_id": milestone})
    assert refused.status_code == 400
    book = deck_env.screen.get("/deck/operator/items", params={"book": "personal"}).json()["books"][0]
    assert [link["other_id"] for link in book["links"] if link["kind"] == "milestone"] == [milestone]
    assert [row["title"] for row in book["items"] if row["level"] == "milestone"] == ["Release day"]
    cut = deck_env.screen.delete(f"/deck/operator/links/personal/{tied.json()['link']['id']}")
    assert cut.status_code == 200 and cut.json()["told"] == []
    assert [link for link in deck_env.screen.get("/deck/operator/items", params={"book": "personal"}).json()["books"][0]["links"] if link["kind"] == "milestone"] == []



def test_the_screen_reads_the_labels_the_books_list_once_each_by_name(deck_env):
    ids = make_tree(deck_env)
    for name, note in (("frontend", "the screens"), ("backend", "the services")):
        deck_env.client.post("/deck/labels/personal", json={"tab": "ses_deck", "name": name, "note": note, "on_row": ids["project"]})
    shown = deck_env.screen.get("/deck/operator/labels").json()
    assert shown == {"ok": True, "labels": [{"name": "backend", "note": "the services"}, {"name": "frontend", "note": "the screens"}]}
    assert deck_env.screen.get("/deck/operator/labels", params={"book": "personal"}).json() == shown


def test_a_tab_ties_a_project_under_a_second_theme_and_the_operator_closes_the_milestone_by_answering_deck_s_question(deck_env):
    ids = make_tree(deck_env)
    other = deck_env.screen.post("/deck/operator/items", json={"book": "personal", "fields": {"level": "goal", "title": "Other theme", "done_condition": "kept up"}}).json()["item"]["id"]
    tied = deck_env.client.post("/deck/links", json={"tab": "ses_deck", "book": "personal", "item_id": ids["project"], "kind": "theme", "other_id": other})
    assert tied.status_code == 200 and tied.json()["link"]["kind"] == "theme"
    refused = deck_env.client.post("/deck/links", json={"tab": "ses_deck", "book": "personal", "item_id": ids["task"], "kind": "theme", "other_id": other})
    assert refused.status_code == 400 and refused.json()["detail"]["params"]["codes"] == ["theme_link_not_for_task"]
    milestone = deck_env.screen.post("/deck/operator/items", json={"book": "personal", "fields": {
        "level": "milestone", "title": "Release day", "due": "2099-12-24", "done_condition": "the release is out", "owner": "tiers/Deck"}}).json()["item"]["id"]
    deck_env.screen.post("/deck/operator/links", json={"book": "personal", "item_id": ids["project"], "kind": "milestone", "other_id": milestone})
    rows = {row["id"]: row for row in deck_env.screen.get("/deck/operator/items", params={"book": "personal"}).json()["books"][0]["items"]}
    assert rows[ids["project"]]["theme_ids"] == [ids["goal"], other] and rows[ids["project"]]["milestone_ids"] == [milestone]
    assert rows[other]["theme_counts"] == {"open": 2, "late": 0} and rows[other]["derived_state"] is None
    closed_by_tab = deck_env.client.post(f"/deck/items/personal/{milestone}/state", json={"tab": "ses_deck", "to": "done", "evidence": "https://example.test/x"})
    assert closed_by_tab.status_code == 403 and closed_by_tab.json()["detail"]["params"]["codes"] == ["operator_only:milestone"]
    deck_env.screen.post(f"/deck/operator/items/personal/{ids['task']}/state", json={"to": "done", "evidence": "https://example.test/t"})
    deck_env.screen.post(f"/deck/operator/items/personal/{ids['project']}/state", json={"to": "done", "evidence": "https://example.test/p"})
    turn = deck_env.screen.get("/deck/operator/your-turn").json()
    asked = [entry for entry in turn["open"] if entry["item"]["id"] == milestone]
    assert len(asked) == 1 and asked[0]["item"]["candidates"] == ["済にする", "まだ仕事がある"] and asked[0]["item"]["recommendation"] is None
    by_tab = deck_env.client.post(f"/deck/items/personal/{milestone}/answer", json={"tab": "ses_deck", "answer": "済にする"})
    assert by_tab.status_code == 403
    answered = deck_env.screen.post("/deck/operator/answer", json={"book": "personal", "item_id": milestone, "text": "済にする"})
    assert answered.status_code == 200 and answered.json()["item"]["state"] == "done", answered.json()
    assert all(entry["item"]["id"] != milestone for entry in deck_env.screen.get("/deck/operator/your-turn").json()["open"])


def test_a_theme_the_operator_makes_on_the_screen_holds_the_operator_unless_they_name_an_owner(deck_env):
    plain = deck_env.screen.post("/deck/operator/items", json={"book": "personal", "fields": {"level": "goal", "title": "Plain theme", "done_condition": "kept up"}})
    assert plain.status_code == 200 and plain.json()["item"]["owner"] == "operator"
    named = deck_env.screen.post("/deck/operator/items", json={"book": "personal", "fields": {
        "level": "goal", "title": "Named theme", "done_condition": "kept up", "owner": "agent_a:tiers/AP/tiers/Deck"}})
    assert named.status_code == 200 and named.json()["item"]["owner"] == "agent_a:tiers/AP/tiers/Deck"
    tab = deck_env.client.post("/deck/items", json={"tab": "ses_deck", "book": "personal", "fields": {
        "level": "goal", "title": "Tab theme", "state": "provisional", "done_condition": "x", "due": "2099-12-30"}})
    assert tab.status_code == 400 and tab.json()["detail"]["params"]["codes"] == ["missing_field:owner"]
