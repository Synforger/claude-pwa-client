"""`tabs deck`: the words it takes and the call each makes, what it prints, and the command run against the real doors of the
backend (a test client stands in for the connection), so that the words and the doors cannot drift apart."""
from __future__ import annotations

import json
import sqlite3

import pytest

from backend.cli import deck
from backend.cli.deck_plan import BadWords, plan_of
from backend.cli.deck_text import MARK_WORDS, one_text, row_line, waiting_rows_text
from backend.deck.vocabulary import Mark
from backend.tests.deck.deck_env import CLIENT_TIER_ID, deck_env, holding_project, made_before_the_rule, make_tree, wait_for  # noqa: F401


def test_check_writes_the_check_of_a_request_on_add_and_set_and_stays_a_switch_of_proposals() -> None:
    added = plan_of("add", ["subtask", "Stop the VM", "--assignee", "operator", "--check", "vm_stopped Windows11"], "ses_a", "conv-1")
    assert added.body["fields"]["done_check"] == "vm_stopped Windows11" and "check" not in added.body["fields"]
    changed = plan_of("set", ["5", "--check", "port_closed 8443"], "ses_a", "conv-1")
    assert (changed.method, changed.body["changes"]) == ("PATCH", {"done_check": "port_closed 8443"})
    assert plan_of("proposals", ["--check"], "ses_a", None).path.endswith("&check=1")
    with pytest.raises(BadWords):
        plan_of("set", ["5", "--done-check", "port_closed 8443"], "ses_a", "conv-1")


def test_every_mark_of_deck_has_its_words() -> None:
    assert set(MARK_WORDS) == {mark.value for mark in Mark}


def test_the_words_make_the_call_the_doors_expect() -> None:
    def plan(*words: str):
        made = plan_of(words[0], list(words[1:]), "ses_a", "conv-1")
        return made.method, made.path, made.body

    assert plan("mine", "--book", "a,b") == ("GET", "/deck/mine?tab=ses_a&book=a%2Cb", None)
    assert plan("show", "7", "--book", "company") == ("GET", "/deck/items/company/7?tab=ses_a", None)
    assert plan("add", "task", "Title", "--parent", "3", "--assignee", "me", "--candidates", "a,b", "--needs-human", "--due", "2026-12-20") == (
        "POST", "/deck/items", {"tab": "ses_a", "fields": {"level": "task", "title": "Title", "parent_id": 3, "assignee": "me",
                                                          "candidates": ["a", "b"], "needs_human": True, "due": "2026-12-20"}})
    assert plan("add", "task", "T", "--source", "list:12:3", "--at", "2026-11-01T00:00:00+09:00", "--book", "personal")[2] == {
        "tab": "ses_a", "source": "list:12:3", "at": "2026-11-01T00:00:00+09:00", "book": "personal",
        "fields": {"level": "task", "title": "T"}}
    assert plan("done", "5", "--evidence", "a commit https://example.test/proof")[1:] == ("/deck/items/{book}/5/state", {"tab": "ses_a", "to": "done", "evidence": "a commit https://example.test/proof"})
    assert plan("cancel", "5", "--reason", "gone")[2] == {"tab": "ses_a", "to": "cancelled", "reason": "gone"}
    assert plan("start", "5")[2] == {"tab": "ses_a", "session_id": "conv-1"}
    assert plan("actual", "5", "--head-pct", "1.5", "--hours", "2")[2] == {"tab": "ses_a", "head_pct": 1.5, "hours": 2.0}
    assert plan_of("start", ["5"], "ses_a", "conv-1").first is None and plan_of("done", ["5"], "ses_a", None).first is None
    assert plan("link", "3", "depends", "4")[2] == {"tab": "ses_a", "item_id": 3, "kind": "depends", "other_id": 4}
    assert plan("link", "3", "depends", "--external", "shared")[2]["external_db"] == "shared"
    assert plan("reorder", "root", "2", "1")[2] == {"tab": "ses_a", "parent_id": None, "ids": [2, 1]}
    assert plan("unlabel", "3", "a b")[:2] == ("DELETE", "/deck/items/{book}/3/labels/a%20b?tab=ses_a")
    assert plan("labels", "--book", "personal") == ("GET", "/deck/labels?tab=ses_a&book=personal", None)
    assert plan("labels", "add", "backend", "--note", "the services", "--on", "4") == (
        "POST", "/deck/labels/{book}", {"tab": "ses_a", "name": "backend", "note": "the services", "on_row": 4})
    assert plan("labels", "add", "backend", "--note", "the services", "--on", "company#4", "--book", "company")[1:] == (
        "/deck/labels/company", {"tab": "ses_a", "name": "backend", "note": "the services", "on_row": 4})
    assert plan("ask", "Pick?", "--under", "9", "--due", "2026-12-20", "--recommendation", "a", "--candidates", "a,b", "--conclusion", "smaller",
                "--since-last", "asked on Tuesday", "--now", "built", "--outcome", "b: b goes ahead", "--outcome", "a: a goes: ahead") == (
        "POST", "/deck/items/{book}/9/ask", {"tab": "ses_a", "question": "Pick?", "recommendation": "a", "due": "2026-12-20", "candidates": ["a", "b"],
                                             "needs_human": False, "rewrite": False, "conclusion": "smaller", "since_last": "asked on Tuesday",
                                             "now_state": "built", "outcomes": ["a goes: ahead", "b goes ahead"]})
    assert plan("ask", "Pick?", "--under", "9", "--rewrite")[2]["rewrite"] is True


def test_the_words_of_a_proposal_make_the_calls_of_the_proposal_doors() -> None:
    def plan(*words: str):
        made = plan_of(words[0], list(words[1:]), "ses_a", "conv-1")
        return made.method, made.path, made.body

    assert plan("add", "task", "Map", "--parent", "3", "--proposal", "map", "--reason", "needs one", "--summary", "adds a map", "--context", "asked for a map", "--since-last", "last", "--now", "now", "--if-passed", "then",
                "--book", "personal") == (
        "POST", "/deck/proposals/personal/rows", {"tab": "ses_a", "proposal": "map", "reason": "needs one", "summary": "adds a map", "context": "asked for a map", "since_last": "last", "now_state": "now", "if_passed": "then",
                                                  "fields": {"level": "task", "title": "Map", "parent_id": 3}})
    assert plan("add", "project", "P", "--proposal", "p")[1:] == ("/deck/proposals/{book}/rows", {"tab": "ses_a", "proposal": "p", "fields": {"level": "project", "title": "P"}})
    assert plan("set", "5", "--title", "New", "--done-condition", "done", "--proposal", "names", "--reason", "clearer",
                "--summary", "renames it", "--context", "the name was unclear", "--since-last", "last", "--now", "now", "--if-passed", "then") == (
        "POST", "/deck/proposals/{book}/changes", {"tab": "ses_a", "item_id": 5, "changes": {"title": "New", "done_condition": "done"}, "proposal": "names",
                                                   "reason": "clearer", "summary": "renames it", "context": "the name was unclear", "since_last": "last", "now_state": "now", "if_passed": "then"})
    assert plan("set", "personal#5", "--parent", "7", "--proposal", "move")[1:] == (
        "/deck/proposals/personal/changes", {"tab": "ses_a", "item_id": 5, "changes": {"parent_id": 7}, "proposal": "move"})
    assert plan("cancel", "5", "--reason", "not needed", "--proposal", "tidy")[1:] == (
        "/deck/proposals/{book}/changes", {"tab": "ses_a", "item_id": 5, "changes": {"cancel": "not needed"}, "proposal": "tidy", "reason": "not needed"})
    assert plan("withdraw", "4", "--book", "personal") == ("POST", "/deck/proposals/personal/4/withdraw", {"tab": "ses_a"})
    assert plan("proposals", "--book", "personal") == ("GET", "/deck/proposals?tab=ses_a&book=personal", None)
    assert plan("decide", "4", "--operator-said") == ("POST", "/deck/proposals/{book}/4/decide", {"tab": "ses_a", "operator_said": True})
    assert plan("answer", "5", "yes", "--operator-quote", "go with it")[2] == {"tab": "ses_a", "answer": "yes", "operator_quote": "go with it"}
    assert plan("answer", "5", "later", "--operator-said", "--operator-does", "Make the key", "--due", "2026-12-25", "--done-condition", "The key works",
                "--check", "port_closed 8443")[2] == {"tab": "ses_a", "answer": "later", "operator_said": True, "operator_does": "Make the key", "does_due": "2026-12-25",
                                                       "does_done_condition": "The key works", "does_check": "port_closed 8443"}
    for words in (("--operator-does", "Make the key", "--due", "2026-12-25"), ("--due", "2026-12-25", "--done-condition", "x"), ("--operator-does", "Make the key")):
        with pytest.raises(BadWords):
            plan("answer", "5", "later", *words)
    assert plan("decide", "4", "--book", "personal", "--operator-quote", "go with the recommendations") == (
        "POST", "/deck/proposals/personal/4/decide", {"tab": "ses_a", "operator_quote": "go with the recommendations"})
    assert plan("decide", "4", "--entry", "9", "--operator-said") == ("POST", "/deck/proposals/{book}/4/entries/9/confirm", {"tab": "ses_a", "operator_said": True})
    assert plan("provisional", "5", "personal#6", "--proposal", "back", "--summary", "s", "--reason", "r", "--context", "c", "--since-last", "last", "--now", "now", "--if-passed", "then", "--operator-quote", "put them back") == (
        "POST", "/deck/proposals/personal/provisional", {"tab": "ses_a", "item_ids": [5, 6], "proposal": "back", "summary": "s", "reason": "r", "context": "c", "since_last": "last", "now_state": "now", "if_passed": "then",
                                                         "operator_quote": "put them back"})
    assert plan("provisional", "5", "--proposal", "back", "--operator-said")[1:] == ("/deck/proposals/{book}/provisional", {
        "tab": "ses_a", "item_ids": [5], "proposal": "back", "operator_said": True})


