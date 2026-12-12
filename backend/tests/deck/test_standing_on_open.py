"""The standing rows of a tier are made when its tab is placed in the list, not when the tab first calls Deck: the placing does
not wait for the book, a child tab adds none, a tier without a book still gets its tab, and a second ask makes nothing twice.
"""
from __future__ import annotations

import json
import logging
import threading

import pytest

import backend._common.config as config_mod
from backend.deck.doors import standing
from backend.deck.doors.tier_id import make_tier_id, standing_name
from backend.deck.refused import Refused
from backend.deck.rules import permanent_names as names
from backend.tests.deck.deck_env import AGENT, DECK_TIER, add_child_tab, deck_env  # noqa: F401
from backend.tier_tabs import record, tier_tabs

NEW_TIER = "tiers/AP/tiers/New"


@pytest.fixture
def placing(deck_env, monkeypatch, tmp_path):  # noqa: F811
    """`place_tab` of the agent that runs the tabs of the test, with the threads it starts kept (`threads`) so a test can wait."""
    configuration = json.loads(config_mod.CONFIG_PATH.read_text())
    configuration["agents"] = {AGENT: {"cwd": str(tmp_path / "agents" / "agent_a"), "display_name": "A", "launch_alias": "a",
                                       "launcher": True, "tier_tabs": True}}
    config_mod.CONFIG_PATH.write_text(json.dumps(configuration))
    config_mod.get_config.cache_clear()
    monkeypatch.setattr(record, "TIER_TABS_PATH", tmp_path / "tier_tabs.json")
    threads: list[threading.Thread] = []
    started = standing.ensure_for_new_tab
    monkeypatch.setattr(tier_tabs, "ensure_for_new_tab", lambda tab_id: threads.append(started(tab_id)) or threads[-1])

    def place(tier: str = NEW_TIER) -> str:
        tab_id = tier_tabs.place_tab(AGENT, tier).id
        for thread in threads:
            thread.join(timeout=5)
        return tab_id

    deck_env.place, deck_env.threads = place, threads
    return deck_env


def standing_rows(env, tier: str) -> list[dict]:
    """The standing project and task of `tier`, read by another tab (`ses_client`)."""
    rows = env.client.get("/deck/items", params={"tab": "ses_client", "book": "personal", "state": "all"}).json()["items"]
    name = standing_name(make_tier_id(AGENT, tier))
    wanted = {names.tab_project_title(name), names.WAITING_TASK_TITLE}
    project = [row for row in rows if row["title"] == names.tab_project_title(name)]
    return [row for row in rows if row["title"] in wanted and (row in project or row["parent_id"] in {p["id"] for p in project})]


def test_placing_a_tab_makes_its_standing_rows_before_the_tab_calls_deck(placing) -> None:
    assert standing_rows(placing, NEW_TIER) == []
    placing.place()
    rows = standing_rows(placing, NEW_TIER)
    assert sorted(row["level"] for row in rows) == ["project", "task"]
    assert {row["owner"] or row["assignee"] for row in rows} == {make_tier_id(AGENT, NEW_TIER)}


def test_placing_does_not_wait_for_the_book(placing, monkeypatch) -> None:
    release = threading.Event()
    real = standing.permanent_service.ensure_standing_rows

    def slow(*args, **kwargs):
        release.wait(5)
        return real(*args, **kwargs)

    monkeypatch.setattr(standing.permanent_service, "ensure_standing_rows", slow)
    placed = tier_tabs.place_tab(AGENT, NEW_TIER)
    assert placed.id in placing.tabs and placing.threads[-1].is_alive()
    release.set()
    placing.threads[-1].join(timeout=5)
    assert len(standing_rows(placing, NEW_TIER)) == 2


def test_a_child_tab_adds_no_standing_row(placing) -> None:
    placing.place(DECK_TIER)
    before = standing_rows(placing, DECK_TIER)
    child = add_child_tab(placing)
    standing.ensure_for_new_tab(child).join(timeout=5)
    assert len(before) == 2 and standing_rows(placing, DECK_TIER) == before


def test_asking_twice_makes_one_set_even_after_a_restart(placing) -> None:
    placing.place()
    placing.place()
    standing.forget_all()
    placing.place()
    assert len(standing_rows(placing, NEW_TIER)) == 2


def test_a_tier_without_a_book_gets_its_tab_and_no_row(placing, caplog) -> None:
    for declaration in (placing.root / "books").glob("*.txt"):
        declaration.unlink()
    with caplog.at_level(logging.INFO, logger=standing.logger.name):
        tab_id = placing.place()
    assert tab_id in placing.tabs
    assert "no default book" in caplog.text
    assert not (placing.root / "state" / "personal.sqlite").exists()


def test_a_refusal_is_logged_and_the_tab_is_still_placed(placing, monkeypatch, caplog) -> None:
    def refuse(*args, **kwargs):
        raise Refused(["evidence_required"])

    with monkeypatch.context() as broken:
        broken.setattr(standing.permanent_service, "ensure_standing_rows", refuse)
        tab_id = placing.place()
    assert tab_id in placing.tabs
    assert "deck standing rows refused" in caplog.text and "evidence_required" in caplog.text
    assert standing_rows(placing, NEW_TIER) == []


def test_a_book_that_cannot_be_opened_is_logged_and_the_tab_is_still_placed(placing, monkeypatch, caplog) -> None:
    def broken(declaration):
        raise OSError("disk is full")

    with monkeypatch.context() as patch:
        patch.setattr(standing, "database_of", broken)
        tab_id = placing.place()
    assert tab_id in placing.tabs
    assert "deck standing rows not made" in caplog.text and "disk is full" in caplog.text
