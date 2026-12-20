"""The sentence the operator writes with a decision of a proposal (`note` of the doors that decide it whole and that take it back): it is kept as a line of the record of each row
the decision went to, and told to the tab that put the proposal forward ("the operator passed the proposal '<summary>': <sentence>"). With no sentence the doors do what they did,
except that the operator's taking a proposal back is told to its tab too."""
from __future__ import annotations

from backend.deck.doors import notice_sender
from backend.deck.notice import NOTE_BREAK, Notice
from backend.deck.vocabulary import NoticeKind
from backend.tests.deck.deck_env import deck_env, made_before_the_rule, make_tree, wait_for  # noqa: F401

SUMMARY = "puts the map screen under the project"
TEXTS = {"reason": "the map is missing", "summary": SUMMARY, "context": "the operator: we need a map", "since_last": "last", "now_state": "now", "if_passed": "then"}
NOTE = "go, but keep the legend small"


def _forward(deck_env, tab: str = "ses_deck") -> tuple[int, list[int]]:
    """A bundle `tab` puts forward with two rows. → its id and the ids of its rows."""
    ids = make_tree(deck_env)
    rows = []
    for title in ("Map screen", "Legend"):
        put = deck_env.client.post("/deck/proposals/personal/rows", json={"tab": tab, "proposal": "map", **TEXTS, "fields": {
            "level": "task", "parent_id": ids["project"], "title": title, "assignee": "me", "owner": "me", "due": "2099-12-10", "done_condition": "it works"}})
        assert put.status_code == 200, put.text
        rows.append(put.json()["item"]["id"])
    return put.json()["proposal"], rows


def _noted(deck_env, item: int) -> list[dict]:
    """The lines of the record of a row that carry the operator's sentence."""
    record = deck_env.screen.get(f"/deck/operator/items/personal/{item}/record")
    assert record.status_code == 200, record.text
    return [line["payload"] for line in record.json()["events"] if line["kind"] == "noted"]


def _states(deck_env) -> dict[str, str]:
    rows = deck_env.screen.get("/deck/operator/items", params={"book": "personal"}).json()["books"][0]["items"]
    return {row["title"]: row["state"] for row in rows}


def test_the_operator_passes_a_proposal_with_a_sentence_kept_in_each_row_and_told_to_the_tab(deck_env):
    proposal, rows = _forward(deck_env)
    decided = deck_env.screen.post(f"/deck/operator/proposals/personal/{proposal}/decide", json={"note": f"  {NOTE}  "})
    assert decided.status_code == 200, decided.text
    assert (decided.json()["settled"], decided.json()["left"], decided.json()["told"]) == (2, 0, ["ses_deck"])
    assert _states(deck_env)["Map screen"] == "todo"
    for row in rows:
        assert _noted(deck_env, row) == [{"proposal": "map", "decision": "decided", "note": NOTE}]
    assert wait_for(lambda: len(deck_env.typed) == 1)
    tab, text = deck_env.typed[0]
    assert tab == "ses_deck" and f"操作者が提案『{SUMMARY}』を通した: {NOTE}" in text and 'kind="decided"' in text


def test_a_decision_with_no_sentence_or_an_empty_one_is_as_it_was(deck_env):
    proposal, rows = _forward(deck_env)
    decided = deck_env.screen.post(f"/deck/operator/proposals/personal/{proposal}/decide", json={"note": "   "})
    assert decided.status_code == 200 and decided.json()["told"] == ["ses_deck"]
    assert [_noted(deck_env, row) for row in rows] == [[], []]
    assert wait_for(lambda: len(deck_env.typed) == 1)
    assert "を操作者が決めました" in deck_env.typed[0][1] and "を通した:" not in deck_env.typed[0][1]
    other, _ = _forward(deck_env)
    assert deck_env.screen.post(f"/deck/operator/proposals/personal/{other}/decide").status_code == 200