@pytest.mark.parametrize("words", [["add", "task", "T", "--reason", "why"], ["set", "5", "--parent", "7"], ["set", "5", "--reason", "why", "--title", "T"],
                                   ["add", "task", "T", "--proposal", "p", "--operator-said"], ["set", "5", "--title", "T", "--proposal", "p", "--operator-quote", "words"],
                                   ["cancel", "5", "--proposal", "p"], ["withdraw"], ["withdraw", "x"], ["done", "5", "--proposal", "p"],
                                   ["provisional", "5", "--proposal", "p"], ["provisional", "--operator-said"], ["provisional", "x", "--operator-said"], ["decide", "4"], ["decide", "--operator-said"], ["decide", "x", "--operator-said"], ["decide", "4", "--entry", "x", "--operator-said"]])
def test_a_proposal_is_refused_with_words_that_do_not_fit_it(words, monkeypatch, capsys) -> None:
    monkeypatch.setenv("PWA_SID", "ses_a")
    called: list[str] = []
    assert deck.run(words, lambda *args, **kwargs: called.append(args[0]) or (200, {"ok": True})) == 2
    assert "使い方" in capsys.readouterr().err and called == []


def test_a_tab_puts_work_forward_and_takes_it_back_with_the_words_against_the_real_doors(deck_env, monkeypatch, capsys) -> None:
    call = _through(deck_env, "ses_deck", monkeypatch)
    ids = make_tree(deck_env)
    code, out, err = _run(call, capsys, "add", "task", "Map screen", "--parent", str(ids["project"]), "--proposal", "map", "--reason", "asked for a map",
                          "--summary", "puts the map screen forward", "--context", "the operator asked for a map", "--since-last", "last", "--now", "now", "--if-passed", "then")
    assert code == 1 and "missing_field:assignee" in err and "--assignee <" in err and "--done-condition <" in err
    code, out, err = _run(call, capsys, "add", "task", "Map screen", "--parent", str(ids["project"]), "--proposal", "map", "--reason", "asked for a map",
                          "--summary", "puts the map screen forward", "--context", "the operator asked for a map", "--since-last", "last", "--now", "now", "--if-passed", "then", "--assignee", "me", "--done-condition", "it works",
                          "--start-planned", "2099-12-01", "--due", "2099-12-10")
    assert (code, err) == (0, "") and out.startswith("提案しました: personal#") and "束 " in out
    code, out, err = _run(call, capsys, "set", str(ids["task"]), "--title", "Renamed", "--proposal", "map")
    assert (code, err) == (0, "") and out.startswith("提案しました  (束 ")
    code, out, err = _run(call, capsys, "proposals")
    assert code == 0 and "map" in out and "asked for a map" in out and "  + 項目 " in out and "  ~ 項目 " in out and "title: Task → Renamed" in out
    bundle = int(out.split("/")[1].split()[0])
    assert deck_env.client.get(f"/deck/items/personal/{ids['task']}", params={"tab": "ses_deck"}).json()["item"]["title"] == "Task"
    code, out, err = _run(call, capsys, "withdraw", str(bundle))
    assert (code, err) == (0, "") and out.startswith("提案を取り下げました") and "取り下げた項目: 2" in out
    assert _run(call, capsys, "proposals")[1] == "決まっていない提案はありません\n"


def test_a_tab_decides_its_proposal_on_the_operators_words_against_the_real_doors(deck_env, monkeypatch, capsys) -> None:
    call = _through(deck_env, "ses_deck", monkeypatch)
    ids = make_tree(deck_env)
    code, out, err = _run(call, capsys, "add", "task", "Map screen", "--parent", str(ids["project"]), "--proposal", "map", "--assignee", "me",
                          "--start-planned", "2099-12-01", "--due", "2099-12-10", "--done-condition", "it works", "--reason", "r", "--summary", "s", "--context", "c", "--since-last", "last", "--now", "now", "--if-passed", "then")
    assert (code, err) == (0, ""), err
    bundle = out.split("束 ")[1].split("。")[0]
    code, out, err = _run(call, capsys, "decide", bundle)
    assert (code, out) == (2, "") and "操作者の言葉" in err
    monkeypatch.setattr("backend.routes.deck.operator_quote_is_said", lambda tab, quote: quote == "put them all in")
    code, out, err = _run(call, capsys, "decide", bundle, "--operator-quote", "never said")
    assert code == 1 and "operator_quote_not_found" in err
    code, out, err = _run(call, capsys, "decide", bundle, "--operator-quote", "put them all in")
    assert (code, err) == (0, "") and out.startswith("提案を決めました  (書いた項目: 1、 まだ決まっていない項目: 0)")
    assert _run(call, capsys, "proposals")[1] == "決まっていない提案はありません\n"


def test_a_decision_refused_for_rows_says_them_with_their_entries_and_proposals_shows_the_entry_numbers(deck_env, monkeypatch, capsys) -> None:
    call = _through(deck_env, "ses_deck", monkeypatch)
    ids = make_tree(deck_env)
    for title in ("Bare one", "Bare two"):
        made = deck_env.client.post("/deck/proposals/personal/rows", json={"tab": "ses_deck", "proposal": "map", "reason": "r", "summary": "s", "context": "c", "since_last": "last", "now_state": "now", "if_passed": "then",
                                                                           "fields": {"level": "task", "parent_id": ids["project"], "title": title, "assignee": "me",
                                                                                      "done_condition": "x", "start_planned": "2099-12-01", "due": "2099-12-10"}})
        assert made.status_code == 200, made.text
        made_before_the_rule(deck_env, title, "assignee")
    code, out, err = _run(call, capsys, "proposals")
    numbers = [line.split()[2] for line in out.splitlines() if line.startswith("  + 項目 ")]
    assert code == 0 and len(numbers) == 2
    bundle = int(out.split("/")[1].split()[0])
    monkeypatch.setattr("backend.routes.deck.operator_quote_is_said", lambda tab, quote: True)
    code, out, err = _run(call, capsys, "decide", str(bundle), "--operator-quote", "go")
    assert code == 1 and out == ""
    assert all(f"項目 {number}" in err for number in numbers) and err.count("personal#") >= 2 and "missing_field:" in err
    code, out, err = _run(call, capsys, "decide", str(bundle), "--entry", "9999", "--operator-quote", "go")
    assert code == 1 and "not_found:proposal_entry" in err and "項目 N" in err


