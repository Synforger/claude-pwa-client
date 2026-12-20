"""The doors of proposals: a tab puts a row or a change forward and takes a proposal back, the operator's screen reads the proposals in
"your turn" and decides one whole or one entry at a time, and the guard judges what a tab puts forward before it is kept."""
from __future__ import annotations

import sqlite3

from backend.tests.deck.deck_env import DECK_TIER_ID, add_child_tab, deck_env, made_before_the_rule, make_tree  # noqa: F401


def _error(response) -> tuple[int, str]:
    return response.status_code, response.json()["detail"]["code"]


def _codes(response) -> list[str]:
    return response.json()["detail"]["params"]["codes"]


# The two texts, besides the reason, that a bundle that is not there yet is made with.
TEXTS = {"summary": "puts the map screen forward", "context": "the operator: \"we need a map\"", "since_last": "last", "now_state": "now", "if_passed": "then"}


def _row(deck_env, ids, title: str, **more) -> dict:
    fields = {"level": "task", "parent_id": ids["project"], "title": title, "assignee": "me", "due": "2099-12-10", "done_condition": "it works", **more}
    return deck_env.client.post("/deck/proposals/personal/rows", json={"tab": "ses_deck", "proposal": "map", "reason": "asked for a map", **TEXTS, "fields": fields})


def _proposals(deck_env) -> list[dict]:
    return deck_env.screen.get("/deck/operator/your-turn").json()["proposals"]


def test_a_tab_puts_rows_forward_as_provisional_and_the_screen_reads_them_in_one_bundle(deck_env):
    ids = make_tree(deck_env)
    first = _row(deck_env, ids, "Map screen")
    assert first.status_code == 200 and first.json()["item"]["state"] == "provisional"
    assert _row(deck_env, ids, "Legend").json()["proposal"] == first.json()["proposal"]
    (bundle,) = _proposals(deck_env)
    assert (bundle["id"], bundle["name"], bundle["tab"], bundle["reason"]) == (first.json()["proposal"], "map", "ses_deck", "asked for a map")
    assert (bundle["summary"], bundle["context"]) == (TEXTS["summary"], TEXTS["context"])
    assert bundle["tier"] == DECK_TIER_ID
    assert [entry["item"]["title"] for entry in bundle["entries"]] == ["Map screen", "Legend"]
    assert [step["title"] for step in bundle["entries"][0]["path"]] == ["Goal", "Project"] and bundle["entries"][0]["kind"] == "add"


def test_a_new_bundle_without_its_six_texts_is_refused_with_their_codes_and_nothing_is_kept(deck_env):
    ids = make_tree(deck_env)
    fields = {"level": "task", "parent_id": ids["project"], "title": "Map screen", "assignee": "me", "due": "2099-12-10", "done_condition": "it works"}
    bare = deck_env.client.post("/deck/proposals/personal/rows", json={"tab": "ses_deck", "proposal": "map", "reason": "asked for a map", "fields": fields})
    assert bare.status_code == 400 and _codes(bare) == ["proposal_summary_missing", "proposal_context_missing", "proposal_since_last_missing",
                                                          "proposal_now_state_missing", "proposal_if_passed_missing"]
    message = bare.json()["detail"]["message"]
    assert all(option in message for option in ("--summary", "--context", "--since-last", "--now", "--if-passed"))
    change = deck_env.client.post("/deck/proposals/personal/changes", json={"tab": "ses_deck", "item_id": ids["task"], "changes": {"title": "Renamed"}, "proposal": "rename"})
    assert change.status_code == 400 and _codes(change) == ["proposal_summary_missing", "proposal_reason_missing", "proposal_context_missing",
                                                              "proposal_since_last_missing", "proposal_now_state_missing", "proposal_if_passed_missing"]
    assert _proposals(deck_env) == []
    made = _row(deck_env, ids, "Map screen")
    assert made.status_code == 200
    again = deck_env.client.post("/deck/proposals/personal/rows", json={"tab": "ses_deck", "proposal": "map", "fields": {**fields, "title": "Legend"}})
    assert again.status_code == 200 and again.json()["proposal"] == made.json()["proposal"]


