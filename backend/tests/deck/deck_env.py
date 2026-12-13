"""The set-up the tests of the doors of Deck share: three tabs (two of the platform's own tiers, one that works in the company's
boundary), two declared books (`personal` with no boundary, `company` with a boundary), the guard's two commands replaced by
`fake_deck_guard.py`, and the tabs' delivery replaced by a list. A test file takes the fixtures with
`from backend.tests.deck.deck_env import deck_env  # noqa: F401`.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from starlette.testclient import TestClient

import backend._common.config as config_mod
from backend._common.state import SessionDef
from backend.deck.doors import caller as caller_module
from backend.deck.doors import deck_wake, notice_sender, open_books, standing
from backend.deck.rules.permanent_names import DAILY_GOAL_TITLE as STANDING_GOAL_TITLE
from backend.routes import deck as deck_routes
from backend.routes import tab_waking
from backend.routes import deck_operator as deck_operator_routes
from backend.tests.deck.builders import ACTUALS, ESTIMATES

FAKE_GUARD = Path(__file__).with_name("fake_deck_guard.py")
AGENT = "agent_a"
CHILD_AGENT = "agent_sub"
DECK_TIER = "tiers/AP/tiers/Deck"
CLIENT_TIER = "tiers/AP/tiers/Client"
COMPANY_TIER = "tiers/Company"
DECK_TIER_ID = f"{AGENT}:{DECK_TIER}"
CLIENT_TIER_ID = f"{AGENT}:{CLIENT_TIER}"
COMPANY_TIER_ID = f"{AGENT}:{COMPANY_TIER}"
TABS = {"ses_deck": ("deck", DECK_TIER), "ses_client": ("client", CLIENT_TIER), "ses_company": ("company", COMPANY_TIER)}
TAILNET_CLIENT = ("100.64.1.2", 50000)
PUBLIC_CLIENT = ("8.8.8.8", 50000)


class Guard:
    """The fake guard of one test: what it answers (`answer`) and what it was asked (`calls`)."""

    def __init__(self, monkeypatch, tmp_path: Path, **base) -> None:
        self._monkeypatch, self._tmp, self._base = monkeypatch, tmp_path, base
        self.rules_file, self.log_file = tmp_path / "guard-rules.json", tmp_path / "guard.log"
        self.rules: dict = {"log": str(self.log_file)}
        self.rules_file.write_text(json.dumps(self.rules))
        self._write_config()

    def answer(self, **answers: dict) -> None:
        self.rules.update(answers)
        self.rules_file.write_text(json.dumps(self.rules))

    def calls(self, mode: str | None = None) -> list[dict]:
        if not self.log_file.exists():
            return []
        rows = [json.loads(line) for line in self.log_file.read_text().splitlines()]
        return [row for row in rows if mode in (None, row["mode"])]

    def _write_config(self) -> None:
        words = {
            "deck_write_check": [sys.executable, str(FAKE_GUARD), "write", str(self.rules_file), "--to-place", "{place}",
                                 "--text", "{text_file}"],
            "deck_covers_check": [sys.executable, str(FAKE_GUARD), "covers", str(self.rules_file), "--to", "{session}",
                                  "--covers-place", "{place}", "--folder", "{folder}"],
        }
        path = self._tmp / "config.json"
        path.write_text(json.dumps({"uploads_tmp": str(self._tmp / "uploads"), "deck_books_dir": str(self._tmp / "books"),
                                    **words, **self._base}))
        self._monkeypatch.setattr(config_mod, "CONFIG_PATH", path)
        config_mod.get_config.cache_clear()


def declare_books(root: Path) -> None:
    folder = root / "books"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "personal.txt").write_text(f"personal {root / 'state' / 'personal.sqlite'} {root / 'state'} -\n")
    (folder / "company.txt").write_text(
        f"company {root / 'firm' / 'company.sqlite'} {root / 'firm'} company\n")


@pytest.fixture
def deck_env(isolated_state, tmp_path, monkeypatch):
    """Tabs `ses_deck`, `ses_client` (the platform's tiers) and `ses_company` (works in the company boundary), the books
    `personal` and `company`, the fake guard, and a delivery that only writes down what was sent (`typed`; a tab in `fail` raises)."""
    declare_books(tmp_path)
    guard = Guard(monkeypatch, tmp_path)
    company_place = str(tmp_path / "firm")
    guard.answer(covers={"unreadable": {"conv-ses_deck": [company_place], "conv-ses_client": [company_place]}})
    for tab_id, (title, tier) in TABS.items():
        isolated_state.sessions_meta[tab_id] = SessionDef(id=tab_id, agent_id=AGENT, title=title, created_at=0, tier=tier)
    folders = {"ses_deck": tmp_path / "agents" / "agent_a", "ses_client": tmp_path / "agents" / "agent_a",
               "ses_company": tmp_path / "firm" / "company-tier"}
    monkeypatch.setattr(caller_module, "tier_folder", lambda tab_id: folders.get(tab_id, folders["ses_deck"]))
    monkeypatch.setattr("backend.deck.doors.book_access.session_of", lambda tab_id: f"conv-{tab_id}")
    typed: list[tuple[str, str]] = []
    fail: dict[str, Exception] = {}

    async def deliver_or_keep(tab_id: str, text: str) -> dict:
        if tab_id in fail:
            raise fail[tab_id]
        typed.append((tab_id, text))
        return {"ok": True}

    monkeypatch.setattr(notice_sender, "deliver_or_keep", deliver_or_keep)
    # A write that says it rests on the operator's last words finds them (a test of the record itself is `test_operator_words.py`).
    monkeypatch.setattr("backend.routes.deck.operator_words_of", lambda tab_id: "go ahead")
    open_books.close_all()
    standing.forget_all()
    deck_wake.forget_all()
    tab_waking.forget_all()
    app = FastAPI()
    app.include_router(deck_routes.router)
    app.include_router(deck_operator_routes.router)
    # `with`: the loop of a client lives as long as the test, so the sends the doors start in the background can finish
    with TestClient(app) as client, TestClient(app, client=TAILNET_CLIENT) as screen, TestClient(app, client=PUBLIC_CLIENT) as public:
        yield SimpleNamespace(root=tmp_path, guard=guard, client=client, screen=screen, public=public, typed=typed, fail=fail,
                              tabs=isolated_state.sessions_meta)
    open_books.close_all()
    standing.forget_all()
    deck_wake.forget_all()
    tab_waking.forget_all()
    config_mod.get_config.cache_clear()


def add_child_tab(env, tab_id: str = "ses_child", parent: str | None = "ses_deck") -> str:
    """A child tab of `parent` (`ses_deck`), run as the agent that child tabs run as, in the parent's tier. → its id."""
    env.tabs[tab_id] = SessionDef(id=tab_id, agent_id=CHILD_AGENT, title=tab_id, created_at=0, parent_id=parent, child=True, tier=DECK_TIER)
    return tab_id


def confirm_standing_goal(env, book: str = "personal") -> None:
    """The operator confirms the standing goal of the book's tabs on the screen. The goal is made provisional (the tabs cannot confirm it),
    so it waits in the operator's turn until then; a book of the operator's own has had it confirmed."""
    books = env.screen.get("/deck/operator/items", params={"book": book}).json()["books"]
    for row in (row for shown in books for row in shown["items"]):
        if row["title"] == STANDING_GOAL_TITLE and row["state"] == "provisional":
            assert env.screen.post("/deck/operator/confirm", json={"book": book, "item_id": row["id"]}).status_code == 200


def make_tree(env) -> dict[str, int]:
    """A goal (made by the operator), a project of the Deck tier and a task of it (with the estimates and the actuals a task is
    taken up and done with), through the doors; the standing goal the first call made is confirmed (`confirm_standing_goal`). → their ids."""
    goal = env.screen.post("/deck/operator/items", json={"book": "personal", "fields": {
        "level": "goal", "title": "Goal", "deadline": "2099-12-31", "deadline_with": "the operator", "due": "2099-12-28", "done_condition": "shipped"}})
    goal_id = goal.json()["item"]["id"]
    project = env.client.post("/deck/items", json={"tab": "ses_deck", "book": "personal", "operator_said": True, "fields": {
        "level": "project", "parent_id": goal_id, "title": "Project", "owner": "me", "deliverable": "a repo",
        "done_condition": "merged", "purpose": "to ship"}}).json()["item"]["id"]
    task = env.client.post("/deck/items", json={"tab": "ses_deck", "book": "personal", "fields": {
        "level": "task", "parent_id": project, "title": "Task", "assignee": "me", "done_condition": "it works",
        "due": "2099-12-20", **ESTIMATES, **ACTUALS}}).json()["item"]["id"]
    confirm_standing_goal(env)
    return {"goal": goal_id, "project": project, "task": task}


def wait_for(condition, seconds: float = 3.0) -> bool:
    """Wait for a background send to finish: True when `condition()` held within `seconds`."""
    import time
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if condition():
            return True
        time.sleep(0.02)
    return bool(condition())
