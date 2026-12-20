"""Why a row is made and when it is done (unit 74, A and B): a purpose that says its row again is refused, a done condition that is only a form is refused, a project
has an origin and, in a book of a company, someone it is for, the proof of a task names a place; rows made before these rules are never refused for them and are listed to
their holder instead; a task and a request show the why of the row above; Deck writes the link to the conversation for a row made on the operator's words."""
from __future__ import annotations

import pytest

from backend.deck.doors.book_reader import read_rows
from backend.deck.refused import Refused
from backend.deck.rules.evidence_place import names_a_place
from backend.deck.rules.formal_done_condition import formal_pattern, is_formal
from backend.deck.rules.origin_link import conversation_link, with_conversation_origin
from backend.deck.rules.restated_purpose import OVERLAP_THRESHOLD, overlap_of, restated_by, restates
from backend.deck.rules.why_end_rules import done_problems, standing_problems, write_problems
from backend.deck.service import follow_service, item_service
from backend.deck.vocabulary import State
from backend.tests.deck.builders import ESTIMATES, HUMAN, build_tree, emptied, project, subtask, tab, task
from backend.tests.deck.deck_env import deck_env, make_tree  # noqa: F401

ALPHA = tab("alpha", "tab-alpha")
ALPHA_SAID = ALPHA.with_operator_said("make it, please")
PLACE = "https://example.test/proof"


def codes(call) -> list[str]:
    with pytest.raises(Refused) as caught:
        call()
    return list(caught.value.codes)


# --- the purpose that says its row again ---


def test_a_purpose_that_is_the_title_or_holds_it_or_shares_most_of_its_pieces_says_it_again() -> None:
    assert restates("個人と会社の 2 つの口座で器を回す", "個人と会社の 2 つの口座で器を回す")
    assert restates("器を回す", "個人と会社の 2 つの口座で器を回す。") is False
    assert restates("個人と会社の 2 つの口座で器を回す。", "個人と会社の 2 つの口座で器を回す")
    assert overlap_of("abc", "") == 0.0 and not restates(None, "x") and not restates("x", None)


def test_a_purpose_that_gives_a_reason_is_not_a_restatement_of_what_the_row_says() -> None:
    row = project(title="番人が通しすぎる呼び出しの穴を塞ぐ", purpose="IT セキュリティ: 番人と鍵で境界を守り続ける", deliverable="中のタスクの直しが入っている",
                  done_condition="中のタスクが全部済 (PR が merge・配備され、 止める見本つきの試験が緑)")
    assert restated_by(row) == []
    assert 0 < OVERLAP_THRESHOLD < 1


def test_a_project_is_refused_a_purpose_that_only_says_its_condition_and_a_changed_title_judges_the_purpose_again(database) -> None:
    goal = build_tree(database)["goal"]
    again = project(parent_id=goal, title="Ship the repo", purpose="Ship the repo", deliverable="a repo", done_condition="merged")
    assert codes(lambda: item_service.create_item(database, ALPHA_SAID, again)) == ["purpose_restates:title"]
    made = item_service.create_item(database, ALPHA_SAID, project(parent_id=goal, title="Ship the repo", purpose="the team cannot work without it"))
    assert codes(lambda: item_service.update_item(database, ALPHA_SAID, made.id, {"title": "the team cannot work without it"})) == ["purpose_restates:title"]


# --- the done condition that is only a form ---


def test_the_formal_sentences_are_the_lines_of_the_file_and_only_they_make_a_condition_formal() -> None:
    assert formal_pattern().search("操作者が済と言う")
    for text in ("tanaka が済と言う", "操作者が済と言う。", "上長か操作者が済と言う", "お客さんが確認する", "中のタスクが全部済", "下の行が全部済", "完了する", "終わる", "済む", "対応する", "決まる", "済になる"):
        assert is_formal(text), text
    for text in ("中のタスクが全部済 (PR が merge・配備され、 止める見本つきの試験が緑)", "PR が merge され本番に載る", "操作者が README を読んで済と言う", "PR が merge され、 本番に載り、 操作者が済と言う", "", None, "常設 (閉じない)"):
        assert not is_formal(text), text


