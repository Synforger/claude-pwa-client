"""The one door of "to the conversation" of a proposal: the tab that put it forward when it is there (a sleeping one is woken); when it is gone,
the tab of the tier that made the bundle (placed when it was closed), which takes the proposal over and is told; for a bundle made before the tier
was kept, the tier of the owner of its first row. A proposal nobody holds is refused, and one that is not there is told so."""
from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from backend._common.state import SessionDef
from backend.deck.doors import tab_opener, tier_holder
from backend.tests.deck.deck_env import AGENT, DECK_TIER, DECK_TIER_ID, add_child_tab, deck_env, make_tree, wait_for  # noqa: F401

TEXTS = {"reason": "the map is missing", "summary": "puts the map screen under the project", "context": "the operator: we need a map"}


@pytest.fixture
def woken(monkeypatch) -> list[str]:
    started: list[str] = []

    async def wake(tab_id: str) -> bool:
        started.append(tab_id)
        return False

    monkeypatch.setattr(tab_opener, "wake_tab", wake)
    return started


def _proposal(deck_env, tab: str = "ses_deck") -> tuple[int, dict]:
    """A bundle `tab` puts forward (one row under the project). → its id and the ids of the tree."""
    ids = make_tree(deck_env)
    put = deck_env.client.post("/deck/proposals/personal/rows", json={"tab": tab, "proposal": "map", **TEXTS, "fields": {
        "level": "task", "parent_id": ids["project"], "title": "Map screen", "assignee": "me", "owner": "me", "due": "2099-12-10", "done_condition": "it works"}})
    assert put.status_code == 200, put.text
    return put.json()["proposal"], ids


def _open(deck_env, proposal: int, book: str = "personal"):
    return deck_env.screen.post(f"/deck/operator/proposals/{book}/{proposal}/conversation")


def _forget_tier(deck_env) -> None:
    """Make the bundle one that was made before the tier was kept."""
    with sqlite3.connect(deck_env.root / "state" / "personal.sqlite") as connection:
        connection.execute("UPDATE proposals SET tier = '', summary = '', context = ''")


def _set_tier(deck_env, tier_id: str) -> None:
    """Make the bundle one that the tier `tier_id` made."""
    with sqlite3.connect(deck_env.root / "state" / "personal.sqlite") as connection:
        connection.execute("UPDATE proposals SET tier = ?", (tier_id,))


def _disown(deck_env, title: str | None = None) -> None:
    """Make the owner and assignee of the rows (of the row `title` alone, when given) a name that is no tier's."""
    with sqlite3.connect(deck_env.root / "state" / "personal.sqlite") as connection:
        connection.execute("UPDATE items SET owner = 'me', assignee = 'me'" + (" WHERE title = ?" if title else ""), (title,) if title else ())


def _put_second_row(deck_env, ids: dict, tab: str, owner: str) -> None:
    """A second row `tab` puts in the bundle `map`, owned by `owner`."""
    put = deck_env.client.post("/deck/proposals/personal/rows", json={"tab": tab, "proposal": "map", **TEXTS, "fields": {
        "level": "task", "parent_id": ids["project"], "title": "Legend", "assignee": "me", "owner": owner, "due": "2099-12-10", "done_condition": "it works"}})
    assert put.status_code == 200, put.text


def record_placing(deck_env, monkeypatch) -> list[tuple[str, str]]:
    """The tab of a tier that was closed is placed by a list: what was asked to be placed (agent, tier) is the list returned."""
    placed: list[tuple[str, str]] = []

    def place(agent_id: str, tier: str) -> SessionDef:
        placed.append((agent_id, tier))
        meta = SessionDef(id="ses_placed", agent_id=agent_id, title="placed", created_at=0, tier=tier, tier_tab=tier)
        deck_env.tabs[meta.id] = meta
        return meta

    monkeypatch.setattr(tier_holder, "place_tab", place)
    return placed


