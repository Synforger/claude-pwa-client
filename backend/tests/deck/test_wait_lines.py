"""A wait that a tab writes on a row keeps the line to the row it waits on: what is refused, what passes, and the mark of a wait that ends at the operator."""
from __future__ import annotations

from datetime import datetime, timezone

import pytest

from backend.cli import deck_text
from backend.cli.deck_plan import plan_of
from backend.deck.item import Item
from backend.deck.link import Link
from backend.deck.rules.marks import all_marks
from backend.deck.rules.operator_waits import operator_waits
from backend.deck.rules.wait_lines import wait_line_problems
from backend.deck.vocabulary import OPERATOR, LinkKind, Mark, State
from backend.tests.deck.builders import HUMAN, project, subtask, tab, task
from backend.tests.deck.deck_env import CLIENT_TIER_ID, DECK_TIER_ID, deck_env, make_tree  # noqa: F401

OWN = "a:tiers/Own"
OTHER = "a:tiers/Other"
ME = tab(OWN, "ses_abc111")
WAITS = task(id=10, assignee=OWN)


def _problems(after: Item, rows=(), links=(), before: Item | None = WAITS, writer=ME, **options) -> list[str]:
    return wait_line_problems(before, after, writer, {row.id: row for row in [after, *rows]}, links, **{"book": "personal", **options})


def _waits(**changes) -> Item:
    return WAITS.with_changes(state=State.WAITING, **changes)


def _line(to: int, item: int = 10) -> Link:
    return Link(LinkKind.DEPENDS, item, to)


@pytest.mark.parametrize("words", [
    {"wait_condition": "personal#12 が済むまで"}, {"waiting_on": "#12"}, {"wait_condition": "#12 の後"},
])
def test_a_wait_that_names_an_open_row_by_number_needs_the_line_to_it(words) -> None:
    other = task(id=12)
    assert _problems(_waits(**words), [other]) == ["wait_line_missing:12"]
    assert _problems(_waits(**words), [other], [_line(12)]) == []
    assert _problems(_waits(**words), [other.with_changes(state=State.DONE)]) == []


@pytest.mark.parametrize("words", ["company#12 の後", "PR #12 の CI", "owner/repo#12", "#999"])
def test_a_number_of_another_book_of_a_pull_request_or_of_no_row_asks_for_no_line(words) -> None:
    assert _problems(_waits(wait_condition=words), [task(id=12)]) == []


def test_a_row_of_a_level_no_line_can_reach_passes() -> None:
    assert _problems(_waits(wait_condition="#12"), [project(id=12)]) == []
    assert _problems(_waits(waiting_on=OTHER, wait_condition="#12"), [project(id=12)]) == []
    assert _problems(_waits(wait_condition="#12"), [task(id=12)], [_line(10, item=12)]) == []


@pytest.mark.parametrize("whom", [OTHER, f"company:{OWN}x", "ses_abc222", "company:ses_abc111x", "tiers/Other", f"{OTHER} の返事"])
def test_a_wait_on_another_tier_or_tab_needs_a_line_to_an_open_row(whom) -> None:
    after = _waits(waiting_on=whom)
    assert _problems(after) == ["wait_line_missing"]
    assert _problems(after, [task(id=12)], [_line(12)]) == []
    assert _problems(after, [task(id=12, state=State.DONE)], [_line(12)]) == ["wait_line_missing"]
    assert _problems(after, links=[Link(LinkKind.DEPENDS, 10, external_db="company")]) == []


@pytest.mark.parametrize("whom", [OWN, "tiers/Own", "ses_abc111", "me", "the release of the library", "a person", None])
def test_a_wait_on_itself_a_person_or_an_outside_event_needs_none(whom) -> None:
    assert _problems(_waits(waiting_on=whom)) == []


def test_a_tab_named_by_its_title_is_another_tab_when_the_door_says_so() -> None:
    assert _problems(_waits(waiting_on="番人"), waits_on_tab=True) == ["wait_line_missing"]


def test_the_operator_the_screen_and_a_row_that_waits_already_are_not_asked() -> None:
    other = task(id=12)
    named = {"wait_condition": "#12"}
    assert _problems(_waits(waiting_on=OPERATOR, **named), [other]) == []
    assert _problems(_waits(question_due="2026-12-24", **named), [other]) == []
    assert _problems(subtask(id=10, assignee=OPERATOR, state=State.WAITING, **named), [other]) == []
    assert _problems(_waits(**named), [other], writer=HUMAN) == []
    assert _problems(_waits(**named), [other], before=_waits()) == []
    assert _problems(_waits(**named), [other], before=WAITS.with_changes(waiting_on="x")) == []
    assert _problems(WAITS.with_changes(state=State.PROVISIONAL, waiting_on=OTHER), before=None) == []
    assert _problems(WAITS.with_changes(wait_condition="#12"), [other]) == []


def test_no_row_passes_both() -> None:
    assert _problems(_waits(waiting_on=OTHER, wait_condition="#12"), [task(id=12)], no_row="the row is not made yet") == []


def test_operator_waits_are_followed_down_the_lines() -> None:
    rows = {row.id: row for row in [task(id=1), task(id=2), task(id=3, state=State.WAITING, waiting_on=OPERATOR),
                                    subtask(id=4, assignee=OPERATOR), task(id=5), task(id=6, state=State.DONE)]}
    links = [_line(2, 1), _line(3, 2), _line(4, 5), _line(3, 6), _line(6, 5), _line(1, 3)]
    assert operator_waits(rows, links) == {1: [3], 2: [3], 5: [4]}
    marks = all_marks(list(rows.values()), datetime(2026, 12, 1).date(), datetime(2026, 12, 1, tzinfo=timezone.utc), links=links)
    assert [item for item, found in marks.items() if Mark.WAITS_ON_OPERATOR in found] == [1, 2, 5]