def test_a_done_condition_that_is_only_a_form_is_refused_when_it_is_written_and_not_when_another_field_is(database) -> None:
    tree = build_tree(database)
    assert codes(lambda: item_service.create_item(database, ALPHA, task(parent_id=tree["project"], done_condition="操作者が済と言う", **ESTIMATES))) == ["done_condition_formal"]
    assert codes(lambda: item_service.update_item(database, ALPHA, tree["task"], {"done_condition": "下のタスクが全部済"})) == ["done_condition_formal"]
    fine = item_service.update_item(database, ALPHA, tree["task"], {"done_condition": "the README is on the main branch and the team has read it"})
    assert fine.item.done_condition.startswith("the README")
    with database.transaction() as connection:
        connection.execute("UPDATE items SET done_condition = ? WHERE id = ?", ("完了する", tree["task"]))
    assert item_service.update_item(database, ALPHA, tree["task"], {"next_step": "write it"}).item.next_step == "write it"
    assert standing_problems(task(done_condition="完了する"), company_book=False) == ["done_condition_formal"]


# --- the proof of a done ---


def test_a_proof_names_a_place_when_it_holds_a_url_a_path_a_commit_or_a_pull_request() -> None:
    for text in ("https://github.com/x/y/pull/1", "backend/deck/item.py", "~/agent-platform/plans/a.md", "/tmp/a.txt", "commit 89af0a9", "PR 730", "client #730", "PR#12", "pull/9"):
        assert names_a_place(text), text
    for text in ("done", "終わった", "and/or", "a/b", "personal#12", "I did it", "", None):
        assert not names_a_place(text), text


def test_a_task_is_done_only_with_a_proof_that_names_a_place_and_a_request_is_not_asked(database) -> None:
    tree = build_tree(database)
    wanted = task()
    assert done_problems(wanted, "done") == ["evidence_without_place"] and done_problems(wanted, PLACE) == [] and done_problems(wanted, None) == []
    item_service.update_item(database, ALPHA, tree["task"], {"actual_head_pct": 0.1, "actual_children_pct": 0.1, "actual_hours": 1})
    assert codes(lambda: item_service.move_state(database, ALPHA, tree["task"], State.DONE, evidence="finished")) == ["evidence_without_place"]
    assert item_service.move_state(database, ALPHA, tree["task"], State.DONE, evidence=f"merged {PLACE}").item.state is State.DONE


# --- the origin and whom it is for ---


def test_a_project_is_made_with_an_origin_and_in_a_book_of_a_company_with_whom_it_is_for(database) -> None:
    goal = build_tree(database)["goal"]
    assert codes(lambda: item_service.create_item(database, ALPHA_SAID, project(parent_id=goal, origin=None))) == ["missing_field:origin"]
    assert write_problems(None, project(origin=PLACE, for_whom=None), company_book=True) == ["missing_field:for_whom"]
    assert write_problems(None, project(origin=PLACE, for_whom="the lead"), company_book=True) == []
    assert write_problems(None, project(origin=PLACE), company_book=False) == []
    assert write_problems(None, project(origin=None, permanent_key="standing"), company_book=True) == []


def test_a_project_made_before_the_rules_is_not_refused_for_what_it_lacks_and_is_listed_to_its_holder(database) -> None:
    tree = build_tree(database)
    emptied(database, tree["project"], "origin")
    assert item_service.update_item(database, ALPHA, tree["project"], {"deliverable": "a repo, tagged"}).item.deliverable == "a repo, tagged"
    found = {row.item.id: row.codes for row in follow_service.rows_off_the_rules(database)}
    assert found[tree["project"]] == ("missing_field:origin",)
    assert codes(lambda: item_service.update_item(database, ALPHA, tree["project"], {"origin": ""})) == ["missing_field:origin"]
    assert item_service.update_item(database, ALPHA, tree["project"], {"origin": PLACE}).item.origin == PLACE
    assert tree["project"] not in {row.item.id for row in follow_service.rows_off_the_rules(database)}


# --- what is shown of the why ---


def test_a_task_and_a_request_show_the_why_of_the_row_above_and_say_so_and_the_operators_own_book_shows_the_operator(database) -> None:
    tree = build_tree(database)
    item_service.update_item(database, HUMAN, tree["project"], {"for_whom": "the lead"})
    request = item_service.create_item(database, ALPHA, subtask(parent_id=tree["task"], title="ask", assignee="alpha", done_condition="done by Beta")).id
    rows = {row["id"]: row["why"] for row in read_rows(database, "personal")}
    assert rows[tree["project"]]["origin"] == "https://example.test/meeting/1" and rows[tree["project"]]["from_above"] == []
    assert rows[tree["task"]] == {"origin": "https://example.test/meeting/1", "purpose": "to ship", "for_whom": "the lead",
                                  "from_above": ["origin", "purpose", "for_whom"], "for_whom_is_operator": False}
    assert rows[request]["from_above"] == ["origin", "purpose", "for_whom"]
    item_service.update_item(database, ALPHA, tree["task"], {"purpose": "so that the plan has a reader"})
    assert {row["id"]: row["why"] for row in read_rows(database, "personal")}[tree["task"]]["from_above"] == ["origin", "for_whom"]
    own = build_tree(database)
    assert {row["id"]: row["why"] for row in read_rows(database, "personal")}[own["project"]]["for_whom_is_operator"] is True


