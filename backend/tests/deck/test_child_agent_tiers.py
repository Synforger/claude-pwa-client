"""The old tier ids of the books, written with the id of the child agent (`agent_sub:tiers/X`), are brought to the id of the parent agent
(`agent_a:tiers/X`) when the backend starts: the owner and the assignee of the rows and the tier of the proposals, after the day's copy, once (a second
run writes nothing); a row of the parent, a name that is no tier's, a standing row and a machine with no child agent are left as they are; and a
conversation that named the old id finds the tab of the tier after it. Uses only temporary folders."""
from __future__ import annotations

import asyncio
import json
import logging
import sqlite3
from pathlib import Path

import pytest

from backend._common import config as _config
from backend._common.agent_roles import parent_agent_ids
from backend.deck.book_declaration import BookDeclaration
from backend.deck.doors import child_agent_tiers, notice_sender, open_books, tier_holder
from backend.deck.service import item_service
from backend.deck.sample import legacy_standing
from backend.deck.store.deck_database import DeckDatabase
from backend.deck.store.open_book import open_book
from backend.tests.deck.builders import HUMAN, goal, tab

CHILD_TIER = "agent_sub:tiers/X"
PARENT_TIER = "agent_a:tiers/X"
AGENTS = {"agent_a": {"child_agent": "agent_sub"}, "agent_sub": {}}


def _goal(database: DeckDatabase, owner: str | None, assignee: str | None) -> int:
    """A goal whose owner and assignee are written as they are (a goal made through the service takes the writer's), so a test names the ids."""
    made = item_service.create_item(database, HUMAN, goal()).id or 0
    with database.transaction() as connection:
        connection.execute("UPDATE items SET owner = ?, assignee = ? WHERE id = ?", (owner, assignee, made))
    return made


def _set_agents(monkeypatch, tmp_path: Path, agents: dict) -> None:
    """The configuration of the test: the declared books' folder and the agents `agents`."""
    path = tmp_path / "config.json"
    path.write_text(json.dumps({"deck_books_dir": str(tmp_path / "books"), "agents": agents}))
    monkeypatch.setattr(_config, "CONFIG_PATH", path)
    _config.get_config.cache_clear()


def _tiers(database: DeckDatabase) -> dict[int, tuple[str | None, str | None]]:
    """The owner and the assignee of each row, by its id."""
    with database.reading() as connection:
        return {row["id"]: (row["owner"], row["assignee"]) for row in connection.execute("SELECT id, owner, assignee FROM items")}


def _proposal_tiers(database: DeckDatabase) -> list[str]:
    with database.reading() as connection:
        return [row["tier"] for row in connection.execute("SELECT tier FROM proposals ORDER BY id")]


@pytest.fixture
def book(tmp_path: Path, monkeypatch):
    """A declared book with rows and proposals of a child agent's tier and of the parent's, a name that is no tier's and a standing row of the child's tier."""
    folder = tmp_path / "books"
    folder.mkdir()
    (folder / "personal.txt").write_text(f"personal {tmp_path}/state/personal.sqlite {tmp_path}/state -\n", encoding="utf-8")
    _set_agents(monkeypatch, tmp_path, AGENTS)
    database = open_book("personal", folder=folder)
    ids = {"child": _goal(database, CHILD_TIER, "agent_sub:normal"), "parent": _goal(database, PARENT_TIER, PARENT_TIER),
           "names": _goal(database, "me", "operator"), "mixed": _goal(database, None, "agent_sub:tiers/Y")}
    ids["standing"] = legacy_standing.ensure_standing_rows(database, tab(CHILD_TIER), tab_name="agent_sub X", tier_id=CHILD_TIER).project_id
    with database.transaction() as connection:
        for number, tier in enumerate((CHILD_TIER, PARENT_TIER, "")):
            connection.execute("INSERT INTO proposals (name, tab, reason, created_at, tier) VALUES (?, 'ses_gone', '', '2026-12-13T00:00:00Z', ?)",
                               (f"bundle {number}", tier))
    yield database, ids, tmp_path
    database.close()
    open_books.close_all()
    _config.get_config.cache_clear()


