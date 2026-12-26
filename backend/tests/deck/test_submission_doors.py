"""The doors of a review: a tab puts its row out and another tab passes it or sends it back, the operator does both from the screen, each is told once by
the notices, `tabs deck submit|pass|fix` call those doors, and a row of the book another machine keeps goes the same way."""
from __future__ import annotations

import asyncio
import time

import pytest

from backend.cli.deck_plan import BadWords, plan_of
from backend.cli.deck_text import one_text
from backend.deck.doors import notice_sender
from backend.routes import deck_peer_notices
from backend.tests.deck.deck_env import CLIENT_TIER_ID, DECK_TIER_ID, deck_env, make_tree  # noqa: F401
from backend.tests.deck.relay.two_machines import machines  # noqa: F401

SHOWN = "The new column is on the board: https://example.test/page"


def started(env) -> int:
    row = make_tree(env)["task"]
    assert env.client.post(f"/deck/items/personal/{row}/start", json={"tab": "ses_deck", "session_id": "conversation"}).status_code == 200
    env.typed.clear()
    return row


def submit(env, row: int, **body):
    return env.client.post(f"/deck/items/personal/{row}/submit", json={"tab": "ses_deck", "show": SHOWN, **body})


def verdict(env, row: int, tab: str, word: str, **body):
    return env.client.post(f"/deck/items/personal/{row}/review", json={"tab": tab, "verdict": word, **body})


def refused(response) -> tuple[int, list[str]]:
    return response.status_code, response.json()["detail"]["params"]["codes"]


def told(env, tab: str, kind: str) -> list[str]:
    """The messages of `kind` the tab got; the sends run behind the answer, so a little is waited for the first."""
    for _ in range(100):
        found = [text for to, text in env.typed if to == tab and f'kind="{kind}"' in text]
        if found:
            return found
        time.sleep(0.02)
    return []


def test_a_row_goes_to_its_reviewer_and_back_through_the_doors(deck_env):
    row = started(deck_env)
    out = submit(deck_env, row, reviewer="client")
    assert out.status_code == 200, out.text
    assert (out.json()["item"]["state"], out.json()["item"]["reviewer"], out.json()["told"]) == ("review", CLIENT_TIER_ID, [CLIENT_TIER_ID])
    assert len(told(deck_env, "ses_client", "review_asked")) == 1
    assert refused(verdict(deck_env, row, "ses_deck", "pass")) == (403, ["not_the_reviewer"])
    assert refused(deck_env.client.post(f"/deck/items/personal/{row}/state", json={"tab": "ses_deck", "to": "done", "evidence": "https://example.test/pull/1"}))[1] == ["review_not_passed"]

    back = verdict(deck_env, row, "ses_client", "fix", reason="The column is cut")
    assert back.status_code == 200, back.text
    assert back.json()["item"]["state"] == "doing"
    assert "The column is cut" in told(deck_env, "ses_deck", "review_fix")[0]

    assert submit(deck_env, row).status_code == 200
    passed = verdict(deck_env, row, "ses_client", "pass")
    assert passed.json()["item"]["review_passed_at"]
    assert len(told(deck_env, "ses_deck", "review_passed")) == 1
    done = deck_env.client.post(f"/deck/items/personal/{row}/state", json={"tab": "ses_deck", "to": "done", "evidence": "https://example.test/pull/1"})
    assert done.status_code == 200, done.text


def test_a_reviewer_is_named_when_the_row_is_made_and_the_refusals_are_said(deck_env):
    row = started(deck_env)
    assert refused(submit(deck_env, row))[1] == ["missing_field:reviewer"]
    assert refused(submit(deck_env, row, reviewer="me"))[1] == ["reviewer_is_assignee"]
    assert refused(submit(deck_env, row, reviewer="nobody at all"))[1] == ["unknown_assignee:reviewer"]
    set_one = deck_env.client.patch(f"/deck/items/personal/{row}", json={"tab": "ses_deck", "changes": {"reviewer": "client"}})
    assert set_one.json()["item"]["reviewer"] == CLIENT_TIER_ID
    assert refused(deck_env.client.patch(f"/deck/items/personal/{row}", json={"tab": "ses_deck", "changes": {"reviewer": ""}})) == (403, ["reviewer_locked"])
    assert refused(verdict(deck_env, row, "ses_client", "pass")) == (409, ["not_in_review"])