# --- the link Deck writes for a row made on the operator's words ---


def test_the_link_is_the_one_that_opens_the_conversation_with_the_time_after_it() -> None:
    assert conversation_link("ses_a", "2026-12-21T03:36:00+09:00") == "/?ses=ses_a&at=2026-12-21T03:36:00%2B09:00"
    said = with_conversation_origin({"title": "t"}, "ses_a", "2026-12-21T03:36:00+09:00", operator_words=True)
    assert said["origin"].startswith("/?ses=ses_a&at=")
    assert "origin" not in with_conversation_origin({"title": "t"}, "ses_a", "2026-12-21T03:36:00+09:00", operator_words=False)
    assert with_conversation_origin({"origin": "https://meet/1", "request_text": "x"}, "ses_a", "t", operator_words=True)["origin"] == "https://meet/1"
    assert with_conversation_origin({"request_text": "go"}, "ses_a", "t", operator_words=False)["origin"].startswith("/?ses=ses_a")


def test_the_door_gives_a_row_made_on_the_operators_words_the_link_and_asks_a_tab_with_no_words_for_an_origin(deck_env) -> None:
    goal = deck_env.screen.post("/deck/operator/items", json={"book": "personal", "fields": {
        "level": "goal", "title": "Goal", "deadline": "2099-12-31", "deadline_with": "the operator", "due": "2099-12-28", "done_condition": "shipped"}}).json()["item"]["id"]
    fields = {"level": "project", "parent_id": goal, "title": "Second", "owner": "me", "deliverable": "a repo", "done_condition": "merged and in use by the team",
              "purpose": "the team has no place to look today", "start_planned": "2099-12-01", "due": "2099-12-25"}
    bare = deck_env.client.post("/deck/items", json={"tab": "ses_deck", "book": "personal", "operator_said": False, "fields": fields})
    assert bare.status_code == 403
    made = deck_env.client.post("/deck/items", json={"tab": "ses_deck", "book": "personal", "operator_said": True, "fields": fields})
    assert made.status_code == 200, made.text
    row = made.json()["item"]
    assert row["origin"].startswith("/?ses=ses_deck&at=") and row["why"]["origin"] == row["origin"]
    request = deck_env.client.post("/deck/items", json={"tab": "ses_deck", "book": "personal", "operator_said": True, "fields": {
        **fields, "title": "Third", "request_text": "make a third one", "origin": "https://example.test/thread/9"}})
    assert request.json()["item"]["origin"] == "https://example.test/thread/9"


# --- the refusals are for a tab's writes, not for the operator's own ---


def test_what_the_operator_writes_on_the_screen_is_never_refused_for_these_rules(deck_env) -> None:
    ids = make_tree(deck_env)
    done = deck_env.screen.post(f"/deck/operator/items/personal/{ids['task']}/state", json={"to": "done", "evidence": "やった"})
    assert done.status_code == 200, done.text
    assert done.json()["item"]["state"] == "done" and done.json()["item"]["done_evidence"] == "やった"
    edited = deck_env.screen.patch(f"/deck/operator/items/personal/{ids['project']}", json={"changes": {"done_condition": "完了", "purpose": "to ship"}})
    assert edited.status_code == 200, edited.text
    assert edited.json()["item"]["done_condition"] == "完了"
    made = deck_env.screen.post("/deck/operator/items", json={"book": "personal", "fields": {
        "level": "project", "parent_id": ids["goal"], "title": "By hand", "owner": "me", "deliverable": "a repo", "done_condition": "終わる",
        "purpose": "By hand", "start_planned": "2099-12-01", "due": "2099-12-25"}})
    assert made.status_code == 200, made.text
    tab_write = deck_env.client.patch(f"/deck/items/personal/{ids['project']}", json={"tab": "ses_deck", "operator_said": True, "changes": {"done_condition": "完了する"}})
    assert tab_write.status_code == 400 and "done_condition_formal" in tab_write.json()["detail"]["params"]["codes"]