def test_proposals_marks_the_entry_the_operators_confirming_would_refuse_and_check_lists_only_those_and_mine_lists_the_rows_off_the_rules(deck_env, monkeypatch, capsys) -> None:
    import asyncio

    from backend.deck.doors import change_notice, follow_notice

    call = _through(deck_env, "ses_deck", monkeypatch)
    ids = make_tree(deck_env)
    for title in ("Fine", "Legacy"):
        made = deck_env.client.post("/deck/proposals/personal/rows", json={"tab": "ses_deck", "proposal": "map", "reason": "r", "summary": "s", "context": "c", "since_last": "last", "now_state": "now", "if_passed": "then",
                                                                           "fields": {"level": "task", "parent_id": ids["project"], "title": title, "assignee": "me",
                                                                                      "done_condition": "x", "start_planned": "2099-12-01", "due": "2099-12-10"}})
        assert made.status_code == 200, made.text
    made_before_the_rule(deck_env, "Legacy", "assignee")
    code, out, err = _run(call, capsys, "proposals")
    assert code == 0 and out.count("! 通らない項目: missing_field:assignee") == 1 and "通らない項目 1 件" in out and "Fine" in out
    code, out, err = _run(call, capsys, "proposals", "--check")
    assert code == 0 and "Legacy" in out and "Fine" not in out and "! 通らない項目: missing_field:assignee" in out
    monkeypatch.setattr(change_notice, "DECLARATION_PATH", change_notice.REPO_DECLARATION_PATH)
    asyncio.run(follow_notice.follow_books())
    code, out, err = _run(call, capsys, "mine")
    assert code == 0 and "決まりに合わない行 1 本" in out and "missing_field:assignee" in out
    assert "Deck の変更 [2026-12-20-ask-at-put-forward]" in out
    assert "Deck の変更" not in _run(call, capsys, "mine")[1]


def test_a_row_is_named_by_its_number_or_by_its_book_and_number() -> None:
    def plan(*words: str):
        made = plan_of(words[0], list(words[1:]), "ses_a", "conv-1")
        return made.path, made.body

    assert plan("show", "12")[0] == "/deck/items/{book}/12?tab=ses_a"                           # the tab's own book
    assert plan("show", "12", "--book", "company")[0] == "/deck/items/company/12?tab=ses_a"     # the book of --book
    assert plan("show", "personal#12")[0] == "/deck/items/personal/12?tab=ses_a"                # the book before the #
    assert plan("show", "personal#12", "--book", "personal")[0] == "/deck/items/personal/12?tab=ses_a"
    # every word that names a row reads the same way, a second row of one command included
    assert plan("done", "personal#5", "--evidence", "x https://example.test/proof")[0] == "/deck/items/personal/5/state"
    assert plan("link", "personal#3", "depends", "personal#4")[1] == {
        "tab": "ses_a", "item_id": 3, "kind": "depends", "other_id": 4, "book": "personal"}
    assert plan("unlink", "personal#8")[0] == "/deck/links/personal/8?tab=ses_a"
    assert plan("reorder", "personal#1", "2", "personal#3") == ("/deck/items/personal/reorder", {
        "tab": "ses_a", "parent_id": 1, "ids": [2, 3]})
    assert plan("add", "task", "T", "--parent", "personal#3")[1] == {
        "tab": "ses_a", "book": "personal", "fields": {"level": "task", "title": "T", "parent_id": 3}}
    assert plan("todo", "personal#3", "--due", "2026-12-22")[1] == {
        "tab": "ses_a", "to": "todo", "due": "2026-12-22"}
    assert plan("set", "personal#3", "--title", "x", "--operator-said")[1] == {
        "tab": "ses_a", "changes": {"title": "x"}, "operator_said": True}
    assert plan("cancel", "personal#3", "--reason", "r", "--operator-quote", "drop it")[1] == {
        "tab": "ses_a", "to": "cancelled", "reason": "r", "operator_quote": "drop it"}
    assert plan("add", "project", "P", "--parent", "personal#3", "--operator-said", "--operator-quote", "make it")[1] == {
        "tab": "ses_a", "book": "personal", "operator_said": True, "operator_quote": "make it",
        "fields": {"level": "project", "title": "P", "parent_id": 3}}
    assert plan("reorder", "root", "2", "3", "--operator-quote", "put it first")[1] == {
        "tab": "ses_a", "parent_id": None, "ids": [2, 3], "operator_quote": "put it first"}
    assert plan("list", "--parent", "personal#3")[0] == "/deck/items?tab=ses_a&book=personal&parent=3"


@pytest.mark.parametrize("words, said", [
    (["show", "personal#12", "--book", "company"], ["personal#12", "personal", "company"]),   # both books are named
    (["link", "personal#3", "depends", "company#4"], ["company#4", "company", "personal"]),
    (["show", "#12"], ["行の番号 は整数で書いてください: #12"]),
    (["show", "personal#x"], ["行の番号 は整数で書いてください: personal#x"]),
    (["show", "x"], ["行の番号 は整数で書いてください: x"]),
    (["add", "task", "T", "--parent", "personal#x"], ["--parent は整数で書いてください: personal#x"]),
])
def test_a_row_written_in_a_form_that_does_not_hold_is_refused_with_what_is_wrong(words, said) -> None:
    with pytest.raises(BadWords) as refusal:
        plan_of(words[0], words[1:], "ses_a", "conv-1")
    assert all(part in str(refusal.value) for part in said)


def test_an_option_that_counted_dollars_is_refused_by_naming_the_option_in_percent_that_takes_its_place() -> None:
    cases = (
        ("start", ["5", "--estimate-head-usd", "1"], "--estimate-head-usd", "--estimate-head-pct"),
        ("start", ["5", "--estimate-children-usd", "1"], "--estimate-children-usd", "--estimate-children-pct"),
        ("done", ["5", "--evidence", "x https://example.test/proof", "--actual-head-usd", "1"], "--actual-head-usd", "--actual-head-pct"),
        ("done", ["5", "--evidence", "x https://example.test/proof", "--actual-children-usd", "1"], "--actual-children-usd", "--actual-children-pct"),
        ("actual", ["5", "--head", "1"], "--head", "--head-pct"),
        ("actual", ["5", "--children", "1"], "--children", "--children-pct"),
    )
    for word, rest, old, new in cases:
        with pytest.raises(BadWords) as refusal:
            plan_of(word, rest, "ses_a", "conv-1")
        assert f"{old} は使えません" in str(refusal.value) and f"% の引数 {new} で書いてください" in str(refusal.value)


def test_actual_takes_the_head_and_the_children_in_percent() -> None:
    made = plan_of("actual", ["5", "--head-pct", "0.3", "--children-pct", "0.5", "--hours", "2"], "ses_a", None)
    assert made.body == {"tab": "ses_a", "head_pct": 0.3, "children_pct": 0.5, "hours": 2.0}


def test_start_takes_its_estimates_and_done_its_actuals_in_one_command_and_writes_them_first() -> None:
    started = plan_of("start", ["5", "--estimate-head-pct", "1", "--estimate-children-pct", "2.5", "--estimate-hours", "3"], "ses_a", "conv-1")
    assert (started.first.method, started.first.path, started.first.body) == (
        "PATCH", "/deck/items/{book}/5", {"tab": "ses_a", "changes": {
            "estimate_head_pct": 1.0, "estimate_children_pct": 2.5, "estimate_hours": 3.0}})
    assert (started.path, started.body) == ("/deck/items/{book}/5/start", {"tab": "ses_a", "session_id": "conv-1"})
    done = plan_of("done", ["5", "--evidence", "x https://example.test/proof", "--actual-head-pct", "1", "--actual-hours", "2", "--book", "b", "--at", "2026-12-01T00:00:00+09:00"],
                   "ses_a", None)
    assert (done.first.method, done.first.path, done.first.body) == (
        "POST", "/deck/items/b/5/actual", {"tab": "ses_a", "head_pct": 1.0, "hours": 2.0, "at": "2026-12-01T00:00:00+09:00"})
    assert done.body == {"tab": "ses_a", "to": "done", "evidence": "x https://example.test/proof", "at": "2026-12-01T00:00:00+09:00"}


@pytest.mark.parametrize("words", [["start", "5", "--estimate-hours", "many"], ["done", "5", "--actual-hours", "many"],
                                   ["wait", "5", "--actual-hours", "2"], ["cancel", "5", "--reason", "r", "--actual-hours", "2"],
                                   ["start", "5", "--actual-hours", "2"], ["done", "5", "--estimate-hours", "2"]])
def test_a_value_that_is_not_a_number_or_does_not_belong_to_the_word_is_refused(words) -> None:
    with pytest.raises(BadWords):
        plan_of(words[0], words[1:], "ses_a", "conv-1")


def test_a_set_of_an_actual_is_a_number_like_a_set_of_an_estimate() -> None:
    assert plan_of("set", ["5", "--actual-hours", "2", "--estimate-head-pct", "1"], "ses_a", None).body["changes"] == {
        "actual_hours": 2.0, "estimate_head_pct": 1.0}