def _place(deck_env, monkeypatch, tiers: tuple[str, ...] = ("normal", DECK_TIER)) -> list[tuple[str, str]]:
    """The tab of a tier that was closed is placed by a list, and the agent's folder has the tiers `tiers`."""
    placed = record_placing(deck_env, monkeypatch)
    monkeypatch.setattr(tier_holder, "tier_agents", lambda: {AGENT: {"cwd": "/agent"}})
    monkeypatch.setattr(tier_holder, "folder_tiers", lambda folder: list(tiers))
    return placed


#: The tier of the agent's tree that a book with a boundary stands in (two tiers down, as a company's folder sits in the agent's tree)
PLACE_TIER = "tiers/Company/tiers/Sales"


def agent_tree(deck_env, monkeypatch) -> Path:
    """The agent's own folder on disk, with the tiers `tiers/AP/tiers/Deck`, `tiers/Company` and `PLACE_TIER`, as the one agent of this machine."""
    folder = deck_env.root / "agent_tree"
    for tier in (DECK_TIER, PLACE_TIER):
        (folder / tier).mkdir(parents=True)
    monkeypatch.setattr(tier_holder, "tier_agents", lambda: {AGENT: {"cwd": str(folder)}})
    return folder


def stand_book_in(deck_env, place: Path) -> str:
    """Declare the book `hub`, a book with a boundary that stands for the folder `place` as a company's book stands in its folder, over the file of
    the book `personal` (so the rows the tests make are in it). → its name. The agent of this machine is not in its boundary, and `personal` is
    its own book."""
    (deck_env.root / "books" / "hub.txt").write_text(f"hub {deck_env.root / 'state' / 'personal.sqlite'} {place} hub\n")
    return "hub"


def put_tab_in_tier(deck_env, tab_id: str, tier: str) -> None:
    """A tab of the agent that works in `tier`."""
    deck_env.tabs[tab_id] = SessionDef(id=tab_id, agent_id=AGENT, title=tab_id, created_at=0, tier=tier)


def test_a_proposal_whose_tab_is_there_opens_that_tab_and_takes_nothing_over(deck_env, woken):
    proposal, _ = _proposal(deck_env)
    answer = _open(deck_env, proposal)
    assert answer.status_code == 200 and answer.json()["tab"] == "ses_deck" and answer.json()["taken_over"] is False
    assert woken == ["ses_deck"] and deck_env.typed == []


def test_a_proposal_whose_tab_is_gone_goes_to_the_head_tab_of_its_tier_which_takes_it_over_and_is_told(deck_env, woken):
    child = add_child_tab(deck_env)
    proposal, _ = _proposal(deck_env, child)
    del deck_env.tabs[child]
    answer = _open(deck_env, proposal)
    assert answer.status_code == 200 and answer.json()["tab"] == "ses_deck" and answer.json()["taken_over"] is True
    assert wait_for(lambda: deck_env.typed) and deck_env.typed[0][0] == "ses_deck"
    assert 'kind="proposal_asking"' in deck_env.typed[0][1] and TEXTS["summary"] in deck_env.typed[0][1]
    mine = deck_env.client.get("/deck/proposals", params={"tab": "ses_deck"}).json()["proposals"]
    assert [bundle["id"] for bundle in mine] == [proposal]


def test_a_tier_whose_tab_was_closed_gets_its_tab_placed(deck_env, woken, monkeypatch):
    proposal, _ = _proposal(deck_env)
    del deck_env.tabs["ses_deck"]
    placed = _place(deck_env, monkeypatch)
    answer = _open(deck_env, proposal)
    assert answer.status_code == 200 and answer.json()["tab"] == "ses_placed" and placed == [(AGENT, DECK_TIER)]


def test_a_bundle_made_before_the_tier_was_kept_goes_to_the_tier_of_the_owner_of_its_first_row(deck_env, woken):
    child = add_child_tab(deck_env)
    proposal, _ = _proposal(deck_env, child)
    _forget_tier(deck_env)
    del deck_env.tabs[child]
    shown = deck_env.screen.get("/deck/operator/your-turn").json()["proposals"]
    assert [(b["summary"], b["context"], b["tier"]) for b in shown] == [("", "", DECK_TIER_ID)]
    answer = _open(deck_env, proposal)
    assert answer.status_code == 200 and answer.json()["tab"] == "ses_deck" and answer.json()["taken_over"] is True


