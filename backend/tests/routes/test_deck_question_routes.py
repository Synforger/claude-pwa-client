"""A question of the operator's kept on a task: `POST /deck/items/{book}/{item}/ask` makes the task wait on the operator, "your turn" lists it next to the
requests made for them before questions moved to the task, the operator's answer (and a tab's, with the operator's words) puts the task back to doing,
and the question and its answer are in the record and in the task's `log.md`."""
from __future__ import annotations

from backend.deck.doors import tier_folders
from backend.tests.deck.builders import asked_form
from backend.tests.deck.deck_env import ask_decision, deck_env, make_tree, wait_for  # noqa: F401

ASK = {"question": "Which one?", "recommendation": "A", "candidates": ["A", "B"], "due": "2099-12-01", **asked_form(["A", "B"])}


def _ask(env, task: int, *, tab: str = "ses_deck", **more):
    return env.client.post(f"/deck/items/personal/{task}/ask", json={"tab": tab, **ASK, **more})


def _error(response) -> tuple[int, str]:
    return response.status_code, response.json()["detail"]["code"]


def _codes(response) -> list[str]:
    return response.json()["detail"]["params"]["codes"]


def _item(env, task: int) -> dict:
    return env.client.get(f"/deck/items/personal/{task}", params={"tab": "ses_deck"}).json()["item"]


def test_a_question_makes_the_task_wait_on_the_operator_and_makes_no_row(deck_env):
    ids = make_tree(deck_env)
    before = deck_env.client.get("/deck/items", params={"tab": "ses_deck", "state": "all"}).json()["items"]
    asked = _ask(deck_env, ids["task"], conclusion="Pick one", needs_human=True)
    assert asked.status_code == 200
    row = asked.json()["item"]
    assert (row["state"], row["waiting_on"], row["wait_condition"], row["counterpart_tab"]) == ("waiting", "operator", "Which one?", "ses_deck")
    assert (row["recommendation"], row["candidates"], row["conclusion"], row["needs_human"]) == ("A", ["A", "B"], "Pick one", True)
    assert (row["question_due"], row["due"]) == ("2099-12-01", "2099-12-20")
    assert len(deck_env.client.get("/deck/items", params={"tab": "ses_deck", "state": "all"}).json()["items"]) == len(before)
    record = deck_env.client.get(f"/deck/items/personal/{ids['task']}/record", params={"tab": "ses_deck"}).json()["events"]
    written = {name for event in record for name in event["payload"] if event["kind"] == "fields_changed"}
    assert {"waiting_on", "wait_condition", "recommendation", "candidates", "counterpart_tab", "question_due"} <= written
    assert any(event["kind"] == "state_changed" and event["payload"] == {"from": "todo", "to": "waiting"} for event in record)


def test_a_question_is_refused_under_a_row_that_is_not_a_task_and_a_second_one_while_the_first_waits(deck_env):
    ids = make_tree(deck_env)
    for level in ("goal", "project"):
        assert (_error(_ask(deck_env, ids[level])), _codes(_ask(deck_env, ids[level]))) == ((409, "deck_refused"), ["ask_under_not_task"])
    request = ask_decision(deck_env, {"title": "Old", "due": "2099-12-01", "recommendation": "a", "candidates": ["a"], "done_condition": "x"},
                           under=ids["task"]).json()["item"]["id"]
    assert _codes(_ask(deck_env, request)) == ["ask_under_not_task"]
    assert _ask(deck_env, ids["task"]).status_code == 200
    again = _ask(deck_env, ids["task"], question="Again?")
    assert _error(again) == (409, "deck_refused") and _codes(again) == ["already_asking"]
    assert _item(deck_env, ids["task"])["wait_condition"] == "Which one?"


def test_a_question_without_what_it_holds_is_refused_and_nothing_is_written(deck_env):
    ids = make_tree(deck_env)
    bare = deck_env.client.post(f"/deck/items/personal/{ids['task']}/ask", json={
        "tab": "ses_deck", "question": "Which?", "recommendation": "", "candidates": [], "due": ""})
    assert sorted(_codes(bare)) == ["missing_field:candidates", "missing_field:conclusion", "missing_field:due", "missing_field:now_state", "missing_field:outcomes",
                                    "missing_field:recommendation", "missing_field:since_last"]
    assert _codes(_ask(deck_env, ids["task"], due="soon")) == ["invalid_date:question_due"]
    assert _item(deck_env, ids["task"])["state"] == "todo"


