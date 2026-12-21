"""A tier whose folder path holds a word the guard keeps out of a book with a boundary is written in that book under its outward name (the guard's
`--roles`), and is still the tier it names: the row is made, its owner and assignee fields hold the outward name, the guard is asked about that
name and never about the word, `tabs deck mine` and the judgement of who reads the book count the row as the tier's, and a book with no
boundary is written as it always was."""
from __future__ import annotations

import asyncio
import json
import sqlite3
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

from backend.deck.doors import assignee_book, book_parties, open_books, tier_folders
from backend.deck.rules.party_form import IDENTITY, PartyForm
from backend.deck.store.book_declarations import read_declarations
from backend.tests.deck.deck_env import AGENT, DECK_TIER, deck_env, wait_for  # noqa: F401

SECRET = "tiers/Secret"
SECRET_ID = f"{AGENT}:{SECRET}"
OUTWARD = "Outer"
OUTWARD_ID = f"{AGENT}:tiers/{OUTWARD}"
WRITER = {"tab": "ses_company", "book": "company"}
SECRET_TAB = {"tab": "ses_secret", "book": "company"}


@pytest.fixture
def secret_tier(deck_env, monkeypatch):
    """A tier of `agent_a` whose folder is named `Secret`, which the guard keeps out of the company's book, has a tab of its own, and reaches the
    book (as the tier above the company's books does). → the folder of the tier."""
    agent_folder = deck_env.root / "agents" / AGENT
    folder = agent_folder / SECRET
    folder.mkdir(parents=True)
    (agent_folder / DECK_TIER).mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(tier_folders, "tier_agents", lambda: {AGENT: {"cwd": str(agent_folder)}})
    from backend._common.state import SessionDef
    deck_env.tabs["ses_secret"] = SessionDef(id="ses_secret", agent_id=AGENT, title="secret", created_at=0, tier=SECRET)
    company_place = str(deck_env.root / "firm")
    deck_env.guard.answer(covers={"unreadable": {"conv-ses_deck": [company_place], "conv-ses_client": [company_place]},
                                  "reaches": {str(folder): [company_place]}},
                          write={"refuse_containing": "Secret", "reason": "a name of a boundary the reader does not know"})
    return folder


def _outward(deck_env, folder: Path) -> None:
    deck_env.guard.answer(roles={"names": {OUTWARD: str(folder)}})


def _task(deck_env, assignee: str, book: str = "company", tab: str = "ses_company", title: str = "Task"):
    """A task of `book` under a goal and a project, given to `assignee`. → the response that makes the task."""
    goal = deck_env.screen.post("/deck/operator/items", json={"book": book, "fields": {
        "level": "goal", "title": "Goal", "deadline": "2099-12-31", "deadline_with": "the operator", "due": "2099-12-28", "done_condition": "shipped"}})
    project = deck_env.client.post("/deck/items", json={"tab": tab, "book": book, "operator_said": True, "fields": {
        "level": "project", "for_whom": "the team", "origin": "https://example.test/talk", "parent_id": goal.json()["item"]["id"], "title": "Project", "owner": "me", "deliverable": "a repo",
        "done_condition": "merged", "purpose": "to ship", "start_planned": "2099-12-01", "due": "2099-12-25"}})
    assert project.status_code == 200, project.json()
    return deck_env.client.post("/deck/items", json={"tab": tab, "book": book, "fields": {
        "level": "task", "parent_id": project.json()["item"]["id"], "title": title, "assignee": assignee, "done_condition": "it works",
        "start_planned": "2099-12-01", "due": "2099-12-20", "estimate_head_pct": 1, "estimate_children_pct": 0, "estimate_hours": 1}})


def _kept(deck_env, book: str, item: int, column: str) -> str:
    """What the file of the book holds in `column` of the row `item`."""
    declaration = read_declarations().find(book)
    with sqlite3.connect(declaration.database_file) as connection:
        return connection.execute(f"SELECT {column} FROM items WHERE id = ?", (item,)).fetchone()[0]


def test_a_tier_whose_path_holds_a_word_the_guard_keeps_out_is_refused_where_the_guard_does_not_name_it(deck_env, secret_tier):
    refused = _task(deck_env, SECRET_ID)
    assert refused.status_code == 403 and refused.json()["detail"]["code"] == "deck_refused"


def test_such_a_tier_is_written_under_its_outward_name_and_is_still_the_assignee(deck_env, secret_tier):
    _outward(deck_env, secret_tier)
    made = _task(deck_env, SECRET_ID)
    assert made.status_code == 200, made.json()
    item = made.json()["item"]
    assert item["assignee"] == SECRET_ID
    assert _kept(deck_env, "company", item["id"], "assignee") == OUTWARD_ID
    judged = [call["text"] for call in deck_env.guard.calls("write")]
    assert OUTWARD in judged[-1] and not any("Secret" in text for text in judged)
    assert [call["flags"] for call in deck_env.guard.calls("roles")][0] == {"--folder": str(deck_env.root / "firm")}