def test_a_start_whose_values_are_refused_starts_nothing(monkeypatch, capsys) -> None:
    monkeypatch.setenv("PWA_SID", "ses_a")
    sent: list[tuple[str, str]] = []

    def call(path, form=None, method=None, timeout=None, body=None):
        sent.append((method or "GET", path))
        return (400, {"detail": {"code": "deck_refused", "message": "no", "params": {"hits": ["negative_amount:estimate_hours"]}}}) \
            if method == "PATCH" else (200, {"ok": True})

    assert deck.run(["start", "5", "--book", "b", "--session", "s", "--estimate-hours", "-1"], call) == 1
    assert sent == [("PATCH", "/deck/items/b/5")] and "値の書き込み" in capsys.readouterr().err


def test_a_value_written_at_a_file_is_the_text_of_the_file(tmp_path) -> None:
    (tmp_path / "proof.txt").write_text("many lines\nof proof\n")
    assert plan_of("done", ["5", "--evidence", f"@{tmp_path / 'proof.txt'}"], "t", None).body["evidence"] == "many lines\nof proof"
    with pytest.raises(BadWords):
        plan_of("done", ["5", "--evidence", "@/nowhere/proof.txt https://example.test/proof"], "t", None)


def test_calendar_add_makes_one_call_with_its_times_and_an_all_day_one_with_dates() -> None:
    timed = plan_of("calendar", ["add", "Standup", "2026-12-15T15:00:00+09:00", "2026-12-15T15:30:00+09:00"], "ses_a", None)
    assert (timed.method, timed.path, timed.body) == ("POST", "/deck/calendar", {
        "tab": "ses_a", "title": "Standup", "starts_at": "2026-12-15T15:00:00+09:00", "ends_at": "2026-12-15T15:30:00+09:00", "all_day": False})
    whole = plan_of("calendar", ["add", "Trip", "2026-12-20", "2026-12-23", "--all-day", "--book", "company"], "ses_a", None)
    assert whole.body == {"tab": "ses_a", "title": "Trip", "starts_at": "2026-12-20", "ends_at": "2026-12-23", "all_day": True, "book": "company"}
    read = plan_of("calendar", ["2026-12-14T00:00:00+09:00", "2026-12-21T00:00:00+09:00"], "ses_a", None)
    assert (read.method, read.path) == ("GET", "/deck/calendar?tab=ses_a&from=2026-12-14T00%3A00%3A00%2B09%3A00&to=2026-12-21T00%3A00%3A00%2B09%3A00")
    assert plan_of("calendar", ["2026-12-14T00:00:00+09:00", "2026-12-21T00:00:00+09:00", "--book", "company"], "ses_a", None).path.endswith("&book=company")


@pytest.mark.parametrize("words", [["calendar", "add"], ["calendar", "add", "T", "2026-12-15T15:00:00+09:00"],
                                   ["calendar", "add", "T", "2026-12-15", "2026-12-16", "--all-day", "--nope"],
                                   ["calendar", "add", "T", "2026-12-15T15:00:00", "2026-12-15T16:00:00+09:00"],
                                   ["calendar", "add", "T", "2026-12-15T15:00:00+09:00", "later"],
                                   ["calendar", "add", "T", "2026-12-15T09:00:00+09:00", "2026-12-16", "--all-day"],
                                   ["calendar", "add", "T", "2026-13-01", "2026-13-02", "--all-day"],
                                   ["calendar", "add", "T", "2026-12-15", "2026-12-16", "--all-day", "--book"]])
def test_calendar_add_refuses_missing_words_and_times_of_the_wrong_form(words, monkeypatch, capsys) -> None:
    monkeypatch.setenv("PWA_SID", "ses_a")
    monkeypatch.delenv("CLAUDE_CODE_SESSION_ID", raising=False)
    called: list[str] = []
    assert deck.run(words, lambda *args, **kwargs: called.append(args[0]) or (200, {"ok": True})) == 2
    assert "使い方" in capsys.readouterr().err and called == []


@pytest.mark.parametrize("words", [["bogus"], ["set", "3"], ["done"], ["add", "task"], ["add", "epic", "x"], ["mine", "extra"],
                                   ["show", "x"], ["link", "3", "owns", "4"], ["start", "5"], ["actual", "5"], ["add", "task", "T", "--nope", "1"]])
def test_words_that_are_not_one_of_the_forms_are_refused_with_the_usage(words, monkeypatch, capsys) -> None:
    monkeypatch.setenv("PWA_SID", "ses_a")
    monkeypatch.delenv("CLAUDE_CODE_SESSION_ID", raising=False)
    assert deck.run(words, lambda *args, **kwargs: (200, {"ok": True})) == 2
    assert "使い方" in capsys.readouterr().err


def test_a_tab_outside_the_client_is_told_where_to_run_it(monkeypatch, capsys) -> None:
    monkeypatch.delenv("PWA_SID", raising=False)
    assert deck.run(["mine"], lambda *args, **kwargs: (200, {"ok": True})) == 1
    assert "PWA_SID" in capsys.readouterr().err


def test_add_keeps_the_first_words_of_a_request_and_no_other_word_can_write_them(tmp_path) -> None:
    said = plan_of("add", ["task", "T", "--request", "Make it by Friday"], "t", None).body["fields"]
    assert said == {"level": "task", "title": "T", "request_text": "Make it by Friday"}
    (tmp_path / "said.txt").write_text("many words\nof a request\n")
    assert plan_of("add", ["task", "T", "--request", f"@{tmp_path / 'said.txt'}"], "t", None).body["fields"]["request_text"] == (
        "many words\nof a request")
    assert "request_text" not in plan_of("add", ["task", "T"], "t", None).body["fields"]
    for words in (["set", "5", "--request", "x"], ["ask", "Q", "--request", "x"]):
        with pytest.raises(BadWords):
            plan_of(words[0], words[1:], "t", None)


def test_the_next_step_of_a_task_is_written_with_add_and_changed_with_set() -> None:
    assert plan_of("add", ["task", "T", "--next-step", "Read the list"], "t", None).body["fields"]["next_step"] == "Read the list"
    assert plan_of("set", ["5", "--next-step", "Run the test"], "t", None).body["changes"] == {"next_step": "Run the test"}


def test_ask_names_the_row_it_is_a_decision_of_and_is_refused_without_one_with_or_without_box3() -> None:
    for words in (["Spend?", "--due", "2099-12-01"], ["Spend?", "--due", "2099-12-01", "--box3"]):
        with pytest.raises(BadWords, match="^ask_under_missing: .*--under"):
            plan_of("ask", words, "t", None)
    plain = plan_of("ask", ["Spend?", "--under", "5", "--due", "2099-12-01"], "t", None)
    assert plain.body["needs_human"] is False and plain.path == "/deck/items/{book}/5/ask"
    assert (plain.body["recommendation"], plain.body["candidates"]) == ("", [])
    assert not {"outcomes", "since_last", "now_state"} & plain.body.keys()
    under = plan_of("ask", ["Spend?", "--box3", "--under", "5", "--due", "2099-12-01", "--conclusion", "Yes"], "t", None)
    assert (under.path, under.body["needs_human"], under.body["conclusion"]) == ("/deck/items/{book}/5/ask", True, "Yes")
    with pytest.raises(BadWords):
        plan_of("add", ["task", "T", "--box3"], "t", None)


def test_a_row_of_mine_says_how_it_is_held_and_a_row_in_full_shows_its_request() -> None:
    row = {"book": "personal", "id": 3, "level": "task", "state": "todo", "title": "T", "assignee": "a:b", "marks": []}
    assert row_line(row) == "personal#3  タスク  未着手  a:b  T"
    assert row_line({**row, "held_by": ["assignee"]}).endswith("T  [担当]")
    assert row_line({**row, "held_by": ["owner"]}).endswith("T  [持ち主]")
    assert row_line({**row, "held_by": ["assignee", "owner"]}).endswith("T  [担当・持ち主]")
    assert "request_text: Make it by Friday" in one_text({"item": {**row, "request_text": "Make it by Friday"}})


def test_a_row_in_full_names_its_themes_and_milestones_by_book_and_number() -> None:
    row = {"book": "personal", "id": 322, "level": "project", "state": "todo", "title": "P", "owner": "a:b", "marks": []}
    lines = one_text({"item": {**row, "theme_ids": [320, 321], "milestone_ids": [382], "candidates": ["yes", "no"]}}).splitlines()
    assert "  theme_ids: personal#320, personal#321" in lines
    assert "  milestone_ids: personal#382" in lines
    assert "  candidates: yes, no" in lines


def _through(env, tab: str, monkeypatch):
    """A `call` that sends to the real doors, and the way to run a word as `tab`."""
    monkeypatch.setenv("PWA_SID", tab)
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", f"conv-{tab}")

    def call(path, form=None, method=None, timeout=None, body=None):
        answer = env.client.request(method or "GET", path, json=body)
        return answer.status_code, answer.json()

    return call