def test_a_child_tab_of_the_tier_puts_a_row_into_the_bundle_of_its_parent_and_both_read_and_take_it_back(deck_env):
    ids = make_tree(deck_env)
    child = add_child_tab(deck_env)
    first = _row(deck_env, ids, "Map screen")
    fields = {"level": "task", "parent_id": ids["project"], "title": "Legend", "assignee": "me", "due": "2099-12-10", "done_condition": "it works"}
    second = deck_env.client.post("/deck/proposals/personal/rows", json={"tab": child, "proposal": "map", "fields": fields})
    assert second.status_code == 200 and second.json()["proposal"] == first.json()["proposal"]
    (bundle,) = _proposals(deck_env)
    assert (bundle["tab"], bundle["tier"], len(bundle["entries"]), bundle["summary"]) == (child, DECK_TIER_ID, 2, TEXTS["summary"])
    for tab in ("ses_deck", child):
        mine = deck_env.client.get("/deck/proposals", params={"tab": tab}).json()["proposals"]
        assert [found["id"] for found in mine] == [bundle["id"]]
    assert deck_env.client.get("/deck/proposals", params={"tab": "ses_client"}).json()["proposals"] == []
    taken = deck_env.client.post(f"/deck/proposals/personal/{bundle['id']}/withdraw", json={"tab": "ses_deck"})
    assert taken.status_code == 200 and taken.json()["taken"] == 2


def test_a_change_is_shown_with_what_it_would_write_and_is_written_by_the_operators_decision_only(deck_env):
    ids = make_tree(deck_env)
    put = deck_env.client.post("/deck/proposals/personal/changes", json={
        "tab": "ses_deck", "item_id": ids["task"], "changes": {"title": "Renamed", "deadline": "2026-12-20", "deadline_with": "the client"}, "proposal": "rename", "reason": "clearer", **TEXTS})
    assert put.status_code == 200, put.text
    assert deck_env.client.get(f"/deck/items/personal/{ids['task']}", params={"tab": "ses_deck"}).json()["item"]["title"] == "Task"
    (bundle,) = _proposals(deck_env)
    (entry,) = bundle["entries"]
    assert entry["kind"] == "change" and entry["changes"]["title"] == {"from": "Task", "to": "Renamed"}
    assert entry["changes"]["deadline"] == {"from": None, "to": "2026-12-20"} and entry["cancel"] is None
    bare = deck_env.client.post("/deck/proposals/personal/changes", json={"tab": "ses_deck", "item_id": ids["task"], "changes": {"deadline": "2026-12-21"}})
    assert bare.status_code == 400 and "deadline_with_required" in bare.text
    decided = deck_env.screen.post(f"/deck/operator/proposals/personal/{bundle['id']}/decide")
    assert decided.status_code == 200 and (decided.json()["settled"], decided.json()["left"]) == (1, 0)
    assert deck_env.client.get(f"/deck/items/personal/{ids['task']}", params={"tab": "ses_deck"}).json()["item"]["title"] == "Renamed"
    assert _proposals(deck_env) == []


def test_the_operator_decides_a_whole_bundle_or_one_entry_at_a_time(deck_env):
    ids = make_tree(deck_env)
    first, second = _row(deck_env, ids, "First").json(), _row(deck_env, ids, "Second").json()
    (bundle,) = _proposals(deck_env)
    one = deck_env.screen.post(f"/deck/operator/proposals/personal/{bundle['id']}/entries/{bundle['entries'][0]['id']}/confirm")
    assert one.status_code == 200 and (one.json()["settled"], one.json()["left"]) == (1, 1)
    states = {row["title"]: row["state"] for row in deck_env.client.get("/deck/items", params={"tab": "ses_deck", "state": "all"}).json()["items"]}
    assert (states["First"], states["Second"]) == ("todo", "provisional")
    rest = deck_env.screen.post(f"/deck/operator/proposals/personal/{bundle['id']}/decide")
    assert (rest.json()["settled"], rest.json()["left"]) == (1, 0) and _proposals(deck_env) == []
    missing = deck_env.screen.post("/deck/operator/proposals/personal/9999/decide")
    assert _error(missing) == (400, "deck_refused") or missing.status_code == 404
    assert first["item"]["id"] != second["item"]["id"]