def test_the_row_is_counted_as_the_tiers_by_mine_and_by_the_filter_of_a_tier(deck_env, secret_tier):
    _outward(deck_env, secret_tier)
    item = _task(deck_env, SECRET_ID).json()["item"]["id"]
    mine = deck_env.client.get("/deck/mine", params=SECRET_TAB).json()["items"]
    assert [(row["id"], row["assignee"], row["held_by"]) for row in mine] == [(item, SECRET_ID, ["assignee"])]
    owners = deck_env.client.get("/deck/mine", params=WRITER).json()["items"]
    assert [(row["id"], row["held_by"]) for row in owners] == [(item, ["owner"])]
    listed = deck_env.client.get("/deck/items", params={**SECRET_TAB, "assignee": SECRET_ID}).json()["items"]
    assert [row["id"] for row in listed] == [item]


def test_the_tier_the_row_names_reads_the_book_and_may_close_the_row(deck_env, secret_tier):
    _outward(deck_env, secret_tier)
    item = _task(deck_env, SECRET_ID).json()["item"]["id"]
    assert asyncio.run(assignee_book.tier_reads_book(SECRET_ID, read_declarations().find("company")))
    started = deck_env.client.post(f"/deck/items/company/{item}/state", json={"tab": "ses_secret", "to": "doing"})
    assert started.status_code == 200, started.json()
    assert started.json()["item"]["state"] == "doing"
    other = deck_env.client.post(f"/deck/items/company/{item}/state", json={"tab": "ses_company", "to": "done", "evidence": "a commit https://example.test/proof"})
    assert other.status_code == 403


def test_the_record_of_a_change_of_the_assignee_holds_the_outward_name_and_reads_back_as_the_tier(deck_env, secret_tier):
    _outward(deck_env, secret_tier)
    item = _task(deck_env, "me").json()["item"]["id"]
    changed = deck_env.client.patch(f"/deck/items/company/{item}", json={"tab": "ses_company", "changes": {"assignee": SECRET_ID}})
    assert changed.status_code == 200, changed.json()
    declaration = read_declarations().find("company")
    with sqlite3.connect(declaration.database_file) as connection:
        payloads = [json.loads(row[0]) for row in connection.execute("SELECT payload FROM events WHERE item_id = ? AND kind = 'assignee_changed'", (item,))]
    assert payloads[-1]["assignee"]["to"] == OUTWARD_ID
    record = deck_env.client.get(f"/deck/items/company/{item}/record", params=WRITER).json()
    assert [line["payload"]["assignee"]["to"] for line in record["events"] if line["kind"] == "assignee_changed"][-1] == SECRET_ID


def test_a_book_with_no_boundary_keeps_the_tier_as_it_is_and_the_guard_is_not_asked_for_names(deck_env, secret_tier):
    _outward(deck_env, secret_tier)
    deck_env.guard.answer(write={"refuse_containing": "never-written", "reason": "x"})
    made = _task(deck_env, SECRET_ID, book="personal", tab="ses_deck")
    assert made.status_code == 200, made.json()
    assert _kept(deck_env, "personal", made.json()["item"]["id"], "assignee") == SECRET_ID
    assert deck_env.guard.calls("roles") == []


def test_a_guard_that_names_nothing_or_cannot_answer_leaves_the_tier_as_it_is(deck_env, secret_tier):
    deck_env.guard.answer(roles={"names": {}}, write={})
    made = _task(deck_env, SECRET_ID)
    assert made.status_code == 200 and _kept(deck_env, "company", made.json()["item"]["id"], "assignee") == SECRET_ID
    book_parties.forget_all()
    deck_env.guard.answer(roles={"names": {OUTWARD: str(secret_tier)}, "status": 3})
    assert book_parties.form_of_book(read_declarations().find("company")) is IDENTITY


def test_the_names_are_asked_again_only_after_a_while_and_the_old_form_is_used_meanwhile(deck_env, secret_tier, monkeypatch):
    _outward(deck_env, secret_tier)
    company = read_declarations().find("company")
    first = book_parties.form_of_book(company)
    assert book_parties.form_of_book(company) is first and len(deck_env.guard.calls("roles")) == 1
    clock = {"now": 1000.0}
    monkeypatch.setattr(book_parties, "time", SimpleNamespace(monotonic=lambda: clock["now"]))
    book_parties.forget_all()
    book_parties.form_of_book(company)
    clock["now"] += book_parties.NAMES_TTL_SEC + 1
    deck_env.guard.answer(roles={"names": {}})
    assert book_parties.form_of_book(company) is not None
    assert wait_for(lambda: book_parties.form_of_book(company).is_plain)


# --- the form itself ---