def test_your_turn_lists_the_question_of_a_task_with_its_day_beside_a_request_and_the_old_form_is_not_moved(deck_env):
    ids = make_tree(deck_env)
    request = ask_decision(deck_env, {"title": "Old form", "due": "2099-12-05", "recommendation": "a", "candidates": ["a", "b"], "done_condition": "x"},
                           under=ids["task"]).json()["item"]["id"]
    _ask(deck_env, make_task(deck_env, ids), due="2099-12-02")
    turn = deck_env.screen.get("/deck/operator/your-turn").json()
    rows = {entry["item"]["id"]: entry for entry in turn["open"]}
    assert request in rows and turn["count"] == 2
    (asked,) = [entry for entry in turn["open"] if entry["item"]["level"] == "task"]
    assert asked["item"]["wait_condition"] == "Which one?" and [step["title"] for step in asked["path"]] == ["Goal", "Project"]
    assert asked["order_key"][3] == "2099-12-02" and rows[request]["order_key"][3] == "2099-12-05"
    assert _item(deck_env, request)["level"] == "subtask"


def make_task(env, ids: dict[str, int]) -> int:
    """A second task of the project, so that a question and a request stand under different tasks."""
    return env.client.post("/deck/items", json={"tab": "ses_deck", "book": "personal", "fields": {
        "level": "task", "parent_id": ids["project"], "title": "Other", "assignee": "me", "done_condition": "x",
        "start_planned": "2099-12-01", "due": "2099-12-20"}}).json()["item"]["id"]


def test_the_operator_answers_with_the_recommendation_and_the_task_goes_back_to_doing_and_stays_among_the_answered(deck_env):
    ids = make_tree(deck_env)
    _ask(deck_env, ids["task"])
    answered = deck_env.screen.post("/deck/operator/answer", json={"book": "personal", "item_id": ids["task"], "recommend": True})
    assert answered.status_code == 200 and answered.json()["told"] == ["ses_deck"]
    row = answered.json()["item"]
    assert (row["state"], row["answer"], row["waiting_on"], row["wait_condition"], row["question_due"], row["needs_human"]) == (
        "doing", "A", None, None, None, False)
    assert (row["recommendation"], row["candidates"]) == ("A", ["A", "B"])
    turn = deck_env.screen.get("/deck/operator/your-turn").json()
    assert turn["open"] == [] and [entry["item"]["id"] for entry in turn["answered"]] == [ids["task"]]
    assert wait_for(lambda: deck_env.typed)
    (tab, text), = deck_env.typed
    assert tab == "ses_deck" and 'kind="answered"' in text and f'item="{ids["task"]}"' in text
    record = deck_env.client.get(f"/deck/items/personal/{ids['task']}/record", params={"tab": "ses_deck"}).json()["events"]
    assert any(event["kind"] == "answered" and event["writer_kind"] == "human" for event in record)
    assert any(event["kind"] == "state_changed" and event["payload"] == {"from": "waiting", "to": "doing"} for event in record)


def test_a_task_that_asks_nothing_is_not_answered_and_a_second_question_empties_the_first_answer(deck_env):
    ids = make_tree(deck_env)
    refused = deck_env.screen.post("/deck/operator/answer", json={"book": "personal", "item_id": ids["task"], "text": "x"})
    assert refused.status_code == 409 and "not_the_operators" in _codes(refused)
    _ask(deck_env, ids["task"])
    deck_env.screen.post("/deck/operator/answer", json={"book": "personal", "item_id": ids["task"], "text": "B"})
    assert _ask(deck_env, ids["task"], question="And then?").status_code == 200
    row = _item(deck_env, ids["task"])
    assert (row["state"], row["answer"], row["wait_condition"]) == ("waiting", None, "And then?")
    turn = deck_env.screen.get("/deck/operator/your-turn").json()
    assert [entry["item"]["id"] for entry in turn["open"]] == [ids["task"]] and turn["answered"] == []


def test_a_question_asked_again_without_the_flag_still_wants_a_human_until_a_human_has_answered(deck_env, monkeypatch):
    ids = make_tree(deck_env)
    monkeypatch.setattr("backend.routes.deck.operator_quote_is_said", lambda tab, quote: quote == "no, keep it")
    row = f"/deck/items/personal/{ids['task']}"
    _ask(deck_env, ids["task"], needs_human=True)
    assert deck_env.client.patch(row, json={"tab": "ses_deck", "changes": {"waiting_on": None}}).status_code == 200
    _ask(deck_env, ids["task"])
    assert _item(deck_env, ids["task"])["needs_human"] is True
    refused = deck_env.client.post(f"{row}/answer", json={"tab": "ses_deck", "answer": "no"})
    assert _error(refused) == (403, "deck_refused") and "human_answer_required" in _codes(refused)
    assert deck_env.client.post(f"{row}/answer", json={"tab": "ses_deck", "answer": "no", "operator_quote": "no, keep it"}).status_code == 200
    _ask(deck_env, ids["task"])
    assert _item(deck_env, ids["task"])["needs_human"] is False