def test_the_owner_the_assignee_and_the_tier_of_a_proposal_take_the_id_of_the_parent_agent(book) -> None:
    database, ids, _ = book
    assert child_agent_tiers.rewrite_tiers() == {"personal": 4}
    tiers = _tiers(database)
    assert tiers[ids["child"]] == (PARENT_TIER, "agent_a:normal")
    assert tiers[ids["mixed"]] == (None, "agent_a:tiers/Y")
    assert _proposal_tiers(database) == [PARENT_TIER, PARENT_TIER, ""]


def test_a_row_of_the_parent_a_name_that_is_no_tiers_and_a_standing_row_are_left_as_they_are(book) -> None:
    database, ids, _ = book
    before = _tiers(database)
    child_agent_tiers.rewrite_tiers()
    after = _tiers(database)
    for name in ("parent", "names", "standing"):
        assert after[ids[name]] == before[ids[name]]
    assert after[ids["standing"]][0] == CHILD_TIER


def test_a_second_run_writes_nothing(book) -> None:
    database, _, _ = book
    assert child_agent_tiers.rewrite_tiers() == {"personal": 4}
    written = _tiers(database)
    assert child_agent_tiers.rewrite_tiers() == {}
    assert _tiers(database) == written


def test_the_day_s_copy_is_made_first_and_holds_the_ids_as_they_were_and_a_book_with_nothing_to_write_gets_none(book) -> None:
    database, _, tmp_path = book
    child_agent_tiers.rewrite_tiers()
    (copy,) = (tmp_path / "state" / "backups").glob("*.sqlite")
    taken = sqlite3.connect(copy)
    assert taken.execute("SELECT COUNT(*) FROM items WHERE owner = ?", (CHILD_TIER,)).fetchone()[0] >= 1
    assert taken.execute("SELECT COUNT(*) FROM proposals WHERE tier = ?", (CHILD_TIER,)).fetchone()[0] == 1
    taken.close()
    copy.unlink()
    child_agent_tiers.rewrite_tiers()
    assert not list((tmp_path / "state" / "backups").glob("*.sqlite"))


def test_a_machine_with_no_child_agent_in_its_configuration_writes_nothing(book, monkeypatch) -> None:
    database, _, tmp_path = book
    before = _tiers(database)
    _set_agents(monkeypatch, tmp_path, {"agent_a": {}, "agent_sub": {}})
    assert child_agent_tiers.rewrite_tiers() == {}
    assert _tiers(database) == before and _proposal_tiers(database)[0] == CHILD_TIER


def test_the_log_names_the_book_and_a_count_and_no_row(book, caplog) -> None:
    caplog.set_level(logging.WARNING)
    asyncio.run(child_agent_tiers.rewrite_on_start())
    lines = [record.getMessage() for record in caplog.records if "child agent tiers" in record.getMessage()]
    assert lines == ["deck child agent tiers rewritten: book=personal count=4"]


def test_a_child_agent_two_agents_name_has_no_parent_to_tell() -> None:
    agents = {"agent_a": {"child_agent": "agent_sub"}, "agent_b": {"child_agent": "agent_sub"}, "solo": {"child_agent": "solo_child"},
              "agent_sub": {}, "self": {"child_agent": "self"}}
    assert parent_agent_ids(agents) == {"solo_child": "solo"}


def test_a_conversation_that_named_the_old_id_finds_the_tab_of_the_tier_after_the_rewrite(book, monkeypatch) -> None:
    database, ids, tmp_path = book
    placed: list[tuple[str, str]] = []
    monkeypatch.setattr(notice_sender, "tab_for", lambda tier_id: "ses_x" if tier_id == PARENT_TIER else None)
    monkeypatch.setattr(tier_holder, "tier_agents", lambda: {"agent_a": {"cwd": str(tmp_path / "agent_a")}})
    monkeypatch.setattr(tier_holder, "place_tab", lambda agent_id, tier: placed.append((agent_id, tier)) or type("Placed", (), {"id": "ses_placed"})())
    declaration = BookDeclaration("personal", tmp_path / "state" / "personal.sqlite", tmp_path / "state", None)
    owner = _tiers(database)[ids["child"]][0]
    assert asyncio.run(tier_holder.holder_tab([owner or ""], declaration)) == "ses_placed" and placed == [("agent_a", "normal")]
    child_agent_tiers.rewrite_tiers()
    placed.clear()
    owner = _tiers(database)[ids["child"]][0]
    assert asyncio.run(tier_holder.holder_tab([owner or ""], declaration)) == "ses_x" and placed == []