def test_a_decision_that_the_rules_refuse_writes_nothing_and_says_which_field_is_missing(deck_env):
    ids = make_tree(deck_env)
    _row(deck_env, ids, "Fine")
    assert _row(deck_env, ids, "Bare").status_code == 200
    made_before_the_rule(deck_env, "Bare", "assignee")
    (bundle,) = _proposals(deck_env)
    refused = deck_env.screen.post(f"/deck/operator/proposals/personal/{bundle['id']}/decide")
    assert refused.status_code == 400 and any(code.startswith("missing_field") for code in _codes(refused))
    assert [entry["item"]["state"] for entry in _proposals(deck_env)[0]["entries"]] == ["provisional", "provisional"]


def test_a_refused_decision_says_every_refused_row_and_entry_in_one_answer_and_leaves_the_codes_plain(deck_env):
    ids = make_tree(deck_env)
    _row(deck_env, ids, "Fine")
    for title in ("Bare one", "Bare two"):
        assert _row(deck_env, ids, title).status_code == 200
        made_before_the_rule(deck_env, title, "assignee")
    (bundle,) = _proposals(deck_env)
    bare = {entry["item"]["title"]: entry for entry in bundle["entries"] if entry["item"]["title"].startswith("Bare")}
    refused = deck_env.screen.post(f"/deck/operator/proposals/personal/{bundle['id']}/decide")
    detail = refused.json()["detail"]
    code = next(code for code in detail["params"]["codes"] if code.startswith("missing_field"))
    assert code in detail["params"]["codes"] and " (" not in code
    where = [f"personal#{entry['item']['id']} 項目 {entry['id']}" for entry in bare.values()]
    assert detail["params"]["rows"][code] == where
    assert f"{code} ({', '.join(where)})" in detail["message"] and "--entry <項目の番号>" in detail["message"]


def test_a_tab_takes_a_proposal_back_and_only_the_tab_that_put_it_forward(deck_env):
    ids = make_tree(deck_env)
    row = _row(deck_env, ids, "Map screen").json()
    bundle_id = row["proposal"]
    other = deck_env.client.post(f"/deck/proposals/personal/{bundle_id}/withdraw", json={"tab": "ses_client"})
    assert other.status_code in (403, 404), other.text
    mine = deck_env.client.get("/deck/proposals", params={"tab": "ses_deck"}).json()["proposals"]
    assert [bundle["id"] for bundle in mine] == [bundle_id]
    assert deck_env.client.get("/deck/proposals", params={"tab": "ses_client"}).json()["proposals"] == []
    taken = deck_env.client.post(f"/deck/proposals/personal/{bundle_id}/withdraw", json={"tab": "ses_deck"})
    assert taken.status_code == 200 and taken.json()["taken"] == 1 and _proposals(deck_env) == []


def test_what_a_tab_puts_forward_is_judged_by_the_guard_and_a_refused_text_keeps_nothing(deck_env):
    ids = make_tree(deck_env)
    deck_env.guard.answer(write={"refuse_containing": "SECRET", "reason": "names a boundary"})
    refused = _row(deck_env, ids, "About SECRET")
    assert _error(refused) == (403, "deck_refused")
    assert _proposals(deck_env) == []
    change = deck_env.client.post("/deck/proposals/personal/changes", json={
        "tab": "ses_deck", "item_id": ids["task"], "changes": {"title": "SECRET plan"}, "reason": "why"})
    assert _error(change) == (403, "deck_refused") and _proposals(deck_env) == []
    reason = deck_env.client.post("/deck/proposals/personal/changes", json={
        "tab": "ses_deck", "item_id": ids["task"], "changes": {"title": "Fine"}, "reason": "because of SECRET"})
    assert _error(reason) == (403, "deck_refused")


def test_a_provisional_row_the_operator_made_stands_in_a_bundle_of_no_proposal(deck_env):
    deck_env.screen.post("/deck/operator/items", json={"book": "personal", "fields": {"level": "goal", "title": "Mine", "state": "provisional"}})
    (bundle,) = _proposals(deck_env)
    assert (bundle["id"], bundle["tab"], [entry["id"] for entry in bundle["entries"]]) == (None, None, [None])


def _decide(deck_env, bundle: int, **body):
    return deck_env.client.post(f"/deck/proposals/personal/{bundle}/decide", json={"tab": "ses_deck", **body})