def _form(tmp_path: Path, **names: str) -> PartyForm:
    agent = tmp_path / "agent"
    for folder in ("tiers/Co/tiers/Acme", "tiers/Co/tiers/Other", "tiers/Plain"):
        (agent / folder).mkdir(parents=True, exist_ok=True)
    return PartyForm({name: str(agent / folder) for name, folder in names.items()}, lambda agent_id, tier: agent / tier if agent_id == "a" else None)


def test_each_word_of_the_path_that_stands_for_a_named_folder_is_turned_and_turns_back(tmp_path):
    form = _form(tmp_path, Outer="tiers/Co/tiers/Acme", Firm="tiers/Co")
    assert form.written("a:tiers/Co/tiers/Acme") == "a:tiers/Firm/tiers/Outer"
    assert form.read("a:tiers/Firm/tiers/Outer") == "a:tiers/Co/tiers/Acme"
    assert form.written("a:tiers/Co/tiers/Other") == "a:tiers/Firm/tiers/Other"
    assert form.read(form.written("a:tiers/Co/tiers/Other")) == "a:tiers/Co/tiers/Other"


@pytest.mark.parametrize("text", ["operator", "me", "a:normal", "a:tiers/Plain", "b:tiers/Co/tiers/Acme", "a:tiers/Co/Acme", "tiers/Co/tiers/Acme", "", None])
def test_what_is_not_a_tier_with_a_named_folder_in_its_path_is_left_as_it_is(tmp_path, text):
    form = _form(tmp_path, Outer="tiers/Co/tiers/Acme")
    assert form.written(text) == text and form.read(text) == text


def test_an_outward_name_is_read_back_only_where_its_folder_is(tmp_path):
    form = _form(tmp_path, Outer="tiers/Co/tiers/Acme")
    assert form.read("a:tiers/Plain/tiers/Outer") == "a:tiers/Plain/tiers/Outer"


def test_a_name_that_cannot_stand_in_one_word_of_a_path_is_not_used(tmp_path):
    form = _form(tmp_path, **{"a/b": "tiers/Co/tiers/Acme", "a:b": "tiers/Co/tiers/Other"})
    assert form.is_plain and form.written("a:tiers/Co/tiers/Acme") == "a:tiers/Co/tiers/Acme"


# --- the event loop never waits for the guard ---

SLOW_SEC = 3.0
# An open that waited for the guard takes at least SLOW_SEC, one that did not takes about 10 ms here; half of SLOW_SEC
# is the line between the two, so a busy CI runner (an open of 0.8 s was seen) stays well under it.
NOT_WAITED_SEC = SLOW_SEC / 2


def _opened_on_the_loop(deck_env, seconds: float = 6.0):
    """Open the company's book from the event loop (as `deck_feed` and the push look do), then wait until the answer of the guard has landed
    (the form of the book is not the plain one). → (how long the first open took, the form it gave)."""
    company = read_declarations().find("company")

    async def run():
        started = time.monotonic()
        first = open_books.database_of(company).parties
        took = time.monotonic() - started
        deadline = time.monotonic() + seconds
        while open_books.database_of(company).parties.is_plain and time.monotonic() < deadline:
            await asyncio.sleep(0.05)
        return took, first, open_books.database_of(company).parties

    return asyncio.run(run())


def test_a_book_never_asked_is_opened_from_the_event_loop_without_waiting_for_a_slow_guard(deck_env, secret_tier):
    deck_env.guard.answer(roles={"names": {OUTWARD: str(secret_tier)}, "sleep": SLOW_SEC})
    took, first, landed = _opened_on_the_loop(deck_env)
    assert took < NOT_WAITED_SEC and first.is_plain
    assert not landed.is_plain and landed.written(SECRET_ID) == OUTWARD_ID


def test_an_answer_gone_stale_is_asked_again_behind_and_the_old_form_is_used_until_it_lands(deck_env, secret_tier, monkeypatch):
    _outward(deck_env, secret_tier)
    company = read_declarations().find("company")
    clock = {"now": 1000.0}
    monkeypatch.setattr(book_parties, "time", SimpleNamespace(monotonic=lambda: clock["now"]))
    old = open_books.database_of(company).parties
    assert not old.is_plain
    clock["now"] += book_parties.NAMES_TTL_SEC + 1
    deck_env.guard.answer(roles={"names": {}, "sleep": SLOW_SEC})

    async def run():
        started = time.perf_counter()
        used = open_books.database_of(company).parties
        took = time.perf_counter() - started
        for _ in range(100):
            if open_books.database_of(company).parties is not used:
                break
            await asyncio.sleep(0.05)
        return took, used, open_books.database_of(company).parties

    took, used, landed = asyncio.run(run())
    assert took < NOT_WAITED_SEC and used is old
    assert landed.is_plain and len(deck_env.guard.calls("roles")) == 2


def test_a_thread_that_opens_a_book_never_asked_waits_for_the_answer_and_gets_the_form(deck_env, secret_tier):
    _outward(deck_env, secret_tier)
    company = read_declarations().find("company")
    assert not asyncio.run(asyncio.to_thread(open_books.database_of, company)).parties.is_plain