def test_a_proposal_nobody_holds_is_refused_with_its_own_code(deck_env, woken, monkeypatch):
    proposal, _ = _proposal(deck_env)
    del deck_env.tabs["ses_deck"]
    monkeypatch.setattr(tier_holder, "tier_agents", lambda: {})
    refused = _open(deck_env, proposal)
    assert refused.status_code == 409 and refused.json()["detail"]["code"] == "deck_no_conversation"


def test_a_proposal_that_is_not_there_is_told_so_and_the_door_is_closed_to_the_tabs(deck_env, woken):
    assert _open(deck_env, 9999).json()["detail"]["code"] == "deck_not_found"
    assert deck_env.public.post("/deck/operator/proposals/personal/1/conversation").status_code == 403


# The press always moves to some conversation while a tab can be had on this machine for the book: the three ways a tier gave none before.

def test_a_bundle_with_no_tier_and_no_owner_of_a_tier_shape_goes_to_the_normal_tab_of_an_agent_of_the_book(deck_env, woken, monkeypatch):
    child = add_child_tab(deck_env)
    proposal, _ = _proposal(deck_env, child)
    _forget_tier(deck_env)
    _disown(deck_env)
    del deck_env.tabs[child]
    del deck_env.tabs["ses_deck"]
    placed = _place(deck_env, monkeypatch)
    answer = _open(deck_env, proposal)
    assert answer.status_code == 200 and answer.json()["tab"] == "ses_placed" and answer.json()["taken_over"] is True
    assert placed == [(AGENT, "normal")]


def test_a_tier_of_an_agent_that_does_not_start_tabs_here_goes_to_the_normal_tab_of_an_agent_that_does(deck_env, woken, monkeypatch):
    child = add_child_tab(deck_env)
    proposal, _ = _proposal(deck_env, child)
    _set_tier(deck_env, "agent_elsewhere:tiers/AP/tiers/Deck")
    _disown(deck_env)
    del deck_env.tabs[child]
    del deck_env.tabs["ses_deck"]
    placed = _place(deck_env, monkeypatch)
    answer = _open(deck_env, proposal)
    assert answer.status_code == 200 and answer.json()["tab"] == "ses_placed" and placed == [(AGENT, "normal")]


def test_a_tier_the_folder_has_no_longer_goes_up_to_the_tier_above_that_has_a_tab(deck_env, woken):
    child = add_child_tab(deck_env)
    proposal, _ = _proposal(deck_env, child)
    _set_tier(deck_env, f"{AGENT}:{DECK_TIER}/tiers/Gone")
    _disown(deck_env)
    del deck_env.tabs[child]
    answer = _open(deck_env, proposal)
    assert answer.status_code == 200 and answer.json()["tab"] == "ses_deck" and answer.json()["taken_over"] is True
    assert wait_for(lambda: deck_env.typed) and 'kind="proposal_asking"' in deck_env.typed[0][1]


def test_a_tier_the_folder_has_no_longer_goes_up_to_the_nearest_tier_above_that_can_be_placed(deck_env, woken, monkeypatch):
    child = add_child_tab(deck_env)
    proposal, _ = _proposal(deck_env, child)
    _set_tier(deck_env, f"{AGENT}:tiers/AP/tiers/Gone")
    _disown(deck_env)
    del deck_env.tabs[child]
    del deck_env.tabs["ses_deck"]
    placed = _place(deck_env, monkeypatch, ("normal", "tiers/AP"))
    answer = _open(deck_env, proposal)
    assert answer.status_code == 200 and answer.json()["tab"] == "ses_placed" and placed == [(AGENT, "tiers/AP")]