def _form(*candidates: str) -> list[str]:
    """The options a question is asked with besides the question: what happened since the operator last touched it, how it stands, and what each candidate would do."""
    return ["--since-last", "You said yes on Tuesday.", "--now", "The build is green.",
            *[word for name in candidates for word in ("--outcome", f"{name}: {name} goes ahead.")]]


def _waiting_task(env, call, capsys) -> str:
    """The number of a task under a holding project that the tab makes for the questions it asks (Deck makes no standing task `判断待ち` now)."""
    made = env.client.post("/deck/items", json={"tab": "ses_deck", "book": "personal", "fields": {
        "level": "task", "parent_id": holding_project(env), "title": "Questions for the operator", "assignee": "me", "done_condition": "answered",
        "start_planned": "2099-12-02", "due": "2099-12-20"}})
    return str(made.json()["item"]["id"])


def _run(call, capsys, *words: str) -> tuple[int, str, str]:
    code = deck.run(list(words), call)
    out, err = capsys.readouterr()
    return code, out, err


def test_a_tab_makes_works_and_closes_a_row_with_the_words_against_the_real_doors(deck_env, monkeypatch, capsys) -> None:
    call = _through(deck_env, "ses_deck", monkeypatch)
    goal = deck_env.screen.post("/deck/operator/items", json={"book": "personal", "fields": {
        "level": "goal", "title": "Goal", "deadline": "2099-12-31", "deadline_with": "the operator", "due": "2099-12-28", "done_condition": "shipped"}}).json()["item"]["id"]
    code, out, err = _run(call, capsys, "add", "project", "Project", "--parent", str(goal), "--owner", "me", "--deliverable", "a repo",
                          "--done-condition", "merged", "--purpose", "to ship", "--start-planned", "1999-12-01", "--due", "2099-12-25",
                          "--operator-said")
    assert (code, err) == (0, "") and out.startswith("書きました: personal#") and "プロジェクト" in out
    project = int(out.split("#")[1].split()[0])
    code, out, err = _run(call, capsys, "add", "task", "Write it", "--parent", str(project), "--assignee", "me", "--start-planned", "1999-12-15", "--due", "2000-01-01",
                          "--deadline", "2000-01-02", "--deadline-with", "the client", "--done-condition", "it works", "--estimate-hours", "2",
                          "--operator-said")
    task = int(out.split("#")[1].split()[0])
    assert code == 0 and "期限 2000-01-02" in out
    code, out, _ = _run(call, capsys, "mine")
    assert code == 0 and f"personal#{task}" in out and "期限を過ぎた" in out
    refused = _run(call, capsys, "start", str(task))
    assert refused[0] == 1 and "[deck_refused]" in refused[2] and "missing_field:estimate_head_pct" in refused[2]
    assert "missing_field:estimate_children_pct" in refused[2] and "missing_field:estimate_hours" not in refused[2]
    assert _run(call, capsys, "start", str(task), "--estimate-head-pct", "1", "--estimate-children-pct", "2.5")[0] == 0
    code, out, _ = _run(call, capsys, "show", str(task))
    assert "道筋: Goal › Project" in out and "見積もり: 頭 1.00% / 子 2.50% / 2.0 時間" in out
    code, out, _ = _run(call, capsys, "review")
    assert f"personal#{task}" in out and "期限を過ぎた" in out
    refused = _run(call, capsys, "done", str(task))
    assert refused[0] == 1 and "[deck_refused]" in refused[2] and "evidence_required" in refused[2]
    assert "missing_field:actual_head_pct" in refused[2] and "missing_field:actual_hours" in refused[2]
    partly = _run(call, capsys, "done", str(task), "--evidence", "commit abc https://example.test/proof", "--actual-head-pct", "1", "--actual-hours", "2")
    assert partly[0] == 1 and "missing_field:actual_children_pct" in partly[2] and "missing_field:actual_hours" not in partly[2]
    done = _run(call, capsys, "done", str(task), "--evidence", "commit abc https://example.test/proof", "--actual-children-pct", "3")
    assert done[0] == 0 and "済にしました" in done[1] and "済" in done[1]
    assert _run(call, capsys, "mine")[1].count(f"personal#{task}") == 0


def test_a_decision_asked_with_the_words_shows_on_the_operators_screen_and_its_answer_comes_back(deck_env, monkeypatch, capsys) -> None:
    call = _through(deck_env, "ses_deck", monkeypatch)
    code, out, err = _run(call, capsys, "ask", "Which one?", "--under", _waiting_task(deck_env, call, capsys), "--due", "2099-12-01", "--recommendation", "A", "--candidates", "A,B",
                          "--conclusion", "Pick one", *_form("A", "B"))
    assert (code, err) == (0, "") and "操作者に訊きました" in out
    turn = deck_env.screen.get("/deck/operator/your-turn").json()
    (waiting,) = [entry["item"] for entry in turn["open"]]
    assert waiting["title"] == "Questions for the operator" and waiting["wait_condition"] == "Which one?" and waiting["counterpart_tab"] == "ses_deck"
    assert (waiting["state"], waiting["waiting_on"], waiting["question_due"], waiting["due"]) == ("waiting", "operator", "2099-12-01", "2099-12-20")
    deck_env.screen.post("/deck/operator/answer", json={"book": "personal", "item_id": waiting["id"], "recommend": True})
    assert wait_for(lambda: deck_env.typed)
    code, out, _ = _run(call, capsys, "show", str(waiting["id"]))
    assert "answer: A" in out and "state: doing" in out and "waiting_on" not in out
    assert _run(call, capsys, "books")[1].strip() == "personal  (既定)"


def test_json_is_what_the_backend_answered_and_a_failure_names_the_code(deck_env, monkeypatch, capsys) -> None:
    call = _through(deck_env, "ses_deck", monkeypatch)
    code, out, _ = _run(call, capsys, "books", "--json")
    assert code == 0 and json.loads(out)["default"] == "personal"
    code, _, err = _run(call, capsys, "show", "9999")
    assert code == 1 and "[deck_not_found]" in err
    code, _, err = _run(call, capsys, "mine", "--book", "company")
    assert code == 1 and "[deck_unknown_book]" in err
    code, _, err = _run(lambda *args, **kwargs: (0, {"detail": {"message": "backend に繋がりません"}}), capsys, "mine")
    assert code == 1 and "deck_not_sent" in err
    code, _, err = _run(lambda *args, **kwargs: (0, {"detail": {"message": "backend に繋がりません"}}), capsys, "show", "3")
    assert code == 1 and "既定の帳面を読めませんでした" in err


def test_a_tab_adds_an_event_with_the_words_and_reads_it_back_in_the_calendar(deck_env, monkeypatch, capsys) -> None:
    call = _through(deck_env, "ses_deck", monkeypatch)
    code, out, err = _run(call, capsys, "calendar", "add", "Standup", "2026-12-15T15:00:00+09:00", "2026-12-15T15:30:00+09:00")
    assert (code, err) == (0, "") and out.startswith("予定を足しました: 2026-12-15T15:00:00+09:00 → 2026-12-15T15:30:00+09:00  Standup  (deck-")
    code, out, _ = _run(call, capsys, "calendar", "add", "Trip", "2026-12-20", "2026-12-23", "--all-day")
    assert code == 0 and "Trip" in out
    code, out, err = _run(call, capsys, "calendar", "2026-12-14T00:00:00+09:00", "2026-12-28T00:00:00+09:00")
    assert (code, err) == (0, "")
    assert out.splitlines() == ["2026-12-15T15:00:00+09:00 → 2026-12-15T15:30:00+09:00  Standup", "2026-12-20 → 2026-12-23  Trip"]
    code, out, _ = _run(call, capsys, "calendar", "2026-12-14T00:00:00+09:00", "2026-12-28T00:00:00+09:00", "--book", "personal")
    assert code == 0 and out.splitlines()[0].endswith("Standup")
    code, out, _ = _run(call, capsys, "calendar", "2026-12-14T00:00:00+09:00", "2026-12-28T00:00:00+09:00", "--json")
    assert code == 0 and [event["title"] for event in json.loads(out)["events"]] == ["Standup", "Trip"]


