"""A row of a book with a boundary is not given to a tier that cannot read the book: the write is refused as `assignee_cannot_read_book:<tier id>`
(at the add, the set, and the proposal's add and set), and what cannot be judged passes. A tier whose folder is in another book but that the guard says
reaches the boundary (the tier above several books) can read it: the guard is asked from the folder of the tier, with no session."""
from __future__ import annotations

import asyncio
from pathlib import Path
from types import SimpleNamespace

import pytest

from backend.deck.doors import assignee_book, tier_folders, tier_holder
from backend.deck.doors.tier_folders import folders_of_tier
from backend.deck.store.book_declarations import read_declarations
from backend.tests.deck.deck_env import AGENT, COMPANY_TIER_ID, DECK_TIER, deck_env  # noqa: F401

FIRM_AGENT = "agent_firm"
OVER_AGENT = "agent_over"
OUTSIDE = f"{AGENT}:normal"
INSIDE = f"{FIRM_AGENT}:normal"
OVER = f"{OVER_AGENT}:normal"
GONE = "agent_gone:normal"
WRITER = {"tab": "ses_company", "book": "company"}


@pytest.fixture
def agents(deck_env, monkeypatch) -> None:
    """Three agents on this machine: `agent_a`, whose folder is outside the company's boundary (its own book is `personal`), `agent_firm`,
    whose folder is inside it (its own book is `company`), and `agent_over`, whose folder is outside it too but which the guard says reaches it
    (as the tier above the company's books does)."""
    outside = deck_env.root / "agents" / AGENT
    (outside / DECK_TIER).mkdir(parents=True)
    inside = deck_env.root / "firm" / FIRM_AGENT
    inside.mkdir(parents=True)
    over = deck_env.root / "agents" / OVER_AGENT
    over.mkdir(parents=True)
    monkeypatch.setattr(tier_folders, "tier_agents", lambda: {AGENT: {"cwd": str(outside)}, FIRM_AGENT: {"cwd": str(inside)}, OVER_AGENT: {"cwd": str(over)}})
    company_place = str(deck_env.root / "firm")
    deck_env.guard.answer(covers={"unreadable": {"conv-ses_deck": [company_place], "conv-ses_client": [company_place]}, "reaches": {str(over): [company_place]}})


def _reads(tier_id: str, declaration) -> bool:
    return asyncio.run(assignee_book.tier_reads_book(tier_id, declaration))


def _company_task(deck_env, assignee: str = "me") -> int:
    """A task of the book `company` under a goal and a project, held by `assignee`. → its id."""
    goal = deck_env.screen.post("/deck/operator/items", json={"book": "company", "fields": {
        "level": "goal", "title": "Goal", "deadline": "2099-12-31", "deadline_with": "the operator", "due": "2099-12-28", "done_condition": "shipped"}})
    project = deck_env.client.post("/deck/items", json={**WRITER, "operator_said": True, "fields": {
        "level": "project", "for_whom": "the team", "origin": "https://example.test/talk", "parent_id": goal.json()["item"]["id"], "title": "Project", "owner": "me", "deliverable": "a repo",
        "done_condition": "merged", "purpose": "to ship", "start_planned": "2099-12-01", "due": "2099-12-25"}})
    return _add(deck_env, assignee, parent=project.json()["item"]["id"]).json()["item"]["id"]


def _add(deck_env, assignee: str, parent: int | None = None, title: str = "Task"):
    fields = {"level": "task", "parent_id": parent, "title": title, "assignee": assignee, "done_condition": "it works", "start_planned": "2099-12-01", "due": "2099-12-20"}
    return deck_env.client.post("/deck/items", json={**WRITER, "fields": fields})


def _parent_of(deck_env, item: int) -> int:
    return deck_env.client.get(f"/deck/items/company/{item}", params=WRITER).json()["item"]["parent_id"]


def _codes(response) -> list[str]:
    return response.json()["detail"]["params"]["codes"]


def _titles(deck_env) -> list[str]:
    return [row["title"] for row in deck_env.client.get("/deck/items", params={**WRITER, "state": "all"}).json()["items"]]