def test_a_refused_decision_keeps_no_sentence(deck_env):
    ids = make_tree(deck_env)
    put = deck_env.client.post("/deck/proposals/personal/rows", json={"tab": "ses_deck", "proposal": "bare", **TEXTS, "fields": {
        "level": "task", "parent_id": ids["project"], "title": "Bare", "assignee": "me", "owner": "me", "due": "2099-12-10", "done_condition": "it works"}})
    assert put.status_code == 200, put.text
    made_before_the_rule(deck_env, "Bare", "assignee")
    refused = deck_env.screen.post(f"/deck/operator/proposals/personal/{put.json()['proposal']}/decide", json={"note": NOTE})
    assert refused.status_code in (400, 409) and refused.json()["detail"]["code"] == "deck_refused"
    assert _noted(deck_env, put.json()["item"]["id"]) == [] and deck_env.typed == []


def test_the_operator_takes_a_proposal_of_a_live_tab_back_with_a_sentence_and_the_tab_is_told(deck_env):
    proposal, rows = _forward(deck_env)
    taken = deck_env.screen.post(f"/deck/operator/proposals/personal/{proposal}/withdraw", json={"note": "the legend comes first"})
    assert taken.status_code == 200, taken.text
    assert (taken.json()["taken"], taken.json()["told"]) == (2, ["ses_deck"])
    assert set(_states(deck_env).get(title) for title in ("Map screen", "Legend")) == {"cancelled"}
    assert [_noted(deck_env, row) for row in rows] == [[{"proposal": "map", "decision": "withdrawn", "note": "the legend comes first"}]] * 2
    assert wait_for(lambda: len(deck_env.typed) == 1)
    assert f"操作者が提案『{SUMMARY}』を取り下げた: the legend comes first" in deck_env.typed[0][1] and 'kind="withdrawn"' in deck_env.typed[0][1]


def test_the_operator_takes_a_proposal_back_with_no_sentence_and_the_tab_is_told_it_was(deck_env):
    proposal, rows = _forward(deck_env)
    assert deck_env.screen.post(f"/deck/operator/proposals/personal/{proposal}/withdraw").json()["told"] == ["ses_deck"]
    assert [_noted(deck_env, row) for row in rows] == [[], []]
    assert wait_for(lambda: len(deck_env.typed) == 1)
    assert f"あなたが出した提案 {SUMMARY} (帳面 personal) を操作者が取り下げました" in deck_env.typed[0][1]


def test_a_proposal_whose_tab_is_gone_is_taken_back_and_no_one_is_told(deck_env):
    proposal, _ = _forward(deck_env)
    del deck_env.tabs["ses_deck"]
    taken = deck_env.screen.post(f"/deck/operator/proposals/personal/{proposal}/withdraw", json={"note": NOTE})
    assert taken.status_code == 200 and (taken.json()["taken"], taken.json()["told"]) == (2, [])
    assert deck_env.typed == []


def test_a_tab_that_takes_its_own_proposal_back_or_decides_it_tells_no_one_but_keeps_its_sentence(deck_env, monkeypatch):
    monkeypatch.setattr("backend.routes.deck.operator_quote_is_said", lambda tab, quote: True)
    proposal, rows = _forward(deck_env)
    decided = deck_env.client.post(f"/deck/proposals/personal/{proposal}/decide", json={"tab": "ses_deck", "operator_quote": "go", "note": NOTE})
    assert decided.status_code == 200, decided.text
    assert decided.json()["told"] == [] and _noted(deck_env, rows[0])[0]["note"] == NOTE
    other, others = _forward(deck_env)
    taken = deck_env.client.post(f"/deck/proposals/personal/{other}/withdraw", json={"tab": "ses_deck", "note": "changed my mind"})
    assert taken.status_code == 200 and (taken.json()["taken"], taken.json()["told"]) == (2, [])
    assert _noted(deck_env, others[0])[-1]["note"] == "changed my mind"
    assert deck_env.typed == []


def test_the_sentence_of_a_notice_says_the_proposal_and_the_operators_words_and_the_old_notice_is_as_it_was():
    noted = notice_sender.notice_text(Notice(NoticeKind.DECIDED, "ses_deck", 3, f"{SUMMARY}{NOTE_BREAK}line one{NOTE_BREAK}line two"), "personal")
    assert f"操作者が提案『{SUMMARY}』を通した: line one{NOTE_BREAK}line two" in noted
    old = notice_sender.notice_text(Notice(NoticeKind.DECIDED, "ses_deck", 3, "map"), "personal")
    assert "あなたが出した提案 map (帳面 personal) を操作者が決めました" in old and "を通した:" not in old