def test_an_event_the_backend_refuses_is_told_with_its_code(deck_env, monkeypatch, capsys) -> None:
    call = _through(deck_env, "ses_deck", monkeypatch)
    code, _, err = _run(call, capsys, "calendar", "add", "Late", "2026-12-15T16:00:00+09:00", "2026-12-15T15:00:00+09:00")
    assert code == 1 and "[deck_refused]" in err and "end_before_start" in err
    code, _, err = _run(call, capsys, "calendar", "add", "Trip", "2026-12-20", "2026-12-20", "--all-day")
    assert code == 1 and "end_before_start" in err
    code, _, err = _run(call, capsys, "calendar", "add", "Standup", "2026-12-15T15:00:00+09:00", "2026-12-15T16:00:00+09:00", "--book", "company")
    assert code == 1 and "[deck_unknown_book]" in err
    code, _, err = _run(call, capsys, "calendar", "2026-12-14T00:00:00+09:00", "2026-12-28T00:00:00+09:00", "--book", "company")
    assert code == 1 and "[deck_unknown_book]" in err


def test_a_request_kept_with_add_is_not_changed_and_a_box3_question_is_not_answered_by_a_tab(deck_env, monkeypatch, capsys) -> None:
    ids = make_tree(deck_env)
    call = _through(deck_env, "ses_deck", monkeypatch)
    code, out, err = _run(call, capsys, "add", "task", "Asked for", "--parent", str(ids["project"]), "--assignee", "me",
                          "--start-planned", "2099-12-01", "--due", "2099-12-19", "--done-condition", "done", "--request", "Do this by Friday")
    assert (code, err) == (0, "")
    row = int(out.split("#")[1].split()[0])
    assert "request_text: Do this by Friday" in _run(call, capsys, "show", str(row))[1]
    assert _run(call, capsys, "set", str(row), "--title", "Renamed")[0] == 0
    goal_id = ids["goal"]
    refused_title = _run(call, capsys, "set", str(goal_id), "--title", "Renamed")
    assert refused_title[0] == 1 and "needs_approval:title" in refused_title[2] and "--operator-said" in refused_title[2]
    assert _run(call, capsys, "set", str(goal_id), "--title", "Renamed", "--operator-said")[0] == 0
    code, _, err = _run(call, capsys, "set", str(row), "--request", "other")
    assert code == 2 and "--request" in err
    code, _, err = _run(call, capsys, "ask", "Spend the money?", "--under", _waiting_task(deck_env, call, capsys), "--due", "2099-12-01", "--recommendation", "no", "--candidates", "yes,no",
                        "--box3", "--conclusion", "It is the safer one.", *_form("yes", "no"))
    assert (code, err) == (0, "")
    (waiting,) = [entry["item"] for entry in deck_env.screen.get("/deck/operator/your-turn").json()["open"]]
    assert waiting["needs_human"] is True
    code, _, err = _run(call, capsys, "answer", str(waiting["id"]), "no")
    assert code == 1 and "human_answer_required" in err


def test_answer_of_a_row_that_needs_a_human_goes_with_a_quote_of_the_operator_and_not_with_their_last_words(deck_env, monkeypatch, capsys) -> None:
    make_tree(deck_env)
    monkeypatch.setattr("backend.routes.deck.operator_words_of", lambda tab: "tidy the notes")
    monkeypatch.setattr("backend.routes.deck.operator_quote_is_said", lambda tab, quote: quote == "no, keep it")
    call = _through(deck_env, "ses_deck", monkeypatch)
    code, _, err = _run(call, capsys, "ask", "Spend the money?", "--under", _waiting_task(deck_env, call, capsys), "--due", "2099-12-01", "--recommendation", "yes", "--candidates", "yes,no",
                        "--box3", "--conclusion", "It is the safer one.", *_form("yes", "no"))
    assert (code, err) == (0, "")
    (waiting,) = [entry["item"] for entry in deck_env.screen.get("/deck/operator/your-turn").json()["open"]]
    code, _, err = _run(call, capsys, "answer", str(waiting["id"]), "no", "--operator-said")
    assert code == 1 and "human_answer_required" in err and "--operator-quote" in err
    code, _, err = _run(call, capsys, "answer", str(waiting["id"]), "no", "--operator-quote", "no, keep it")
    assert (code, err) == (0, "")
    (answered,) = deck_env.screen.get("/deck/operator/your-turn").json()["answered"]
    assert (answered["item"]["answer"], answered["item"]["state"], answered["item"]["needs_human"]) == ("no", "doing", False)
    record = _run(call, capsys, "record", str(waiting["id"]))[1]
    assert "operator_said" in record and "no, keep it" in record


def test_mine_says_which_rows_are_assigned_and_which_are_under_an_owned_project(deck_env, monkeypatch, capsys) -> None:
    ids = make_tree(deck_env)
    call = _through(deck_env, "ses_deck", monkeypatch)
    other = deck_env.client.post("/deck/items", json={"tab": "ses_client", "book": "personal", "fields": {
        "level": "task", "parent_id": ids["project"], "title": "Client task", "assignee": "me", "start_planned": "2099-12-01", "due": "2099-12-19",
        "done_condition": "x"}}).json()["item"]["id"]
    code, out, err = _run(call, capsys, "mine")
    assert (code, err) == (0, "")
    lines = {int(line.split("#")[1].split()[0]): line for line in out.splitlines()}
    assert lines[ids["task"]].endswith("[担当・持ち主]") and lines[other].endswith("[持ち主]") and CLIENT_TIER_ID in lines[other]


def test_a_write_that_asked_the_operator_says_nothing_of_a_fork() -> None:
    from backend.cli.deck_text import wrote_text  # noqa: PLC0415
    assert "フォーク" not in wrote_text({"ok": True}, "操作者に訊きました")
    assert "フォーク" not in wrote_text({"ok": True, "forked_to": "ses_fork1"}, "操作者に訊きました")


def test_a_log_on_a_row_with_no_folder_names_the_row_and_not_an_empty_path() -> None:
    from backend.cli.deck_text import wrote_text  # noqa: PLC0415
    row = {"book": "personal", "id": 408, "level": "task", "state": "doing", "assignee": "me", "title": "Rebuild"}
    line = wrote_text({"ok": True, "work_path": None, "item": row}, "経緯に 1 件足しました")
    assert "None" not in line
    assert line.startswith("経緯に 1 件足しました: personal#408")
    assert wrote_text({"ok": True, "work_path": "work/408-rebuild", "item": row}, "置き場を用意しました").startswith("置き場を用意しました: work/408-rebuild")


def test_a_log_entry_carries_the_time_it_is_given() -> None:
    made = plan_of("log", ["12", "--what", "done later", "--at", "2026-12-20T09:15:00+09:00"], "ses_a", "conv-1")
    assert made.body["at"] == "2026-12-20T09:15:00+09:00" and made.body["what"] == "done later"
    assert "at" not in plan_of("log", ["12", "--what", "now"], "ses_a", "conv-1").body


def test_a_bundle_is_named_as_proposals_prints_it_or_by_its_number_alone() -> None:
    def plan(*words: str):
        made = plan_of(words[0], list(words[1:]), "ses_a", "conv-1")
        return made.path

    assert plan("withdraw", "personal/4") == "/deck/proposals/personal/4/withdraw"
    assert plan("withdraw", "personal/4", "--book", "personal") == "/deck/proposals/personal/4/withdraw"
    assert plan("withdraw", "4") == "/deck/proposals/{book}/4/withdraw"
    assert plan("decide", "personal/4", "--operator-said") == "/deck/proposals/personal/4/decide"
    assert plan("decide", "company/4", "--entry", "9", "--operator-said") == "/deck/proposals/company/4/entries/9/confirm"


@pytest.mark.parametrize("words", [["withdraw", "personal/"], ["withdraw", "/4"], ["withdraw", "personal/x"], ["withdraw", "personal/4", "--book", "company"],
                                   ["withdraw", "personal/4", "5"], ["decide", "personal/4", "--book", "company", "--operator-said"], ["decide", "personal/", "--operator-said"]])
def test_a_bundle_named_wrongly_is_refused_with_the_use(words, monkeypatch, capsys) -> None:
    monkeypatch.setenv("PWA_SID", "ses_a")
    called: list[str] = []
    assert deck.run(words, lambda *args, **kwargs: called.append(args[0]) or (200, {"ok": True})) == 2
    assert "使い方" in capsys.readouterr().err and called == []