def _states(deck_env) -> dict[str, str]:
    rows = deck_env.client.get("/deck/items", params={"tab": "ses_deck", "state": "all"}).json()["items"]
    return {row["title"]: row["state"] for row in rows}


def test_a_tab_decides_its_own_proposal_only_on_the_operators_words_and_the_rows_are_confirmed(deck_env, monkeypatch):
    ids = make_tree(deck_env)
    first, second = _row(deck_env, ids, "First").json(), _row(deck_env, ids, "Second").json()
    bundle = first["proposal"]
    bare = _decide(deck_env, bundle)
    assert _error(bare) == (403, "deck_refused") and _codes(bare) == ["needs_approval:decide"]
    assert "提案を決めるのは操作者です" in bare.json()["detail"]["message"] and "--proposal" not in bare.json()["detail"]["message"]
    monkeypatch.setattr("backend.routes.deck.operator_quote_is_said", lambda tab, quote: quote == "go with the recommendations")
    elsewhere = _decide(deck_env, bundle, operator_quote="something nobody said")
    assert _error(elsewhere) == (409, "deck_refused") and _codes(elsewhere) == ["operator_quote_not_found"]
    assert _states(deck_env)["First"] == "provisional"
    decided = _decide(deck_env, bundle, operator_quote="go with the recommendations")
    assert decided.status_code == 200, decided.text
    assert (decided.json()["settled"], decided.json()["left"], decided.json()["told"]) == (2, 0, [])
    assert (_states(deck_env)["First"], _states(deck_env)["Second"]) == ("todo", "todo") and _proposals(deck_env) == []
    assert first["item"]["id"] != second["item"]["id"]


def test_a_tab_decides_on_the_operators_last_words_and_one_entry_at_a_time(deck_env, monkeypatch):
    ids = make_tree(deck_env)
    _row(deck_env, ids, "First")
    bundle = _row(deck_env, ids, "Second").json()["proposal"]
    (shown,) = _proposals(deck_env)
    monkeypatch.setattr("backend.routes.deck.operator_words_of", lambda tab: None)
    assert _codes(_decide(deck_env, bundle, operator_said=True)) == ["no_operator_words"]
    monkeypatch.setattr("backend.routes.deck.operator_words_of", lambda tab: "yes, the recommendations")
    one = deck_env.client.post(f"/deck/proposals/personal/{bundle}/entries/{shown['entries'][0]['id']}/confirm", json={"tab": "ses_deck", "operator_said": True})
    assert one.status_code == 200 and (one.json()["settled"], one.json()["left"]) == (1, 1)
    entry_without_words = deck_env.client.post(f"/deck/proposals/personal/{bundle}/entries/{shown['entries'][1]['id']}/confirm", json={"tab": "ses_deck"})
    assert _codes(entry_without_words) == ["needs_approval:decide"]
    assert (_states(deck_env)["First"], _states(deck_env)["Second"]) == ("todo", "provisional")
    missing = deck_env.client.post(f"/deck/proposals/personal/{bundle}/entries/9999/confirm", json={"tab": "ses_deck", "operator_said": True})
    assert _codes(missing) == ["not_found:proposal_entry"]
    assert _decide(deck_env, bundle, operator_said=True).json()["left"] == 0


def test_a_decision_on_the_operators_words_writes_the_recorded_changes_and_the_new_parent(deck_env, monkeypatch):
    ids = make_tree(deck_env)
    other = deck_env.screen.post("/deck/operator/items", json={"book": "personal", "fields": {
        "level": "project", "for_whom": "the team", "origin": "https://example.test/talk", "parent_id": ids["goal"], "title": "Other", "owner": "me", "deliverable": "x", "done_condition": "y", "purpose": "z", "start_planned": "2099-12-01", "due": "2099-12-25"}}).json()["item"]
    put = deck_env.client.post("/deck/proposals/personal/changes", json={
        "tab": "ses_deck", "item_id": ids["task"], "changes": {"title": "Renamed", "parent_id": other["id"]}, "proposal": "move", "reason": "belongs there", **TEXTS})
    assert put.status_code == 200, put.text
    monkeypatch.setattr("backend.routes.deck.operator_words_of", lambda tab: "go with it")
    assert _error(_decide(deck_env, put.json()["proposal"])) == (403, "deck_refused")
    decided = _decide(deck_env, put.json()["proposal"], operator_said=True)
    assert decided.status_code == 200 and (decided.json()["settled"], decided.json()["left"]) == (1, 0)
    row = deck_env.client.get(f"/deck/items/personal/{ids['task']}", params={"tab": "ses_deck"}).json()["item"]
    assert (row["title"], row["parent_id"]) == ("Renamed", other["id"])