def test_a_row_of_a_book_with_a_boundary_is_not_made_for_a_tier_whose_own_book_is_another(deck_env, agents):
    parent = _parent_of(deck_env, _company_task(deck_env))
    refused = _add(deck_env, OUTSIDE, parent=parent, title="Given")
    assert (refused.status_code, refused.json()["detail"]["code"]) == (409, "deck_refused")
    assert _codes(refused) == [f"assignee_cannot_read_book:{OUTSIDE}"] and "Given" not in _titles(deck_env)


def test_the_assignee_of_a_row_is_not_set_to_a_tier_that_cannot_read_its_book(deck_env, agents):
    task = _company_task(deck_env)
    refused = deck_env.client.patch(f"/deck/items/company/{task}", json={"tab": "ses_company", "changes": {"assignee": f"{AGENT}:{DECK_TIER}"}})
    assert refused.status_code == 409 and _codes(refused) == [f"assignee_cannot_read_book:{AGENT}:{DECK_TIER}"]
    assert deck_env.client.get(f"/deck/items/company/{task}", params=WRITER).json()["item"]["assignee"] == COMPANY_TIER_ID


@pytest.mark.parametrize("assignee", [INSIDE, OVER, "me", "operator", GONE, "tiers/Company"])
def test_a_tier_that_reads_the_book_and_what_cannot_be_judged_are_let_through(deck_env, agents, assignee):
    task = _company_task(deck_env)
    parent = _parent_of(deck_env, task)
    fields = {"level": "task", "parent_id": parent, "title": "Fine", "assignee": assignee, "done_condition": "it works", "start_planned": "2099-12-01", "due": "2099-12-20"}
    if assignee == "operator":
        fields = {**fields, "level": "subtask", "parent_id": task}
    made = deck_env.client.post("/deck/items", json={**WRITER, "fields": fields})
    assert made.status_code == 200, made.json()


def test_a_book_with_no_boundary_takes_any_tier_as_the_assignee(deck_env, agents):
    goal = deck_env.screen.post("/deck/operator/items", json={"book": "personal", "fields": {
        "level": "goal", "title": "Goal", "deadline": "2099-12-31", "deadline_with": "the operator", "due": "2099-12-28", "done_condition": "shipped"}})
    project = deck_env.client.post("/deck/items", json={"tab": "ses_deck", "book": "personal", "operator_said": True, "fields": {
        "level": "project", "for_whom": "the team", "origin": "https://example.test/talk", "parent_id": goal.json()["item"]["id"], "title": "Project", "owner": "me", "deliverable": "a repo",
        "done_condition": "merged", "purpose": "to ship", "start_planned": "2099-12-01", "due": "2099-12-25"}})
    made = deck_env.client.post("/deck/items", json={"tab": "ses_deck", "book": "personal", "fields": {
        "level": "task", "parent_id": project.json()["item"]["id"], "title": "Anywhere", "assignee": INSIDE, "done_condition": "x", "start_planned": "2099-12-01", "due": "2099-12-20"}})
    assert made.status_code == 200


def test_a_row_put_forward_as_a_proposal_is_refused_the_same_way(deck_env, agents):
    task = _company_task(deck_env)
    parent = _parent_of(deck_env, task)
    texts = {"reason": "r", "summary": "s", "context": "c", "since_last": "last", "now_state": "now", "if_passed": "then", "proposal": "give"}
    added = deck_env.client.post("/deck/proposals/company/rows", json={"tab": "ses_company", **texts, "fields": {
        "level": "task", "parent_id": parent, "title": "Put forward", "assignee": OUTSIDE, "done_condition": "x", "start_planned": "2099-12-01", "due": "2099-12-20"}})
    assert added.status_code == 409 and _codes(added) == [f"assignee_cannot_read_book:{OUTSIDE}"]


def test_a_write_that_names_no_assignee_is_not_judged(deck_env, agents):
    task = _company_task(deck_env)
    renamed = deck_env.client.patch(f"/deck/items/company/{task}", json={"tab": "ses_company", "changes": {"title": "Renamed"}})
    assert renamed.status_code == 200