def test_a_tab_takes_back_a_bundle_of_a_goal_and_a_project_by_the_name_proposals_printed(deck_env, monkeypatch, capsys) -> None:
    call = _through(deck_env, "ses_deck", monkeypatch)
    code, out, err = _run(call, capsys, "add", "goal", "Maybe a goal", "--owner", "me", "--proposal", "plan", "--reason", "from a stock-taking",
                          "--summary", "puts the goals forward", "--context", "the operator listed them", "--since-last", "last", "--now", "now", "--if-passed", "then", "--done-condition", "it is done", "--due", "2099-12-30")
    assert (code, err) == (0, ""), err
    goal = int(out.split("#")[1].split()[0])
    code, _, err = _run(call, capsys, "add", "project", "Maybe a project", "--parent", str(goal), "--proposal", "plan", "--owner", "me", "--deliverable", "a repo",
                        "--done-condition", "merged", "--purpose", "to ship", "--origin", "https://example.test/talk", "--start-planned", "2099-12-01", "--due", "2099-12-20")
    assert (code, err) == (0, ""), err
    code, out, err = _run(call, capsys, "proposals")
    bundle_name = next(line.split()[1] for line in out.splitlines() if line.startswith("束 ") and "plan" in line)
    assert bundle_name.startswith("personal/")
    code, out, err = _run(call, capsys, "withdraw", bundle_name)
    assert (code, err) == (0, "") and "取り下げた項目: 2" in out
    assert _run(call, capsys, "proposals")[1] == "決まっていない提案はありません\n"


def test_mine_and_order_leave_the_provisional_rows_out_and_say_how_many_in_a_last_line(deck_env, monkeypatch, capsys) -> None:
    ids = make_tree(deck_env)
    call = _through(deck_env, "ses_deck", monkeypatch)
    for title in ("Maybe 1", "Maybe 2"):
        code, _, err = _run(call, capsys, "add", "task", title, "--parent", str(ids["project"]), "--assignee", "me", "--due", "2099-12-19",
                            "--done-condition", "x", "--proposal", "map", "--reason", "r", "--summary", "s", "--context", "c", "--since-last", "last", "--now", "now", "--if-passed", "then")
        assert (code, err) == (0, ""), err
    for word in ("mine", "order"):
        code, out, err = _run(call, capsys, word)
        assert (code, err) == (0, "") and "Maybe" not in out.rsplit("\n仮", 1)[0]
        assert out.splitlines()[-1].startswith("仮 2 件") and f"personal#{ids['task']}" in out


def test_a_tab_that_calls_a_fresh_book_leaves_no_row_in_it_and_the_ask_without_a_task_says_to_make_one(deck_env, monkeypatch, capsys) -> None:
    call = _through(deck_env, "ses_deck", monkeypatch)
    code, out, err = _run(call, capsys, "mine")
    assert (code, err) == (0, "") and "仮" not in out
    code, out, _ = _run(call, capsys, "list", "--state", "all")
    assert code == 0 and "単発の用事" not in out and "判断待ち" not in out
    turn = deck_env.screen.get("/deck/operator/your-turn").json()
    assert (turn["proposals"], turn["count"]) == ([], 0)
    code, _, err = _run(call, capsys, "ask", "Which one?", "--due", "2099-12-01", "--recommendation", "A", "--candidates", "A,B")
    assert code == 2 and "ask_under_missing" in err and "add task" in err and "判断待ち" not in err


def test_the_count_of_proposals_with_no_summary_is_one_number_over_all_tiers_and_takes_no_other_word(deck_env, monkeypatch, capsys) -> None:
    call = _through(deck_env, "ses_deck", monkeypatch)
    ids = make_tree(deck_env)
    for tab, name in (("ses_deck", "map"), ("ses_client", "legend"), ("ses_client", "scale")):
        put = deck_env.client.post("/deck/proposals/personal/rows", json={"tab": tab, "proposal": name, "reason": "needs one", "summary": f"adds {name}",
                                                                         "context": "asked", "since_last": "last", "now_state": "now", "if_passed": "then", "fields": {"level": "task", "parent_id": ids["project"], "title": name.title(), "assignee": "me",
                                                                                                           "owner": "me", "start_planned": "2099-12-01", "due": "2099-12-10", "done_condition": "it works"}})
        assert put.status_code == 200, put.text
    assert _run(call, capsys, "proposals", "--count-missing-summary") == (0, "要約の無い束: 0\n", "")
    with sqlite3.connect(deck_env.root / "state" / "personal.sqlite") as connection:
        connection.execute("UPDATE proposals SET summary = '' WHERE name IN ('legend', 'scale')")
    code, out, err = _run(call, capsys, "proposals", "--count-missing-summary")
    assert (code, out, err) == (0, "要約の無い束: 2\n", "")
    assert "legend" not in _run(call, capsys, "proposals")[1]
    code, out, err = _run(call, capsys, "proposals", "--count-missing-summary", "--json")
    assert code == 0 and json.loads(out) == {"ok": True, "count": 2}
    code, _, err = _run(call, capsys, "proposals", "--count-missing-summary", "--book", "personal")
    assert code == 2 and "ほかの語と一緒には使えません" in err


def _bundle_of(deck_env, ids, tab: str, name: str, titles: list[str]) -> int:
    for title in titles:
        put = deck_env.client.post("/deck/proposals/personal/rows", json={"tab": tab, "proposal": name, "reason": "needs one", "summary": f"adds {name}", "context": "asked", "since_last": "last", "now_state": "now", "if_passed": "then", "fields": {
            "level": "task", "parent_id": ids["project"], "title": title, "assignee": "me", "owner": "me", "start_planned": "2099-12-01", "due": "2099-12-10", "done_condition": "it works"}})
        assert put.status_code == 200, put.text
    return put.json()["proposal"]


def _blank_summary(deck_env, *names: str) -> None:
    with sqlite3.connect(deck_env.root / "state" / "personal.sqlite") as connection:
        connection.executemany("UPDATE proposals SET summary = '' WHERE name = ?", [(name,) for name in names])


def test_mine_says_in_a_line_for_each_bundle_with_no_summary_how_to_withdraw_it_and_put_it_forward_again(deck_env, monkeypatch, capsys) -> None:
    ids = make_tree(deck_env)
    call = _through(deck_env, "ses_deck", monkeypatch)
    first = _bundle_of(deck_env, ids, "ses_deck", "map", ["Map screen", "Legend"])
    second = _bundle_of(deck_env, ids, "ses_deck", "scale", ["Scale"])
    _bundle_of(deck_env, ids, "ses_deck", "kept", ["Kept"])
    _blank_summary(deck_env, "map", "scale")
    code, out, err = _run(call, capsys, "mine")
    assert (code, err) == (0, "")
    lines = [line for line in out.splitlines() if line.startswith("要約の無い束")]
    assert len(lines) == 2 and "kept" not in out.split("要約の無い束", 1)[1]
    assert f"personal/{first}  map  (2 行)" in lines[0] and f"`tabs deck withdraw personal/{first}`" in lines[0]
    assert f"personal/{second}  scale  (1 行)" in lines[1]
    assert all("--proposal <名> --summary <何をする提案かの 1 文> --reason <なぜ> --context <会話の要点>" in line for line in lines)
    assert f"personal#{ids['task']}" in out


def test_mine_says_nothing_of_bundles_when_the_tier_has_none_with_no_summary_or_they_are_another_tiers(deck_env, monkeypatch, capsys) -> None:
    ids = make_tree(deck_env)
    call = _through(deck_env, "ses_deck", monkeypatch)
    _bundle_of(deck_env, ids, "ses_deck", "map", ["Map screen"])
    _bundle_of(deck_env, ids, "ses_client", "legend", ["Legend"])
    _blank_summary(deck_env, "legend")
    code, out, err = _run(call, capsys, "mine")
    assert (code, err) == (0, "") and "要約" not in out and "束" not in out


def test_mine_says_the_bundles_with_no_summary_even_when_no_row_is_held() -> None:
    bundle = {"book": "personal", "id": 7, "name": "map", "entry_count": 3}
    text = waiting_rows_text({"items": [], "missing_summary": [bundle], "provisional_count": 0}, "担当の行はありません")
    assert text.splitlines()[0] == "担当の行はありません" and text.splitlines()[1].startswith("要約の無い束 personal/7  map  (3 行)")
    assert waiting_rows_text({"items": [], "missing_summary": [], "provisional_count": 0}, "担当の行はありません") == "担当の行はありません"
    last = waiting_rows_text({"items": [], "missing_summary": [bundle], "provisional_count": 2}, "x").splitlines()
    assert last[-1].startswith("仮 2 件") and len(last) == 3