def test_a_decision_the_rules_refuse_writes_nothing_even_on_the_operators_words(deck_env, monkeypatch):
    ids = make_tree(deck_env)
    _row(deck_env, ids, "Fine")
    bundle = _row(deck_env, ids, "Bare").json()["proposal"]
    made_before_the_rule(deck_env, "Bare", "assignee")
    monkeypatch.setattr("backend.routes.deck.operator_words_of", lambda tab: "go with it")
    refused = _decide(deck_env, bundle, operator_said=True)
    assert refused.status_code == 400 and any(code.startswith("missing_field") for code in _codes(refused))
    assert (_states(deck_env)["Fine"], _states(deck_env)["Bare"]) == ("provisional", "provisional")


def _bundle_as(deck_env, ids, tab: str, name: str, titles: list[str]) -> int:
    for title in titles:
        put = deck_env.client.post("/deck/proposals/personal/rows", json={"tab": tab, "proposal": name, "reason": "needs one", "summary": f"adds {name}", "context": "asked", "since_last": "last", "now_state": "now", "if_passed": "then", "fields": {
            "level": "task", "parent_id": ids["project"], "title": title, "assignee": "me", "owner": "me", "start_planned": "2099-12-01", "due": "2099-12-10", "done_condition": "it works"}})
        assert put.status_code == 200, put.text
    return put.json()["proposal"]


def _blank_summary(deck_env, *names: str) -> None:
    with sqlite3.connect(deck_env.root / "state" / "personal.sqlite") as connection:
        connection.executemany("UPDATE proposals SET summary = '' WHERE name = ?", [(name,) for name in names])


def _missing(deck_env, tab: str) -> list[dict]:
    return deck_env.client.get("/deck/mine", params={"tab": tab}).json()["missing_summary"]


def test_mine_lists_each_open_bundle_of_the_tier_with_no_summary_with_its_book_number_name_and_rows(deck_env):
    ids = make_tree(deck_env)
    blank = _bundle_as(deck_env, ids, "ses_deck", "map", ["Map screen", "Legend"])
    _bundle_as(deck_env, ids, "ses_deck", "scale", ["Scale"])
    child = add_child_tab(deck_env)
    also_blank = _bundle_as(deck_env, ids, child, "grid", ["Grid"])
    _blank_summary(deck_env, "map", "grid")
    assert _missing(deck_env, "ses_deck") == [{"book": "personal", "id": blank, "name": "map", "entry_count": 2},
                                              {"book": "personal", "id": also_blank, "name": "grid", "entry_count": 1}]
    assert _missing(deck_env, child) == _missing(deck_env, "ses_deck")


def test_mine_lists_nothing_for_a_tier_whose_bundles_all_have_a_summary(deck_env):
    ids = make_tree(deck_env)
    _bundle_as(deck_env, ids, "ses_deck", "map", ["Map screen"])
    assert _missing(deck_env, "ses_deck") == []
    assert _missing(deck_env, "ses_client") == []


def test_mine_leaves_out_the_bundles_with_no_summary_that_are_another_tiers(deck_env):
    ids = make_tree(deck_env)
    _bundle_as(deck_env, ids, "ses_client", "legend", ["Legend"])
    _bundle_as(deck_env, ids, "ses_deck", "map", ["Map screen"])
    _blank_summary(deck_env, "legend")
    assert _missing(deck_env, "ses_deck") == []
    assert [bundle["name"] for bundle in _missing(deck_env, "ses_client")] == ["legend"]