def test_the_operator_reviews_on_their_turn_from_the_screen(deck_env):
    row = started(deck_env)
    assert submit(deck_env, row, reviewer="operator").json()["told"] == []
    turn = deck_env.screen.get("/deck/operator/your-turn").json()
    assert [(entry["item"]["id"], entry["kind"], entry["item"]["review_note"]) for entry in turn["open"]] == [(row, "review", SHOWN)]
    url = f"/deck/operator/items/personal/{row}/review"
    assert refused(deck_env.screen.post(url, json={"verdict": "fix"}))[1] == ["missing_field:reason"]
    assert deck_env.public.post(url, json={"verdict": "pass"}).status_code == 403
    sent_back = deck_env.screen.post(url, json={"verdict": "fix", "reason": "Say which page"})
    assert sent_back.status_code == 200, sent_back.text
    assert "Say which page" in told(deck_env, "ses_deck", "review_fix")[0]
    assert deck_env.screen.get("/deck/operator/your-turn").json()["open"] == []


def test_a_tab_passes_for_the_operator_with_their_words(deck_env):
    row = started(deck_env)
    submit(deck_env, row, reviewer="operator")
    assert refused(verdict(deck_env, row, "ses_deck", "pass")) == (403, ["not_the_reviewer"])
    assert verdict(deck_env, row, "ses_deck", "pass", operator_said=True).status_code == 200


def test_the_row_in_review_is_in_mine_and_shown_with_its_review(deck_env):
    row = started(deck_env)
    submit(deck_env, row, reviewer="client")
    mine = deck_env.client.get("/deck/mine", params={"tab": "ses_deck"}).json()["items"]
    assert [item["state"] for item in mine if item["id"] == row] == ["review"]
    shown = one_text(deck_env.client.get(f"/deck/items/personal/{row}", params={"tab": "ses_deck"}).json())
    assert "レビュー待ち" in shown and f"reviewer: {CLIENT_TIER_ID}" in shown and SHOWN in shown


def test_the_words_of_the_three_commands():
    put_out = plan_of("submit", ["12", "--reviewer", "operator", "--show", SHOWN, "--book", "personal"], "ses_deck", None)
    assert (put_out.method, put_out.path, put_out.body) == ("POST", "/deck/items/personal/12/submit", {"tab": "ses_deck", "reviewer": "operator", "show": SHOWN})
    passed = plan_of("pass", ["personal#12", "--operator-said"], "ses_deck", None)
    assert (passed.path, passed.body) == ("/deck/items/personal/12/review", {"tab": "ses_deck", "verdict": "pass", "operator_said": True})
    fixed = plan_of("fix", ["12", "--reason", "narrow", "--book", "personal"], "ses_deck", None)
    assert fixed.body == {"tab": "ses_deck", "verdict": "fix", "reason": "narrow"}
    assert plan_of("set", ["12", "--reviewer", "operator", "--book", "personal"], "ses_deck", None).body["changes"] == {"reviewer": "operator"}
    with pytest.raises(BadWords):
        plan_of("pass", ["12", "--reason", "no"], "ses_deck", None)


def test_a_review_of_a_row_the_other_machine_keeps_goes_there_and_tells_the_holder(machines):
    machines.client.app.include_router(deck_peer_notices.router)
    row = started(machines)
    out = submit(machines, row, reviewer="operator")
    assert out.status_code == 200, out.text
    assert out.json()["item"]["state"] == "review"
    turn = machines.screen.get("/deck/operator/your-turn").json()
    assert [entry["kind"] for entry in turn["open"]] == ["review"]
    passed = machines.screen.post(f"/deck/operator/items/personal/{row}/review", json={"verdict": "pass"})
    assert passed.status_code == 200, passed.text
    assert passed.json()["item"]["review_passed_at"] and passed.json()["told"] == [DECK_TIER_ID]
    # the holder's tab is this machine's and the verdict was not written by it: the machine that keeps the book carries the notice back (by its patrol here)
    machines.machines.use("home")
    try:
        asyncio.run(notice_sender.resend_owed())
    finally:
        machines.machines.use("company")
    assert len(told(machines, "ses_deck", "review_passed")) == 1