def test_the_tab_that_asked_writes_the_answer_the_operator_gave_it_and_a_human_only_question_wants_their_words(deck_env, monkeypatch):
    ids = make_tree(deck_env)
    monkeypatch.setattr("backend.routes.deck.operator_words_of", lambda tab: "tidy the notes")
    monkeypatch.setattr("backend.routes.deck.operator_quote_is_said", lambda tab, quote: quote == "no, keep it")
    _ask(deck_env, ids["task"], needs_human=True)
    answer = f"/deck/items/personal/{ids['task']}/answer"
    refused = deck_env.client.post(answer, json={"tab": "ses_deck", "answer": "no"})
    assert _error(refused) == (403, "deck_refused") and "human_answer_required" in _codes(refused)
    unrelated = deck_env.client.post(answer, json={"tab": "ses_deck", "answer": "no", "operator_said": True})
    assert _error(unrelated) == (403, "deck_refused") and "human_answer_required" in _codes(unrelated)
    row = _item(deck_env, ids["task"])
    assert (row["state"], row["answer"], row["needs_human"]) == ("waiting", None, True)
    unsaid = deck_env.client.post(answer, json={"tab": "ses_deck", "answer": "no", "operator_quote": "yes, drop it"})
    assert _error(unsaid) == (409, "deck_refused") and _codes(unsaid) == ["operator_quote_not_found"]
    done = deck_env.client.post(answer, json={"tab": "ses_deck", "answer": "no", "operator_quote": "no, keep it"})
    assert done.status_code == 200 and done.json()["item"]["state"] == "doing" and done.json()["item"]["needs_human"] is False
    record = deck_env.client.get(f"/deck/items/personal/{ids['task']}/record", params={"tab": "ses_deck"}).json()["events"]
    assert any(event["kind"] == "answered" and event["payload"].get("operator_said") == "no, keep it" for event in record)
    assert _error(deck_env.client.post(answer, json={"tab": "ses_deck", "answer": "again"})) == (409, "deck_refused")


def test_a_tab_that_neither_asked_nor_holds_the_task_cannot_write_the_answer(deck_env):
    ids = make_tree(deck_env)
    _ask(deck_env, ids["task"])
    other = deck_env.client.post(f"/deck/items/personal/{ids['task']}/answer", json={"tab": "ses_client", "answer": "A"})
    assert _error(other) == (403, "deck_refused") and "not_the_asker" in _codes(other)


def test_the_answer_goes_into_the_log_of_a_task_that_has_a_folder(deck_env, monkeypatch):
    folder = deck_env.root / "agents" / "agent_a"
    (folder / "tiers/AP/tiers/Deck").mkdir(parents=True)
    monkeypatch.setattr(tier_folders, "tier_agents", lambda: {"agent_a": {"cwd": str(folder)}})
    ids = make_tree(deck_env)
    _ask(deck_env, ids["task"])
    without = deck_env.client.post(f"/deck/items/personal/{ids['task']}/answer", json={"tab": "ses_deck", "answer": "A"})
    assert without.json()["log_written"] is False
    _ask(deck_env, ids["task"], question="Then?")
    deck_env.client.post(f"/deck/items/personal/{ids['task']}/work", json={"tab": "ses_deck"})
    done = deck_env.client.post(f"/deck/items/personal/{ids['task']}/answer", json={"tab": "ses_deck", "answer": "B"})
    assert done.json()["log_written"] is True
    (log,) = list(folder.rglob("log.md"))
    assert "問い: Then? / 答え: B" in log.read_text()


def test_a_question_that_names_a_row_or_a_commit_is_refused_in_the_words_the_tab_reads_and_nothing_is_written(deck_env):
    ids = make_tree(deck_env)
    refused = _ask(deck_env, ids["task"], since_last="You said yes to personal#87 and 89af0a9 went in.")
    assert (_error(refused), _codes(refused)) == ((400, "deck_refused"), ["unreadable_words:since_last:personal#87,89af0a9"])
    message = refused.json()["detail"]["message"]
    assert "since_last の『personal#87,89af0a9』" in message and "普通の文で書き直して" in message
    short = _ask(deck_env, ids["task"], outcomes=["A goes ahead."])
    assert _codes(short) == ["outcomes_per_candidate:1/2"]
    assert _item(deck_env, ids["task"])["state"] == "todo"