def test_mine_lists_a_bundle_with_no_summary_and_leaves_out_one_that_is_settled_or_taken_back(deck_env):
    ids = make_tree(deck_env)
    gone = _bundle_as(deck_env, ids, "ses_deck", "gone", ["Gone"])
    _bundle_as(deck_env, ids, "ses_deck", "map", ["Map screen"])
    _blank_summary(deck_env, "gone", "map")
    assert [bundle["name"] for bundle in _missing(deck_env, "ses_deck")] == ["gone", "map"]
    taken = deck_env.client.post(f"/deck/proposals/personal/{gone}/withdraw", json={"tab": "ses_deck"})
    assert taken.status_code == 200, taken.text
    assert [bundle["name"] for bundle in _missing(deck_env, "ses_deck")] == ["map"]


def _back(deck_env, ids: list[int], **more):
    body = {"tab": "ses_deck", "item_ids": ids, "proposal": "back", "reason": "the operator wants to look at each", "summary": "puts the rows back to provisional",
            "context": "the operator: put them all back", "since_last": "last", "now_state": "now", "if_passed": "then", **more}
    return deck_env.client.post("/deck/proposals/personal/provisional", json=body)


def test_a_tab_puts_rows_back_to_provisional_only_on_the_operators_words_and_the_screen_reads_the_bundle(deck_env, monkeypatch):
    ids = make_tree(deck_env)
    bare = _back(deck_env, [ids["task"]])
    assert _error(bare) == (403, "deck_refused") and _codes(bare) == ["needs_approval:back_to_provisional"]
    assert "仮へ戻すのは操作者の言葉が要ります" in bare.json()["detail"]["message"] and _states(deck_env)["Task"] == "todo"
    monkeypatch.setattr("backend.routes.deck.operator_quote_is_said", lambda tab, quote: quote == "put them all back")
    elsewhere = _back(deck_env, [ids["task"]], operator_quote="nobody said this")
    assert _error(elsewhere) == (409, "deck_refused") and _codes(elsewhere) == ["operator_quote_not_found"]
    moved = _back(deck_env, [ids["task"], ids["task"]], operator_quote="put them all back")
    assert moved.status_code == 200, moved.text
    assert (moved.json()["moved"], moved.json()["already"], moved.json()["kept"]) == ([ids["task"]], [], [])
    assert _states(deck_env)["Task"] == "provisional"
    (bundle,) = _proposals(deck_env)
    assert (bundle["id"], bundle["name"], [(entry["kind"], entry["back_to"]) for entry in bundle["entries"]]) == (moved.json()["proposal"], "back", [("add", "todo")])
    decided = _decide(deck_env, bundle["id"], operator_quote="put them all back")
    assert decided.status_code == 200 and _states(deck_env)["Task"] == "todo" and _proposals(deck_env) == []


def test_a_provisional_row_is_closed_in_its_state_without_the_operators_words_and_leaves_its_bundle(deck_env, monkeypatch):
    ids = make_tree(deck_env)
    monkeypatch.setattr("backend.routes.deck.operator_quote_is_said", lambda tab, quote: True)
    assert _back(deck_env, [ids["task"]], operator_quote="put them all back").status_code == 200
    (bundle,) = _proposals(deck_env)
    done = deck_env.client.post(f"/deck/items/personal/{ids['task']}/state", json={"tab": "ses_deck", "to": "done", "evidence": "shipped https://example.test/proof"})
    assert done.status_code == 200, done.text
    assert _states(deck_env)["Task"] == "done" and bundle["name"] == "back" and _proposals(deck_env) == []


def test_a_closed_row_refuses_the_whole_call_and_says_every_row_and_the_words(deck_env, monkeypatch):
    ids = make_tree(deck_env)
    monkeypatch.setattr("backend.routes.deck.operator_quote_is_said", lambda tab, quote: True)
    done = deck_env.client.post(f"/deck/items/personal/{ids['task']}/state", json={"tab": "ses_deck", "to": "done", "evidence": "shipped https://example.test/proof"})
    assert done.status_code == 200, done.text
    refused = _back(deck_env, [ids["task"], ids["project"]], operator_quote="put them all back")
    assert _codes(refused) == ["back_row_closed"] and refused.json()["detail"]["params"]["rows"] == {"back_row_closed": [f"personal#{ids['task']}"]}
    assert "済と取りやめの行は仮へ戻せません" in refused.json()["detail"]["message"] and _states(deck_env)["Project"] == "todo"
