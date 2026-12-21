"""The operator's screen reads what a goal and a project come to (`derived_state`, `progress`, `situation` on the rows of the list) and the timeline of a page."""
from __future__ import annotations

from backend.tests.deck.builders import ACTUALS
from backend.tests.deck.deck_env import deck_env, make_tree  # noqa: F401

DONE_AT = "2026-12-21T03:05:00+00:00"
EVIDENCE = "It is on the screen.\n\nPR #518\nd5cb6281"


def _done(env, row: int, *, at: str = DONE_AT, evidence: str = EVIDENCE) -> None:
    assert env.client.post(f"/deck/items/personal/{row}/start", json={"tab": "ses_deck", "session_id": "sess-a"}).status_code == 200
    assert env.client.post(f"/deck/items/personal/{row}/actual", json={"tab": "ses_deck", "head_pct": ACTUALS["actual_head_pct"], "hours": 1.0}).status_code == 200
    moved = env.screen.post(f"/deck/operator/items/personal/{row}/state", json={"to": "done", "evidence": evidence, "at": at})
    assert moved.status_code == 200


def _rows(env) -> dict[int, dict]:
    picture = next(book for book in env.screen.get("/deck/operator/items").json()["books"] if book["name"] == "personal")
    return {row["id"]: row for row in picture["items"]}


def test_a_project_carries_what_it_comes_to_a_theme_carries_its_counts_and_a_task_carries_none(deck_env):
    ids = make_tree(deck_env)
    before = _rows(deck_env)
    assert before[ids["project"]]["derived_state"] == "todo" and before[ids["project"]]["theme_counts"] is None
    assert before[ids["project"]]["progress"]["total"] == 1 and before[ids["project"]]["situation"]["level"] == "on_track"
    assert (before[ids["goal"]]["derived_state"], before[ids["goal"]]["progress"], before[ids["goal"]]["situation"]) == (None, None, None)
    assert before[ids["goal"]]["theme_counts"] == {"open": 2, "late": 0}
    assert (before[ids["goal"]]["theme_ids"], before[ids["project"]]["theme_ids"], before[ids["task"]]["theme_ids"]) == ([], [ids["goal"]], [])
    assert (before[ids["goal"]]["milestone_ids"], before[ids["project"]]["milestone_ids"]) == ([], [])
    assert before[ids["task"]]["derived_state"] is None and before[ids["task"]]["progress"] is None and before[ids["task"]]["situation"] is None
    _done(deck_env, ids["task"])
    after = _rows(deck_env)
    assert (after[ids["project"]]["derived_state"], after[ids["goal"]]["derived_state"]) == ("done_ready", None)
    assert after[ids["goal"]]["theme_counts"] == {"open": 1, "late": 0}
    assert after[ids["project"]]["progress"]["done"] == 1 and after[ids["project"]]["progress"]["estimate_pct"] == 3.0
    assert after[ids["project"]]["state"] != "done"


def test_the_timeline_of_a_goal_gathers_what_was_done_and_decided_under_it_in_japan_time_newest_first(deck_env):
    ids = make_tree(deck_env)
    logged = deck_env.client.post(f"/deck/items/personal/{ids['task']}/log", json={"tab": "ses_deck", "what": "Compared", "decided": "Keep the table"})
    assert logged.status_code == 200
    _done(deck_env, ids["task"])
    entries = deck_env.screen.get(f"/deck/operator/items/personal/{ids['goal']}/timeline").json()
    # The decision is written now and the closing is put in the past, so the decision is the newer.
    assert [(entry["kind"], entry["item_id"], entry["title"]) for entry in entries] == [("decided", ids["task"], "Task"), ("done", ids["task"], "Task")]
    done = next(entry for entry in entries if entry["kind"] == "done")
    assert done == {"at": "2026-12-21T12:05:00+09:00", "kind": "done", "item_id": ids["task"], "title": "Task", "line": "It is on the screen.",
                    "refs": ["PR #518", "d5cb6281"]}
    decided = next(entry for entry in entries if entry["kind"] == "decided")
    assert (decided["line"], decided["refs"]) == ("Keep the table", []) and decided["at"].endswith("+09:00")
    assert deck_env.screen.get(f"/deck/operator/items/personal/{ids['project']}/timeline").json() == entries


def test_a_row_that_is_not_there_is_not_found_and_so_is_a_book_that_is_not_declared(deck_env):
    ids = make_tree(deck_env)
    missing = deck_env.screen.get("/deck/operator/items/personal/999999/timeline")
    assert missing.status_code == 404 and missing.json()["detail"]["code"] == "deck_not_found"
    assert deck_env.screen.get(f"/deck/operator/items/nowhere/{ids['goal']}/timeline").status_code == 404
    assert deck_env.screen.get(f"/deck/operator/items/personal/{ids['goal']}/timeline").json() == []