def test_a_tier_whose_folder_is_not_on_this_machine_is_not_judged(deck_env, agents):
    assert folders_of_tier(f"{AGENT}:tiers/Nowhere") is None
    assert folders_of_tier("operator") is None
    assert folders_of_tier(GONE) is None
    assert folders_of_tier(OUTSIDE).tier_folder == Path(deck_env.root / "agents" / AGENT)


def test_a_tier_that_cannot_read_a_book_is_not_the_tier_that_holds_it(deck_env, agents):
    company = read_declarations().find("company")
    assert [_reads(tier_id, company) for tier_id in (OUTSIDE, INSIDE, OVER, GONE, "me")] == [False, True, True, True, True]
    assert _reads(OUTSIDE, read_declarations().find("personal"))


def test_the_tab_a_question_moves_to_is_never_one_of_a_tier_that_cannot_read_its_book(deck_env, agents, monkeypatch):
    monkeypatch.setattr(tier_holder, "tier_agents", tier_folders.tier_agents)
    placed: list[tuple[str, str]] = []
    monkeypatch.setattr(tier_holder, "place_tab", lambda agent_id, tier: placed.append((agent_id, tier)) or SimpleNamespace(id="ses_placed"))
    company = read_declarations().find("company")
    # `ses_deck` (a tab of the tier the row names) and the tab of the agent's `normal` stand outside the boundary of the company's book
    assert asyncio.run(tier_holder.holder_tab([f"{AGENT}:{DECK_TIER}"], company)) == "ses_placed"
    assert placed == [(FIRM_AGENT, "normal")]


def test_a_tier_that_reaches_several_books_is_the_assignee_of_each_and_the_guard_is_asked_from_its_folder_with_no_session(deck_env, agents):
    made = _add(deck_env, OVER, parent=_parent_of(deck_env, _company_task(deck_env)), title="Over")
    assert made.status_code == 200 and made.json()["item"]["assignee"] == OVER
    asked = [call["flags"] for call in deck_env.guard.calls("covers") if call["flags"]["--to"] == assignee_book.NO_SESSION]
    assert asked == [{"--to": assignee_book.NO_SESSION, "--covers-place": str(deck_env.root / "firm"), "--folder": str(deck_env.root / "agents" / OVER_AGENT)}]


def test_the_guard_is_not_asked_about_a_tier_whose_folder_is_in_the_boundary_of_the_book(deck_env, agents):
    assert _reads(INSIDE, read_declarations().find("company")) and not deck_env.guard.calls("covers")


def test_a_tier_the_guard_does_not_say_may_read_the_place_is_refused_whatever_else_is_asked_of_it(deck_env, agents):
    deck_env.guard.answer(covers={"reaches": {}})
    assert not _reads(OVER, read_declarations().find("company"))


def test_a_guard_that_cannot_run_or_is_not_there_judges_by_the_folder_only(deck_env, agents, monkeypatch):
    company = read_declarations().find("company")
    assert _reads(OVER, company)
    deck_env.guard.configure(deck_covers_check=["/nonexistent/guard", "{session}", "{place}", "{folder}"])
    assert [_reads(tier_id, company) for tier_id in (OVER, INSIDE)] == [False, True]
    monkeypatch.setattr(assignee_book, "covers_command", lambda: None)
    assert [_reads(tier_id, company) for tier_id in (OVER, INSIDE)] == [False, True]


def test_the_tab_a_question_moves_to_may_be_the_tab_of_a_tier_that_reaches_the_book(deck_env, agents, monkeypatch):
    monkeypatch.setattr(tier_holder, "tier_agents", tier_folders.tier_agents)
    placed: list[tuple[str, str]] = []
    monkeypatch.setattr(tier_holder, "place_tab", lambda agent_id, tier: placed.append((agent_id, tier)) or SimpleNamespace(id="ses_placed"))
    company = read_declarations().find("company")
    assert asyncio.run(tier_holder.holder_tab([OVER], company)) == "ses_placed" and placed == [(OVER_AGENT, "normal")]