def test_every_row_of_the_bundle_names_a_tier_not_only_the_first(deck_env, woken):
    child = add_child_tab(deck_env)
    proposal, ids = _proposal(deck_env, child)
    _put_second_row(deck_env, ids, child, DECK_TIER_ID)
    _forget_tier(deck_env)
    _disown(deck_env, "Map screen")
    del deck_env.tabs[child]
    answer = _open(deck_env, proposal)
    assert answer.status_code == 200 and answer.json()["tab"] == "ses_deck" and answer.json()["taken_over"] is True


def test_a_proposal_is_refused_only_when_no_agent_of_this_machine_can_hold_it(deck_env, woken, monkeypatch):
    proposal, _ = _proposal(deck_env)
    del deck_env.tabs["ses_deck"]
    _forget_tier(deck_env)
    monkeypatch.setattr(tier_holder, "tier_agents", lambda: {})
    refused = _open(deck_env, proposal)
    assert refused.status_code == 409 and refused.json()["detail"]["code"] == "deck_no_conversation"


# A book with a boundary stands in a folder of the agent's tree: when no tier the bundle names is here, the tier of that folder holds it.

def _bundle_of_a_tier_not_here(deck_env, tree: Path) -> int:
    """A bundle (of a book that stands in `PLACE_TIER`'s folder) made by a tier of an agent that does not start tabs here."""
    stand_book_in(deck_env, tree / PLACE_TIER)
    proposal, _ = _proposal(deck_env)
    _set_tier(deck_env, "agent_elsewhere:tiers/Company/tiers/Sales")
    _disown(deck_env)
    del deck_env.tabs["ses_deck"]
    return proposal


def test_a_bundle_of_a_book_with_a_boundary_goes_to_the_tab_of_the_tier_that_holds_its_place_when_the_tiers_it_names_are_not_here(deck_env, woken, monkeypatch):
    tree = agent_tree(deck_env, monkeypatch)
    proposal = _bundle_of_a_tier_not_here(deck_env, tree)
    put_tab_in_tier(deck_env, "ses_company_head", "tiers/Company")
    put_tab_in_tier(deck_env, "ses_sales", PLACE_TIER)
    answer = _open(deck_env, proposal, "hub")
    assert answer.status_code == 200 and answer.json()["tab"] == "ses_sales" and answer.json()["taken_over"] is True


def test_a_bundle_that_names_no_tier_goes_the_same_way(deck_env, woken, monkeypatch):
    tree = agent_tree(deck_env, monkeypatch)
    stand_book_in(deck_env, tree / PLACE_TIER)
    proposal, _ = _proposal(deck_env)
    _forget_tier(deck_env)
    _disown(deck_env)
    del deck_env.tabs["ses_deck"]
    put_tab_in_tier(deck_env, "ses_sales", PLACE_TIER)
    answer = _open(deck_env, proposal, "hub")
    assert answer.status_code == 200 and answer.json()["tab"] == "ses_sales" and answer.json()["taken_over"] is True


def test_the_tier_that_holds_the_place_gets_its_tab_placed_when_it_has_none(deck_env, woken, monkeypatch):
    tree = agent_tree(deck_env, monkeypatch)
    proposal = _bundle_of_a_tier_not_here(deck_env, tree)
    placed = record_placing(deck_env, monkeypatch)
    answer = _open(deck_env, proposal, "hub")
    assert answer.status_code == 200 and answer.json()["tab"] == "ses_placed" and placed == [(AGENT, PLACE_TIER)]


def test_a_book_whose_place_is_in_no_tier_goes_to_the_normal_tab_as_before(deck_env, woken, monkeypatch):
    agent_tree(deck_env, monkeypatch)
    proposal, _ = _proposal(deck_env)
    _set_tier(deck_env, "agent_elsewhere:tiers/Company/tiers/Sales")
    _disown(deck_env)
    del deck_env.tabs["ses_deck"]
    placed = record_placing(deck_env, monkeypatch)
    answer = _open(deck_env, proposal)
    assert answer.status_code == 200 and answer.json()["tab"] == "ses_placed" and placed == [(AGENT, "normal")]