def test_a_question_is_kept_with_its_form_and_written_again_with_rewrite_by_its_asker_only(deck_env):
    ids = make_tree(deck_env)
    row = _ask(deck_env, ids["task"]).json()["item"]
    assert (row["since_last"], row["now_state"], row["outcomes"]) == (ASK["since_last"], ASK["now_state"], ASK["outcomes"])
    assert _codes(_ask(deck_env, ids["task"])) == ["already_asking"]
    assert _codes(_ask(deck_env, ids["task"], tab="ses_client", rewrite=True))[0] == "not_the_asker"
    again = _ask(deck_env, ids["task"], rewrite=True, since_last="It waited since Wednesday.")
    assert again.status_code == 200 and again.json()["item"]["since_last"] == "It waited since Wednesday."
    assert deck_env.client.post(f"/deck/items/personal/{ids['goal']}/ask", json={"tab": "ses_deck", **ASK, "rewrite": True}).status_code == 409


def test_an_answer_with_operator_does_makes_the_do_under_the_task_in_the_same_write_and_refuses_both_when_the_do_is_bare(deck_env, monkeypatch):
    ids = make_tree(deck_env)
    monkeypatch.setattr("backend.routes.deck.operator_words_of", lambda tab: "I will do it at home")
    _ask(deck_env, ids["task"])
    answer = f"/deck/items/personal/{ids['task']}/answer"
    bare = deck_env.client.post(answer, json={"tab": "ses_deck", "answer": "at home", "operator_said": True, "operator_does": "Make the key again"})
    assert _error(bare) == (400, "deck_refused") and sorted(_codes(bare)) == ["missing_field:done_condition", "missing_field:due"]
    assert _item(deck_env, ids["task"])["state"] == "waiting"
    made = deck_env.client.post(answer, json={"tab": "ses_deck", "answer": "at home", "operator_said": True, "operator_does": "Make the key again",
                                              "does_due": "2099-12-05", "does_done_condition": "The key works"})
    assert made.status_code == 200 and made.json()["item"]["state"] == "doing"
    turn = deck_env.screen.get("/deck/operator/your-turn").json()
    ((entry),) = turn["open"]
    assert (entry["kind"], entry["item"]["title"], entry["item"]["counterpart_tab"], entry["item"]["recommendation"]) == ("do", "Make the key again", "ses_deck", None)
    assert [row["title"] for row in turn["answered"][0]["dos"]] == ["Make the key again"]


def test_a_request_for_the_operator_made_by_a_tab_with_a_recommendation_or_candidates_is_refused_as_a_question_and_a_do_is_closed_on_their_words(deck_env, monkeypatch):
    ids = make_tree(deck_env)
    fields = {"level": "subtask", "parent_id": ids["task"], "title": "Make the key", "assignee": "operator", "due": "2099-12-01", "done_condition": "The key works"}
    refused = deck_env.client.post("/deck/items", json={"tab": "ses_deck", "book": "personal", "fields": {**fields, "recommendation": "yes", "candidates": ["yes", "no"]}})
    assert _error(refused) == (400, "deck_refused") and _codes(refused) == ["operator_request_is_a_do"]
    row = deck_env.client.post("/deck/items", json={"tab": "ses_deck", "book": "personal", "fields": fields}).json()["item"]["id"]
    state = f"/deck/items/personal/{row}/state"
    bare = deck_env.client.post(state, json={"tab": "ses_deck", "to": "done"})
    assert _error(bare) == (403, "deck_refused") and _codes(bare) == ["operator_words_required:do"]
    monkeypatch.setattr("backend.routes.deck.operator_words_of", lambda tab: "I did it")
    closed = deck_env.client.post(state, json={"tab": "ses_deck", "to": "done", "operator_said": True})
    assert closed.status_code == 200 and closed.json()["item"]["state"] == "done"


def test_the_screen_reads_the_history_of_the_questions_of_a_row_the_newest_first(deck_env):
    ids = make_tree(deck_env)
    _ask(deck_env, ids["task"])
    deck_env.screen.post("/deck/operator/answer", json={"book": "personal", "item_id": ids["task"], "recommend": True})
    _ask(deck_env, ids["task"], question="Which size?")
    read = deck_env.screen.get(f"/deck/operator/items/personal/{ids['task']}/questions")
    assert read.status_code == 200
    asked = read.json()["questions"]
    assert [(question["title"], question["answer"]) for question in asked] == [("Which size?", None), ("Which one?", "A")]
    assert (asked[1]["candidates"], asked[1]["answered_by"], asked[1]["asked_by"]) == (["A", "B"], "operator", "ses_deck")
    assert deck_env.screen.get("/deck/operator/items/personal/999999/questions").status_code == 404
    assert deck_env.screen.get(f"/deck/operator/items/nowhere/{ids['task']}/questions").status_code == 404