def test_a_tab_puts_a_row_in_progress_back_to_provisional_and_mine_marks_it_while_the_tab_goes_on_until_the_operator_confirms_it_against_the_real_doors(deck_env, monkeypatch, capsys) -> None:
    call = _through(deck_env, "ses_deck", monkeypatch)
    ids = make_tree(deck_env)
    assert _run(call, capsys, "start", str(ids["task"]), "--session", "conv-1")[0] == 0
    code, out, err = _run(call, capsys, "provisional", str(ids["task"]), "--proposal", "back", "--summary", "s", "--reason", "r", "--context", "c", "--since-last", "last", "--now", "now", "--if-passed", "then")
    assert code == 2 and "操作者の言葉" in err
    monkeypatch.setattr("backend.routes.deck.operator_quote_is_said", lambda tab, quote: quote == "put them all back")
    code, out, err = _run(call, capsys, "provisional", str(ids["task"]), "--proposal", "back", "--summary", "s", "--reason", "r", "--context", "c", "--since-last", "last", "--now", "now", "--if-passed", "then",
                          "--operator-quote", "put them all back")
    assert (code, err) == (0, "") and out.startswith("仮へ戻しました: 1 件 (束 ")
    mine = _run(call, capsys, "mine")[1]
    line = next(line for line in mine.splitlines() if "Task" in line)
    assert "進行中" in line and "[仮へ戻した行: 形の確定待ち]" in line and "仮へ戻した行 1 件" in mine and "仮 1 件" not in mine
    assert _run(call, capsys, "start", str(ids["task"]), "--session", "conv-2")[0] == 0
    bundle = _run(call, capsys, "proposals")[1].split("/")[1].split()[0]
    assert _run(call, capsys, "decide", bundle, "--operator-quote", "put them all back")[0] == 0
    assert "[仮へ戻した行" not in _run(call, capsys, "mine")[1]
    assert deck_env.client.get(f"/deck/items/personal/{ids['task']}", params={"tab": "ses_deck"}).json()["item"]["state"] == "doing"


def test_origin_and_for_whom_are_options_of_a_row_and_show_says_why_with_the_rows_above_marked() -> None:
    made = plan_of("add", ["project", "P", "--origin", "https://meet.example/notes/1", "--for-whom", "the lead"], "ses_a", "conv-1")
    assert made.body["fields"] == {"level": "project", "title": "P", "origin": "https://meet.example/notes/1", "for_whom": "the lead"}
    body = {"item": {"id": 5, "book": "personal", "level": "task", "title": "T", "state": "todo", "assignee": "me", "purpose": None, "origin": None, "for_whom": None,
                     "why": {"origin": "https://meet.example/notes/1", "purpose": "so the team can look it up", "for_whom": None, "from_above": ["origin", "purpose"],
                             "for_whom_is_operator": True}}, "path": [], "links": [], "totals": {}}
    lines = one_text(body).splitlines()
    assert "  出どころ: https://meet.example/notes/1 (上の行から)" in lines
    assert "  目的: so the team can look it up (上の行から)" in lines
    assert "  誰のため: 操作者" in lines
    assert not any(line.startswith(("  origin", "  purpose", "  for_whom", "  why")) for line in lines)


def test_wait_writes_the_day_it_is_looked_at_next_before_it_moves_the_row() -> None:
    made = plan_of("wait", ["5", "--next-check", "2026-12-23", "--waiting-on", "beta"], "ses_a", "conv-1")
    assert (made.method, made.path, made.body["to"]) == ("POST", "/deck/items/{book}/5/state", "waiting")
    assert made.first is not None and (made.first.method, made.first.body["changes"]) == ("PATCH", {"next_check": "2026-12-23", "waiting_on": "beta"})
    assert plan_of("wait", ["5"], "ses_a", "conv-1").first is None
    changed = plan_of("add", ["task", "T", "--parent", "3", "--due", "2026-12-20", "--due-follows", "deadline:3"], "ses_a", "conv-1")
    assert changed.body["fields"]["due_follows"] == "deadline:3"


def test_labels_add_needs_a_name_and_what_it_gathers_takes_the_row_it_is_told_on_and_the_list_is_said_in_lines() -> None:
    from backend.cli.deck_labels import added_text, labels_text

    for words in (["add", "backend"], ["add", "--note", "x", "--on", "4"], ["add", "a", "b", "--note", "x", "--on", "4"], ["add", "backend", "--on", "4"]):
        with pytest.raises(BadWords):
            plan_of("labels", words, "ses_a", None)
    assert plan_of("labels", ["add", "backend", "--note", "x"], "ses_a", None).body == {"tab": "ses_a", "name": "backend", "note": "x"}
    assert labels_text({"labels": []}).startswith("一覧のラベルはありません")
    assert labels_text({"labels": [{"name": "backend", "note": "the services", "added_by": "ses_a"}]}) == "backend  the services  (ses_a)"
    assert added_text({"added": True}) != added_text({"added": False})


def test_add_takes_labels_split_at_commas_into_the_body_and_not_with_a_proposal() -> None:
    made = plan_of("add", ["task", "T", "--parent", "3", "--due", "2026-12-20", "--label", "backend, ui"], "ses_a", "conv-1")
    assert made.body["labels"] == ["backend", "ui"] and "label" not in made.body["fields"]
    assert "labels" not in plan_of("add", ["task", "T", "--parent", "3"], "ses_a", "conv-1").body
    with pytest.raises(BadWords) as refusal:
        plan_of("add", ["task", "T", "--parent", "3", "--label", "backend", "--proposal", "p", "--summary", "s", "--reason", "r", "--context", "c",
                        "--since-last", "l", "--now", "n", "--if-passed", "i"], "ses_a", "conv-1")
    assert "tabs deck label <番号> <名>" in str(refusal.value)


def _task_options(label: str) -> list[str]:
    return ["add", "task", "Labelled task", "--assignee", "me", "--done-condition", "it works", "--start-planned", "2099-12-02", "--due", "2099-12-20",
            "--label", label]


def test_add_with_a_label_makes_the_row_and_ties_the_label_in_one_request_against_the_real_doors(deck_env, monkeypatch, capsys) -> None:
    call = _through(deck_env, "ses_deck", monkeypatch)
    assert _run(call, capsys, "labels", "add", "backend", "--note", "the services")[0] == 0
    code, out, err = _run(call, capsys, *_task_options("backend"), "--parent", str(holding_project(deck_env)))
    assert (code, err) == (0, "") and out.startswith("書きました: personal#")
    task = int(out.split("#")[1].split()[0])
    row = deck_env.client.get(f"/deck/items/personal/{task}", params={"tab": "ses_deck"}).json()["item"]
    assert row["labels"] == ["backend"]
    events = deck_env.client.get(f"/deck/items/personal/{task}/record", params={"tab": "ses_deck"}).json()["events"]
    assert [event["kind"] for event in events] == ["created", "label_added"]


def test_add_with_a_name_not_on_the_list_is_refused_and_makes_no_row_against_the_real_doors(deck_env, monkeypatch, capsys) -> None:
    call = _through(deck_env, "ses_deck", monkeypatch)
    parent = str(holding_project(deck_env))
    assert _run(call, capsys, "labels", "add", "backend", "--note", "the services")[0] == 0
    before = _run(call, capsys, "list", "--state", "all")[1]
    code, _, err = _run(call, capsys, *_task_options("backend,nowhere"), "--parent", parent)
    assert code == 1 and "label_not_listed:nowhere" in err
    assert _run(call, capsys, "list", "--state", "all")[1] == before


def test_a_book_the_other_machine_keeps_that_does_not_answer_is_said_in_one_line_with_the_machine_why_and_when(deck_env, monkeypatch, capsys) -> None:
    monkeypatch.setenv("PWA_SID", "ses_a")
    refused = {"detail": {"code": "deck_book_unreachable", "message": "x", "params": {"book": "personal", "machine": "home", "why": "asleep", "last_seen": "2026-12-23T01:00:00Z", "sent": False}}}
    code, out, err = _run(lambda *args, **kwargs: (503, refused), capsys, "add", "task", "T", "--parent", "1")
    assert code == 1 and out == "" and err.count("\n") == 1
    assert "[deck_book_unreachable]" in err and "personal" in err and "home" in err and "眠っています" in err and "2026-12-23T01:00:00Z" in err and "打ち直して" in err
    read = {"ok": True, "tier": "t", "books": ["company"], "items": [], "provisional_count": 0, "back_marked": [], "missing_summary": [], "off_rule": [], "changes": [],
            "unreachable_books": [{"book": "personal", "machine": "home", "why": "backend_stopped", "last_seen": None}]}
    code, out, _ = _run(lambda *args, **kwargs: (200, read), capsys, "mine")
    assert code == 0 and "帳面 personal は home の機械に在り、 backend が止まっています。 手元の分だけを出しました" in out