def test_the_wait_command_sends_the_wait_and_its_line_in_one_call() -> None:
    made = plan_of("wait", ["5", "--next-check", "2026-12-23", "--waiting-on", "beta", "--depends", "personal#12,13"], "ses_a", "conv-1")
    assert (made.method, made.path, made.first) == ("POST", "/deck/items/personal/5/state", None)
    assert made.body == {"tab": "ses_a", "to": "waiting", "next_check": "2026-12-23", "waiting_on": "beta", "depends": [12, 13]}
    assert plan_of("wait", ["5", "--no-row", "not made yet"], "ses_a", "conv-1").body["no_row"] == "not made yet"


def test_the_row_line_says_which_row_waits_for_the_operator() -> None:
    row = {"book": "personal", "id": 10, "level": "task", "state": "waiting", "assignee": "x", "title": "T",
           "marks": ["waits_on_operator"], "operator_waits": [12]}
    assert "待っている相手 personal#12 が操作者の答え待ち" in deck_text.row_line(row)


def _other_task(env, ids: dict[str, int]) -> int:
    return env.client.post("/deck/items", json={"tab": "ses_client", "book": "personal", "fields": {
        "level": "task", "start_planned": "2099-12-01", "due": "2099-12-19", "parent_id": ids["project"], "title": "Other", "assignee": "me",
        "done_condition": "it works"}}).json()["item"]["id"]


def _wait(env, row: int, **words):
    return env.client.post(f"/deck/items/personal/{row}/state", json={"tab": "ses_deck", "to": "waiting", "next_check": "2099-12-02", **words})


def test_the_door_refuses_a_wait_with_no_line_writes_nothing_and_takes_it_with_the_line(deck_env) -> None:
    ids = make_tree(deck_env)
    other = _other_task(deck_env, ids)
    refused = _wait(deck_env, ids["task"], waiting_on=CLIENT_TIER_ID, wait_condition=f"personal#{other}")
    assert refused.status_code == 400, refused.text
    assert refused.json()["detail"]["params"]["codes"] == [f"wait_line_missing:{other}"]
    message = refused.json()["detail"]["message"]
    assert "--depends" in message and "--no-row" in message
    row = deck_env.client.get(f"/deck/items/personal/{ids['task']}", params={"tab": "ses_deck"}).json()
    assert (row["item"]["state"], row["item"]["waiting_on"], row["item"]["next_check"], row["links"]) == ("todo", None, None, [])
    taken = _wait(deck_env, ids["task"], waiting_on=CLIENT_TIER_ID, wait_condition=f"personal#{other}", depends=[other])
    assert taken.status_code == 200, taken.text
    row = deck_env.client.get(f"/deck/items/personal/{ids['task']}", params={"tab": "ses_deck"}).json()
    assert row["item"]["state"] == "waiting" and [(link["kind"], link["other_id"]) for link in row["links"]] == [("depends", other)]


def test_no_row_takes_the_wait_and_keeps_why_in_the_record(deck_env) -> None:
    ids = make_tree(deck_env)
    taken = _wait(deck_env, ids["task"], waiting_on=CLIENT_TIER_ID, no_row="their row is not made yet")
    assert taken.status_code == 200, taken.text
    record = deck_env.client.get(f"/deck/items/personal/{ids['task']}/record", params={"tab": "ses_deck"}).json()["events"]
    assert [line["payload"]["wait_without_row"] for line in record if "wait_without_row" in line["payload"]] == ["their row is not made yet"]


def test_waiting_on_written_by_set_or_add_is_judged_the_same_also_for_a_tab_named_by_its_title(deck_env) -> None:
    ids = make_tree(deck_env)
    patched = deck_env.client.patch(f"/deck/items/personal/{ids['task']}", json={"tab": "ses_deck", "changes": {"waiting_on": "client", "next_check": "2099-12-02"}})
    assert patched.status_code == 400 and patched.json()["detail"]["params"]["codes"] == ["wait_line_missing"]
    added = deck_env.client.post("/deck/items", json={"tab": "ses_deck", "book": "personal", "fields": {
        "level": "task", "start_planned": "2099-12-01", "due": "2099-12-19", "parent_id": ids["project"], "title": "Waits", "assignee": "me",
        "done_condition": "it works", "waiting_on": CLIENT_TIER_ID, "next_check": "2099-12-02"}})
    assert added.status_code == 400 and added.json()["detail"]["params"]["codes"] == ["wait_line_missing"]
    by_screen = deck_env.screen.patch(f"/deck/operator/items/personal/{ids['task']}", json={"changes": {"waiting_on": CLIENT_TIER_ID}})
    assert by_screen.status_code == 200, by_screen.text


def test_a_row_waiting_behind_the_operator_is_answered_with_the_number_it_waits_behind(deck_env) -> None:
    ids = make_tree(deck_env)
    other = _other_task(deck_env, ids)
    deck_env.screen.patch(f"/deck/operator/items/personal/{other}", json={"changes": {"waiting_on": OPERATOR}})
    assert _wait(deck_env, ids["task"], depends=[other]).status_code == 200
    row = deck_env.client.get(f"/deck/items/personal/{ids['task']}", params={"tab": "ses_deck"}).json()["item"]
    assert row["operator_waits"] == [other] and "waits_on_operator" in row["marks"]
    mine = deck_env.client.get("/deck/mine", params={"tab": "ses_deck"}).json()["items"]
    assert [item["operator_waits"] for item in mine if item["id"] == ids["task"]] == [[other]]
    assert DECK_TIER_ID == row["assignee"]
